from django.urls import path
from .views import (
    download_attachment,
    index,
    login_view,
    logout_view,
    room,
    upload_attachment,
    manageChats,
    set_chat_room_closed,
    delete_chat_room,
)

urlpatterns = [
    path('', index, name='index'),
    path('login/', login_view, name='login'),
    path('logout/', logout_view, name='logout'),
    path('attachments/<int:message_id>/', download_attachment, name='download_attachment'),
    path('<str:room_name>/upload/', upload_attachment, name='upload_attachment'),
    path('manage-chats/', manageChats, name='manage_chats'),
    path('manage-chats/<str:room_name>/status/', set_chat_room_closed, name='set_chat_room_closed'),
    path('manage-chats/<str:room_name>/delete/', delete_chat_room, name='delete_chat_room'),
    path('<str:room_name>/', room, name='room'),
]