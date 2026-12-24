from unittest.mock import patch

from django.test import TestCase
from rest_framework import status
from rest_framework.test import APIClient

from services.realtime.notify_service import NotifyService
from syllabuses.models import Notification, User


class NotificationNegativeTestCase(TestCase):
    """Kiểm thử negative cho bảo mật, phân trang biên và chịu lỗi Redis của Notification."""

    def setUp(self):
        self.client = APIClient()
        self.user_a = User.objects.create_user(username="notif_a", password="123")
        self.user_b = User.objects.create_user(username="notif_b", password="123")
        self.notif_a = Notification.objects.create(
            recipient=self.user_a,
            message="Thông báo riêng của A",
            redirect_url="/syllabuses/1",
        )

    def test_unauthenticated_requests_return_401(self):
        self.assertEqual(self.client.get("/notifications/").status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(
            self.client.patch(f"/notifications/{self.notif_a.id}/read/").status_code,
            status.HTTP_401_UNAUTHORIZED,
        )
        self.assertEqual(
            self.client.post("/notifications/read-all/").status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

    def test_cannot_mark_other_user_notification_as_read(self):
        self.client.force_authenticate(user=self.user_b)
        res = self.client.patch(f"/notifications/{self.notif_a.id}/read/")
        self.assertEqual(res.status_code, status.HTTP_404_NOT_FOUND)
        self.notif_a.refresh_from_db()
        self.assertFalse(self.notif_a.is_read)

    def test_out_of_range_page_returns_404(self):
        self.client.force_authenticate(user=self.user_a)
        res = self.client.get("/notifications/?page=99&page_size=10")
        self.assertEqual(res.status_code, status.HTTP_404_NOT_FOUND)

    @patch("services.realtime.notify_service._redis_client.publish", side_effect=RuntimeError("Redis down"))
    def test_redis_error_still_persists_notification_to_db(self, _mock_publish):
        created = NotifyService.notify_users([
            {"recipient_id": self.user_b.id, "message": "Lưu DB khi Redis lỗi", "redirect_url": ""}
        ])
        self.assertEqual(len(created), 1)
        self.assertEqual(Notification.objects.filter(recipient=self.user_b).count(), 1)
