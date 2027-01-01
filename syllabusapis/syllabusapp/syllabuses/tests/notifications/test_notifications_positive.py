from unittest.mock import patch

from django.test import TestCase
from rest_framework import status
from rest_framework.test import APIClient

from services.realtime.notify_service import NotifyService
from syllabuses.models import (
    Credit,
    Faculty,
    Lecturer,
    Notification,
    Subject,
    Syllabus,
    TemplateSyllabus,
    User,
)


class NotificationPositiveTestCase(TestCase):

    def setUp(self):
        self.client = APIClient()
        self.faculty = Faculty.objects.create(name="Khoa CNTT Notify")
        self.user_lec = User.objects.create_user(
            username="lec_notify", email="lec_notify@test.com", password="123"
        )
        self.lecturer = Lecturer.objects.create(user=self.user_lec, faculty=self.faculty)
        self.admin_user = User.objects.create_superuser(
            username="admin_notify", email="admin_notify@test.com", password="123"
        )
        credit = Credit.objects.create(number_theory=2, number_practice=1, hour_self_study=60)
        subject = Subject.objects.create(name="Kiến trúc phần mềm", code="SWARC01", credit=credit)
        self.template = TemplateSyllabus.objects.create(
            name="Mẫu 2026", version="v1.0", is_active=True
        )
        self.syllabus = Syllabus.objects.create(
            name="Đề cương Kiến trúc PM",
            template=self.template,
            subject=subject,
            faculty=self.faculty,
            lecturer=self.lecturer,
        )

    @patch("services.realtime.notify_service._redis_client.publish")
    def test_notify_users_saves_db_and_publishes_user_channel(self, mock_publish):
        created = NotifyService.notify_users([
            {
                "recipient_id": self.user_lec.id,
                "message": "Thông báo test 1",
                "redirect_url": f"/syllabuses/{self.syllabus.id}",
            }
        ])
        self.assertEqual(len(created), 1)
        self.assertEqual(Notification.objects.filter(recipient=self.user_lec).count(), 1)
        mock_publish.assert_called_once()
        channel, _ = mock_publish.call_args[0]
        self.assertEqual(channel, f"user_notify:{self.user_lec.id}")

    def test_list_notifications_sorted_newest_first_and_paginated(self):
        for idx in range(1, 13):
            Notification.objects.create(
                recipient=self.user_lec,
                message=f"Thông báo #{idx}",
                redirect_url=f"/syllabuses/{self.syllabus.id}",
                is_read=(idx <= 2),
            )
        self.client.force_authenticate(user=self.user_lec)
        res_p1 = self.client.get("/notifications/?page=1&page_size=5")
        self.assertEqual(res_p1.status_code, status.HTTP_200_OK)
        self.assertEqual(res_p1.data["count"], 12)
        self.assertEqual(res_p1.data["unread_count"], 10)
        self.assertIsNotNone(res_p1.data["next"])
        messages_p1 = [item["message"] for item in res_p1.data["results"]]
        self.assertEqual(
            messages_p1,
            ["Thông báo #12", "Thông báo #11", "Thông báo #10", "Thông báo #9", "Thông báo #8"],
        )

        res_p2 = self.client.get("/notifications/?page=2&page_size=5")
        self.assertEqual(res_p2.status_code, status.HTTP_200_OK)
        messages_p2 = [item["message"] for item in res_p2.data["results"]]
        self.assertEqual(
            messages_p2,
            ["Thông báo #7", "Thông báo #6", "Thông báo #5", "Thông báo #4", "Thông báo #3"],
        )

    def test_mark_read_and_read_all(self):
        n1 = Notification.objects.create(
            recipient=self.user_lec, message="Chưa đọc 1", redirect_url="/syllabuses/1"
        )
        n2 = Notification.objects.create(
            recipient=self.user_lec, message="Chưa đọc 2", redirect_url="/syllabuses/2"
        )
        self.client.force_authenticate(user=self.user_lec)

        res_one = self.client.patch(f"/notifications/{n1.id}/read/")
        self.assertEqual(res_one.status_code, status.HTTP_200_OK)
        n1.refresh_from_db()
        self.assertTrue(n1.is_read)
        self.assertEqual(res_one.data["unread_count"], 1)

        res_all = self.client.post("/notifications/read-all/")
        self.assertEqual(res_all.status_code, status.HTTP_200_OK)
        n2.refresh_from_db()
        self.assertTrue(n2.is_read)
        self.assertEqual(res_all.data["unread_count"], 0)

    @patch("services.realtime.notify_service._redis_client.publish")
    def test_unapprove_and_template_update_create_notifications(self, _mock_publish):
        self.client.force_authenticate(user=self.admin_user)
        res_unapprove = self.client.post(
            f"/syllabuses/{self.syllabus.id}/unapprove/",
            {"reason": "Cần bổ sung CLO"},
            format="json",
        )
        self.assertEqual(res_unapprove.status_code, status.HTTP_200_OK)
        notif = Notification.objects.filter(recipient=self.user_lec).first()
        self.assertIsNotNone(notif)
        self.assertEqual(
            notif.message,
            f'Đề cương "{self.syllabus.name}" bị hủy phê duyệt, lí do: Cần bổ sung CLO',
        )
        self.assertEqual(notif.redirect_url, f"/syllabuses/{self.syllabus.id}")

        NotifyService.notify_template_lecturers(self.template)
        self.assertEqual(Notification.objects.filter(recipient=self.user_lec).count(), 2)

    @patch("services.realtime.notify_service._redis_client.publish")
    def test_unapprove_with_long_reason_preserves_full_message(self, _mock_publish):
        self.client.force_authenticate(user=self.admin_user)
        long_reason = "Cần cập nhật chuẩn đầu ra " * 30
        res = self.client.post(
            f"/syllabuses/{self.syllabus.id}/unapprove/",
            {"reason": long_reason},
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        notif = Notification.objects.filter(recipient=self.user_lec).first()
        self.assertIsNotNone(notif)
        self.assertIn("bị hủy phê duyệt, lí do: ", notif.message)
        self.assertIn(long_reason.strip(), notif.message)
