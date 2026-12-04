from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import message


class IndexChatListTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.admin = user_model.objects.create_user(
            username='admin',
            is_staff=True,
        )
        self.member = user_model.objects.create_user(username='member')
        message.objects.create(author=self.admin, room_name='room_a', content='Hi')
        message.objects.create(author=self.member, room_name='room_a', content='Again')
        message.objects.create(author=self.member, room_name='room_b', content='Hello')
        message.objects.create(author=self.admin, room_name='room_c', content='Admin only')

    def test_staff_user_sees_rooms_they_have_participated_in(self):
        self.client.force_login(self.admin)

        response = self.client.get(reverse('index'))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(list(response.context['chat_rooms']), ['room_a', 'room_c'])
        self.assertContains(response, reverse('room', kwargs={'room_name': 'room_a'}))
        self.assertContains(response, reverse('room', kwargs={'room_name': 'room_c'}))

    def test_regular_user_sees_only_rooms_they_have_participated_in(self):
        self.client.force_login(self.member)

        response = self.client.get(reverse('index'))

        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.context['is_admin'])
        self.assertEqual(list(response.context['chat_rooms']), ['room_a', 'room_b'])
        self.assertContains(response, reverse('room', kwargs={'room_name': 'room_a'}))
        self.assertContains(response, reverse('room', kwargs={'room_name': 'room_b'}))
        self.assertNotContains(response, reverse('room', kwargs={'room_name': 'room_c'}))
        self.assertNotContains(response, 'اتاق‌های گفتگوی موجود')

    def test_manage_chats_url_opens_the_chat_list_page(self):
        self.client.force_login(self.admin)

        response = self.client.get(reverse('manage_chats'))

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'Chat/manageChats.html')
        self.assertContains(response, 'room_a')
        self.assertContains(response, 'room_b')
