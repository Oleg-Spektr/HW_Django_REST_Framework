from django.contrib.auth.models import Group
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase
from materials.models import Course, Lesson, Subscription
from users.models import User


class LessonTestCase(APITestCase):
    def setUp(self):
        self.user = User.objects.create(email='owner@test.com')
        self.other_user = User.objects.create(email='other@test.com')
        self.moder_user = User.objects.create(email='moder@test.com')

        moder_group = Group.objects.create(name='moders')
        self.moder_user.groups.add(moder_group)

        self.course = Course.objects.create(
            title='Тестовый курс',
            description='Описание курса',
            owner=self.user
        )
        self.lesson = Lesson.objects.create(
            title='Тестовый урок',
            description='Описание урока',
            video_url='https://youtube.com',
            course=self.course,
            owner=self.user
        )

    def test_lesson_create_success(self):
        self.client.force_authenticate(user=self.user)
        url = reverse('materials:lesson-create')
        data = {
            'title': 'Новый урок',
            'description': 'Текст без сторонних ссылок',
            'video_url': 'https://youtube.com',
            'course': self.course.id
        }
        response = self.client.post(url, data)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Lesson.objects.count(), 2)
        self.assertEqual(response.json()['owner'], self.user.id)

    def test_lesson_create_invalid_url(self):
        self.client.force_authenticate(user=self.user)
        url = reverse('materials:lesson-create')
        data = {
            'title': 'Урок со сторонней ссылкой',
            'video_url': 'https://rutube.ru',
            'course': self.course.id
        }
        response = self.client.post(url, data)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('youtube.com', str(response.json()))

    def test_lesson_create_forbidden_for_moder(self):
        self.client.force_authenticate(user=self.moder_user)
        url = reverse('materials:lesson-create')
        data = {'title': 'Урок от модератора', 'course': self.course.id}
        response = self.client.post(url, data)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_lesson_list_owner_and_moder(self):
        # Владелец видит свой урок
        self.client.force_authenticate(user=self.user)
        url = reverse('materials:lesson-list')
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.json()['count'], 1)

        # Чужой пользователь не видит чужие уроки
        self.client.force_authenticate(user=self.other_user)
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.json()['count'], 0)

        # Модератор видит все уроки
        self.client.force_authenticate(user=self.moder_user)
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.json()['count'], 1)

    def test_lesson_retrieve_permissions(self):
        url = reverse('materials:lesson-get', args=(self.lesson.id,))

        # Владелец — 200
        self.client.force_authenticate(user=self.user)
        self.assertEqual(self.client.get(url).status_code, status.HTTP_200_OK)

        # Модератор — 200
        self.client.force_authenticate(user=self.moder_user)
        self.assertEqual(self.client.get(url).status_code, status.HTTP_200_OK)

        # Чужой пользователь — 403
        self.client.force_authenticate(user=self.other_user)
        self.assertEqual(self.client.get(url).status_code, status.HTTP_403_FORBIDDEN)

    def test_lesson_update_permissions(self):
        url = reverse('materials:lesson-update', args=(self.lesson.id,))

        # Владелец обновляет — 200
        self.client.force_authenticate(user=self.user)
        response = self.client.patch(url, {'title': 'Обновлённый урок'})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.json()['title'], 'Обновлённый урок')

        # Модератор обновляет — 200
        self.client.force_authenticate(user=self.moder_user)
        response = self.client.patch(url, {'title': 'Правка модератора'})
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        # Чужой пользователь — 403
        self.client.force_authenticate(user=self.other_user)
        response = self.client.patch(url, {'title': 'Взлом'})
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_lesson_delete_permissions(self):
        url = reverse('materials:lesson-delete', args=(self.lesson.id,))

        # Модератор не может удалить — 403
        self.client.force_authenticate(user=self.moder_user)
        self.assertEqual(self.client.delete(url).status_code, status.HTTP_403_FORBIDDEN)

        # Чужой не может удалить — 403
        self.client.force_authenticate(user=self.other_user)
        self.assertEqual(self.client.delete(url).status_code, status.HTTP_403_FORBIDDEN)

        # Владелец удаляет — 204
        self.client.force_authenticate(user=self.user)
        self.assertEqual(self.client.delete(url).status_code, status.HTTP_204_NO_CONTENT)
        self.assertEqual(Lesson.objects.count(), 0)


class SubscriptionTestCase(APITestCase):
    def setUp(self):
        self.user = User.objects.create(email='student@test.com')
        self.course = Course.objects.create(title='Курс по Python', owner=self.user)
        self.url = reverse('materials:subscription-toggle')

    def test_subscription_toggle_and_course_flag(self):
        self.client.force_authenticate(user=self.user)
        course_url = reverse('materials:courses-detail', args=(self.course.id,))

        # 1. Изначально подписки нет
        course_resp = self.client.get(course_url)
        self.assertFalse(course_resp.json()['is_subscribed'])

        # 2. Добавляем подписку
        response = self.client.post(self.url, {'course_id': self.course.id})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.json(), {'message': 'подписка добавлена'})
        self.assertTrue(Subscription.objects.filter(user=self.user, course=self.course).exists())

        # Проверяем признак в курсе
        course_resp = self.client.get(course_url)
        self.assertTrue(course_resp.json()['is_subscribed'])

        # 3. Повторный запрос удаляет подписку
        response = self.client.post(self.url, {'course_id': self.course.id})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.json(), {'message': 'подписка удалена'})
        self.assertFalse(Subscription.objects.filter(user=self.user, course=self.course).exists())
