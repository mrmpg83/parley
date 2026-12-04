import tempfile

from asgiref.sync import async_to_sync
from channels.routing import URLRouter
from channels.testing import WebsocketCommunicator
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from .models import ChatRoom, message
from .routing import websocket_urlpatterns


class ChatRoomManagementTests(TestCase):
    def setUp(self):
        self.media_dir = tempfile.TemporaryDirectory()
        media_settings = override_settings(MEDIA_ROOT=self.media_dir.name)
        media_settings.enable()
        self.addCleanup(media_settings.disable)
        self.addCleanup(self.media_dir.cleanup)

        user_model = get_user_model()
        self.admin = user_model.objects.create_user(username='admin', is_staff=True)
        self.member = user_model.objects.create_user(username='member')
        self.room = ChatRoom.objects.create(room_name='room_a')

    def test_admin_can_close_and_reopen_room(self):
        self.client.force_login(self.admin)
        status_url = reverse(
            'set_chat_room_closed',
            kwargs={'room_name': self.room.room_name},
        )

        close_response = self.client.post(status_url, {'action': 'close'})
        self.assertEqual(close_response.status_code, 302)
        self.room.refresh_from_db()
        self.assertTrue(self.room.is_closed)
        self.assertEqual(
            self.client.get(reverse('room', kwargs={'room_name': 'room_a'})).status_code,
            403,
        )

        communicator = WebsocketCommunicator(
            URLRouter(websocket_urlpatterns),
            '/ws/chat/room_a/',
        )
        connected, _ = async_to_sync(communicator.connect)()
        self.assertFalse(connected)

        reopen_response = self.client.post(status_url, {'action': 'reopen'})
        self.assertEqual(reopen_response.status_code, 302)
        self.room.refresh_from_db()
        self.assertFalse(self.room.is_closed)
        self.assertEqual(
            self.client.get(reverse('room', kwargs={'room_name': 'room_a'})).status_code,
            200,
        )

    def test_closed_room_rejects_file_upload(self):
        self.room.is_closed = True
        self.room.save(update_fields=['is_closed'])
        self.client.force_login(self.member)

        response = self.client.post(
            reverse('upload_attachment', kwargs={'room_name': 'room_a'}),
            {'file': SimpleUploadedFile('photo.png', b'image-bytes')},
        )

        self.assertEqual(response.status_code, 403)
        self.assertFalse(message.objects.exists())

    def test_non_admin_cannot_change_room_status_or_delete_room(self):
        self.client.force_login(self.member)
        close_response = self.client.post(
            reverse('set_chat_room_closed', kwargs={'room_name': 'room_a'}),
            {'action': 'close'},
        )
        delete_response = self.client.post(
            reverse('delete_chat_room', kwargs={'room_name': 'room_a'}),
        )

        self.assertEqual(close_response.status_code, 403)
        self.assertEqual(delete_response.status_code, 403)
        self.room.refresh_from_db()
        self.assertFalse(self.room.is_closed)
        self.assertTrue(ChatRoom.objects.filter(room_name='room_a').exists())

    def test_delete_room_removes_messages_and_uploaded_files(self):
        room_message = message.objects.create(
            author=self.member,
            room_name='room_a',
            content='file attached',
            attachment=SimpleUploadedFile('photo.png', b'image-bytes'),
            attachment_name='photo.png',
            attachment_type='image/png',
        )
        attachment_name = room_message.attachment.name
        self.client.force_login(self.admin)
        response = self.client.post(
            reverse('delete_chat_room', kwargs={'room_name': 'room_a'}),
        )
        self.assertEqual(response.status_code, 302)
        self.assertFalse(ChatRoom.objects.filter(room_name='room_a').exists())
        self.assertFalse(message.objects.filter(room_name='room_a').exists())
        self.assertFalse(room_message.attachment.storage.exists(attachment_name))
