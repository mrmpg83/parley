from django.urls import path
from .views import (
    download_attachment,
    index,
    login_view,
    logout_view,
    room,
    upload_attachment,
)

urlpatterns = [
    path('', index, name='index'),
    path('login/', login_view, name='login'),
    path('logout/', logout_view, name='logout'),
    path('attachments/<int:message_id>/', download_attachment, name='download_attachment'),
    path('<str:room_name>/upload/', upload_attachment, name='upload_attachment'),
    path('<str:room_name>/', room, name='room'),
]