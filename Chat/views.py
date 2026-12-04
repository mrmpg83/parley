from mimetypes import guess_type

from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.contrib.auth import get_user_model, login, logout
from django.contrib.auth.decorators import login_required
from django.http import FileResponse, Http404, HttpResponseForbidden, JsonResponse
from django.shortcuts import redirect, render
from django.utils.safestring import mark_safe
from django.views.decorators.http import require_POST

from .models import ChatRoom, message
from .serialalizers import messageSerializer
import json

User = get_user_model()
MAX_ATTACHMENT_SIZE = 25 * 1024 * 1024
INLINE_ATTACHMENT_TYPES = {
    'image/gif',
    'image/jpeg',
    'image/png',
    'image/webp',
    'video/mp4',
    'video/webm',
}


def login_view(request):
    if request.user.is_authenticated:
        return redirect('index')

    if request.method == 'POST':
        username = (request.POST.get('username') or '').strip()
        if username:
            user, created = User.objects.get_or_create(username=username)
            if created:
                user.set_unusable_password()
                user.save()
            login(request, user)
            return redirect('index')

    return render(request, 'Chat/login.html')


def logout_view(request):
    logout(request)
    return redirect('login')


def index(request):
    if not request.user.is_authenticated:
        return redirect('login')
    is_admin = request.user.is_staff
    context = {
        'username': request.user.username,
        'is_admin': is_admin,
        'chat_rooms': (
            message.objects.filter(author=request.user)
            .exclude(
                room_name__in=ChatRoom.objects.filter(is_closed=True)
                .values_list('room_name', flat=True)
            )
            .order_by('room_name')
            .values_list('room_name', flat=True)
            .distinct()
        ),
    }
    return render(request, 'Chat/index.html', context)


def room(request, room_name):
    if not request.user.is_authenticated:
        return redirect('login')

    chat_room, _ = ChatRoom.objects.get_or_create(room_name=room_name)
    if chat_room.is_closed:
        return render(request, 'Chat/room_closed.html', status=403)

    username = request.user.username
    context = {
        'room_name': room_name,
        'username': mark_safe(json.dumps(username))
    }
    return render(request, "Chat/room.html", context)


@login_required
@require_POST
def upload_attachment(request, room_name):
    chat_room = ChatRoom.objects.filter(room_name=room_name).first()
    if chat_room is None:
        raise Http404('اتاق گفتگو پیدا نشد.')
    if chat_room.is_closed:
        return JsonResponse({'error': 'این اتاق موقتاً بسته است.'}, status=403)

    uploaded_file = request.FILES.get('file')
    if uploaded_file is None:
        return JsonResponse({'error': 'یک فایل انتخاب کنید.'}, status=400)
    if uploaded_file.size > MAX_ATTACHMENT_SIZE:
        return JsonResponse(
            {'error': 'حجم فایل نباید بیشتر از ۲۵ مگابایت باشد.'},
            status=413,
        )

    content_type = guess_type(uploaded_file.name)[0] or 'application/octet-stream'
    message_obj = message.objects.create(
        room_name=room_name,
        author=request.user,
        content='',
        attachment=uploaded_file,
        attachment_name=uploaded_file.name,
        attachment_type=content_type,
    )
    serialized_message = messageSerializer(message_obj).data
    async_to_sync(get_channel_layer().group_send)(
        f'chat_{room_name}',
        {
            'type': 'chat.message',
            'message': [serialized_message],
        },
    )
    return JsonResponse(serialized_message, status=201)


@login_required
def download_attachment(request, message_id):
    try:
        message_obj = message.objects.get(pk=message_id)
    except message.DoesNotExist as exc:
        raise Http404('پیوست پیدا نشد.') from exc

    if not message_obj.attachment:
        raise Http404('این پیام پیوستی ندارد.')

    content_type = message_obj.attachment_type or 'application/octet-stream'
    inline = (
        request.GET.get('inline') == '1'
        and content_type in INLINE_ATTACHMENT_TYPES
    )
    response = FileResponse(
        message_obj.attachment.open('rb'),
        as_attachment=not inline,
        filename=message_obj.attachment_name or message_obj.attachment.name,
        content_type=content_type,
    )
    response['X-Content-Type-Options'] = 'nosniff'
    return response


def manageChats(request):
    if not request.user.is_authenticated or not request.user.is_staff:
        return HttpResponseForbidden()

    existing_room_names = message.objects.values_list('room_name', flat=True).distinct()
    for room_name in existing_room_names:
        ChatRoom.objects.get_or_create(room_name=room_name)

    chat_rooms = ChatRoom.objects.all()
    context = {
        'chat_rooms': chat_rooms,
    }
    return render(request, 'Chat/manageChats.html', context)


@login_required
@require_POST
def set_chat_room_closed(request, room_name):
    if not request.user.is_staff:
        return HttpResponseForbidden()

    try:
        chat_room = ChatRoom.objects.get(room_name=room_name)
    except ChatRoom.DoesNotExist as exc:
        raise Http404('اتاق گفتگو پیدا نشد.') from exc

    action = request.POST.get('action')
    if action not in {'close', 'reopen'}:
        return JsonResponse({'error': 'عملیات نامعتبر است.'}, status=400)

    chat_room.is_closed = action == 'close'
    chat_room.save(update_fields=['is_closed'])
    return redirect('manage_chats')


@login_required
@require_POST
def delete_chat_room(request, room_name):
    if not request.user.is_staff:
        return HttpResponseForbidden()

    try:
        chat_room = ChatRoom.objects.get(room_name=room_name)
    except ChatRoom.DoesNotExist as exc:
        raise Http404('اتاق گفتگو پیدا نشد.') from exc

    room_messages = message.objects.filter(room_name=room_name)
    for room_message in room_messages.iterator():
        if room_message.attachment:
            room_message.attachment.storage.delete(room_message.attachment.name)

    room_messages.delete()
    chat_room.delete()
    return redirect('manage_chats')