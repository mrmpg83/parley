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

    def test_staff_user_sees_distinct_existing_chat_rooms(self):
        self.client.force_login(self.admin)

        response = self.client.get(reverse('index'))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(list(response.context['chat_rooms']), ['room_a', 'room_b'])
        self.assertContains(response, reverse('room', kwargs={'room_name': 'room_a'}))
        self.assertContains(response, reverse('room', kwargs={'room_name': 'room_b'}))

    def test_regular_user_does_not_see_admin_chat_list(self):
        self.client.force_login(self.member)

        response = self.client.get(reverse('index'))

        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.context['is_admin'])
        self.assertEqual(list(response.context['chat_rooms']), [])
        self.assertNotContains(response, 'اتاق‌های گفتگوی موجود')
