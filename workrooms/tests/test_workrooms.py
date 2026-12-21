from django.test import TestCase
from django.urls import reverse

from workrooms.models import WorkNote, WorkRoom
from users.models import User


class WorkRoomViewTests(TestCase):
    def setUp(self):
        self.client_user = User.objects.create_user(
            username='client',
            email='workroom-client@example.com',
            password='pass12345',
            role=User.Role.CLIENT,
            first_name='Client',
        )
        self.creator_user = User.objects.create_user(
            username='creator',
            email='workroom-creator@example.com',
            password='pass12345',
            role=User.Role.CREATOR,
            first_name='Creator',
        )
        self.other_client = User.objects.create_user(
            username='other-client',
            email='workroom-other@example.com',
            password='pass12345',
            role=User.Role.CLIENT,
            first_name='Other',
        )
        self.room = WorkRoom.objects.create(
            client=self.client_user,
            creator=self.creator_user,
            title='Brand refresh',
        )

    def test_workroom_list_uses_annotated_activity_counts(self):
        WorkNote.objects.create(
            room=self.room,
            author=self.client_user,
            content='Initial brief',
        )

        self.client.force_login(self.client_user)
        response = self.client.get(reverse('workroom_list'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, '1 note')

    def test_offline_snapshot_requires_login(self):
        response = self.client.get(reverse('workroom_offline_snapshot', args=[self.room.pk]))

        self.assertEqual(response.status_code, 401)

    def test_offline_snapshot_is_limited_to_room_participants(self):
        self.client.force_login(self.other_client)

        response = self.client.get(reverse('workroom_offline_snapshot', args=[self.room.pk]))

        self.assertEqual(response.status_code, 404)

    def test_offline_snapshot_returns_minimal_case_cache_payload(self):
        WorkNote.objects.create(
            room=self.room,
            author=self.client_user,
            content='Initial brief',
        )
        self.client.force_login(self.client_user)

        response = self.client.get(reverse('workroom_offline_snapshot', args=[self.room.pk]))
        payload = response.json()

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['X-Ujuzi-Offline-Snapshot'], 'workroom')
        self.assertEqual(payload['schema_version'], 1)
        self.assertEqual(payload['room']['id'], self.room.pk)
        self.assertEqual(payload['room']['title'], 'Brand refresh')
        self.assertEqual(payload['notes'][0]['content'], 'Initial brief')
        self.assertNotIn('precedents', payload)
        self.assertNotIn('documents', payload)
