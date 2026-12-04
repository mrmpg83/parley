from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse
from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer

from .models import ChatRoom, message
from .views import MAX_ATTACHMENT_SIZE


class AttachmentTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username='alice')
        self.client.force_login(self.user)
        ChatRoom.objects.create(room_name='room_1')
        self.addCleanup(self._delete_test_attachments)

    def _delete_test_attachments(self):
        for message_obj in message.objects.filter(author=self.user):
            if message_obj.attachment:
                message_obj.attachment.delete(save=False)

    def test_upload_stores_and_broadcasts_attachment_message(self):
        uploaded_file = SimpleUploadedFile(
            'photo.png',
            b'\x89PNG\r\n\x1a\n',
            content_type='image/png',
        )
        channel_layer = get_channel_layer()
        channel_name = async_to_sync(channel_layer.new_channel)()
        async_to_sync(channel_layer.group_add)('chat_room_1', channel_name)

        response = self.client.post(
            reverse('upload_attachment', kwargs={'room_name': 'room_1'}),
            {'file': uploaded_file},
        )

        self.assertEqual(response.status_code, 201)
        payload = response.json()
        self.assertEqual(payload['author'], 'alice')
        self.assertEqual(payload['attachment_name'], 'photo.png')
        self.assertTrue(payload['is_image'])
        self.assertTrue(payload['attachment_url'])
        saved_message = message.objects.get(room_name='room_1')
        self.assertFalse(saved_message.content)
        self.assertTrue(saved_message.attachment)
        event = async_to_sync(channel_layer.receive)(channel_name)
        self.assertEqual(event['type'], 'chat.message')
        self.assertEqual(event['message'][0]['attachment_name'], 'photo.png')

    def test_upload_rejects_files_over_25_megabytes(self):
        uploaded_file = SimpleUploadedFile(
            'large.bin',
            b'x' * (MAX_ATTACHMENT_SIZE + 1),
        )

        response = self.client.post(
            reverse('upload_attachment', kwargs={'room_name': 'room_1'}),
            {'file': uploaded_file},
        )

        self.assertEqual(response.status_code, 413)
        self.assertFalse(message.objects.exists())

    def test_attachment_download_requires_login_and_supports_safe_preview(self):
        uploaded_file = SimpleUploadedFile('photo.png', b'image-bytes')
        upload_response = self.client.post(
            reverse('upload_attachment', kwargs={'room_name': 'room_1'}),
            {'file': uploaded_file},
        )
        attachment_url = upload_response.json()['attachment_url']

        preview_response = self.client.get(attachment_url + '?inline=1')
        self.assertEqual(preview_response['Content-Type'], 'image/png')
        self.assertIn('inline', preview_response['Content-Disposition'])
        self.assertEqual(preview_response['X-Content-Type-Options'], 'nosniff')
        self.assertEqual(b''.join(preview_response.streaming_content), b'image-bytes')

        self.client.logout()
        download_response = self.client.get(attachment_url)
        self.assertEqual(download_response.status_code, 302)
