import json
from datetime import datetime, timezone

import redis

_redis_client = redis.StrictRedis(host='localhost', port=6379, db=0)

TEMPLATE_STYLE_CHANNEL = 'template_style_channel'
USER_NOTIFY_CHANNEL_PREFIX = 'user_notify:'


class NotifyService:
    """
    Gửi event thông báo đến các client đang kết nối SSE và lưu lịch sử thông báo vào DB.
    Tất cả method là classmethod — không cần khởi tạo instance.
    """

    @classmethod
    def notify_template_updated(
        cls,
        template_id: int,
        template_name: str,
        label_overrides: dict | None = None,
    ) -> None:
        """
        Publish event 'style_updated' lên Redis khi Specialist publish hoặc cập nhật block_layout.
        """
        payload = cls._build_style_updated_payload(template_id, template_name, label_overrides)
        cls._publish_safe(TEMPLATE_STYLE_CHANNEL, payload)

    @staticmethod
    def _build_style_updated_payload(
        template_id: int,
        template_name: str,
        label_overrides: dict | None = None,
    ) -> dict:
        """Tạo payload JSON chuẩn cho event style_updated."""
        payload = {
            'action': 'style_updated',
            'template_id': template_id,
            'template_name': template_name,
            'updated_at': datetime.now(tz=timezone.utc).isoformat(),
        }
        if label_overrides:
            payload['label_overrides'] = label_overrides
        return payload

    # [Kỹ thuật: Dual-Write (MySQL bulk_create + Redis Pub/Sub Fail-Safe)]
    # Ghi hàng loạt vào DB chỉ bằng 1 câu SQL (bulk_create) để tránh N+1 insert,
    # sau đó mới đẩy realtime qua Redis trong try/except để lỗi Redis không làm
    # mất lịch sử thông báo đã lưu.
    @classmethod
    def notify_users(cls, items: list[dict]) -> list:
        """Lưu hàng loạt Notification vào DB và đẩy realtime qua Redis kênh user_notify:<id>."""
        if not items:
            return []

        from syllabuses.models import Notification

        objects = [
            Notification(
                recipient_id=item['recipient_id'],
                message=str(item.get('message') or '').strip()[:500],
                redirect_url=str(item.get('redirect_url') or '').strip()[:255],
            )
            for item in items
            if item.get('recipient_id') and str(item.get('message') or '').strip()
        ]
        if not objects:
            return []

        created = Notification.objects.bulk_create(objects)
        for notif in created:
            cls._publish_user_notification(notif)
        return created

    @classmethod
    def notify_lecturer_syllabus(cls, syllabus, message: str) -> list:
        """Gửi thông báo tới giảng viên biên soạn của một đề cương."""
        if not syllabus or not message:
            return []
        lecturer = getattr(syllabus, 'lecturer', None)
        recipient_id = getattr(lecturer, 'user_id', None)
        if not recipient_id:
            return []
        return cls.notify_users([
            {
                'recipient_id': recipient_id,
                'message': message,
                'redirect_url': f'/syllabuses/{syllabus.id}',
            }
        ])

    @classmethod
    def notify_template_lecturers(cls, template, action_label: str = 'vừa được cập nhật') -> list:
        """Gửi thông báo tới các giảng viên có đề cương sử dụng template vừa cập nhật/ban hành."""
        if not template:
            return []
        from syllabuses.models import Syllabus

        # [Kỹ thuật: Tối ưu ORM (select_related + only + Set Deduplication)]
        # select_related() JOIN 1 lần để tránh lỗi N+1 query; only() chỉ lấy
        # đúng 3 cột cần thiết; seen_pairs (Set) khử trùng lặp trong O(1).
        syllabuses = (
            Syllabus.objects.filter(template=template)
            .select_related('lecturer__user')
            .only('id', 'name', 'lecturer__user_id')
        )
        items = []
        seen_pairs = set()
        for syl in syllabuses:
            user_id = getattr(getattr(syl, 'lecturer', None), 'user_id', None)
            if not user_id or (user_id, syl.id) in seen_pairs:
                continue
            seen_pairs.add((user_id, syl.id))
            items.append({
                'recipient_id': user_id,
                'message': f'Mẫu đề cương "{template.name}" {action_label} cho đề cương "{syl.name}".',
                'redirect_url': f'/syllabuses/{syl.id}',
            })
        return cls.notify_users(items)

    @classmethod
    def _publish_user_notification(cls, notif) -> None:
        """Đẩy thông báo cá nhân của người dùng lên kênh Redis tương ứng."""
        payload = {
            'action': 'user_notification',
            'notification': {
                'id': notif.id,
                'message': notif.message,
                'redirect_url': notif.redirect_url,
                'is_read': notif.is_read,
                'created_at': notif.created_at.isoformat() if notif.created_at else datetime.now(tz=timezone.utc).isoformat(),
            },
        }
        cls._publish_safe(f'{USER_NOTIFY_CHANNEL_PREFIX}{notif.recipient_id}', payload)

    @staticmethod
    def _publish_safe(channel: str, payload: dict) -> None:
        """Publish payload JSON lên Redis và bỏ qua lỗi kết nối nếu có."""
        try:
            _redis_client.publish(channel, json.dumps(payload))
        except Exception:
            pass
