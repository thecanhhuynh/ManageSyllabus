import json
import time
import uuid
from datetime import datetime, timezone

from services.cache.redis_client import get_redis_client
from services.realtime.sse_metrics import observe_publish_latency, record_event_dropped

_redis_client = get_redis_client()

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
        now_iso = datetime.now(tz=timezone.utc).isoformat()
        payload = {
            'event_id': str(uuid.uuid4()),
            'action': 'style_updated',
            'template_id': template_id,
            'template_name': template_name,
            'updated_at': now_iso,
            'emitted_at': now_iso,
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
        messages = [
            (
                f'{USER_NOTIFY_CHANNEL_PREFIX}{notif.recipient_id}',
                cls._build_user_notification_payload(notif),
            )
            for notif in created
        ]
        cls._publish_batch_safe(messages)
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
    def collect_template_syllabus_recipients(cls, template) -> list[dict]:
        """Thu thập danh sách (user_id, syllabus_id, syllabus_name) thuộc một template trước khi xóa."""
        if not template:
            return []
        from syllabuses.models import Syllabus

        syllabuses = (
            Syllabus.objects.filter(template=template)
            .select_related('lecturer__user')
            .only('id', 'name', 'lecturer__user_id')
        )
        recipients = []
        seen_pairs = set()
        for syl in syllabuses:
            user_id = getattr(getattr(syl, 'lecturer', None), 'user_id', None)
            if not user_id or (user_id, syl.id) in seen_pairs:
                continue
            seen_pairs.add((user_id, syl.id))
            recipients.append({
                'user_id': user_id,
                'syllabus_id': syl.id,
                'syllabus_name': syl.name,
            })
        return recipients

    @classmethod
    def notify_template_deleted(cls, template_name: str, affected_syllabuses: list[dict]) -> list:
        """Thông báo qua DB và Redis tới từng giảng viên về đề cương đã bị xóa khi xóa template."""
        if not affected_syllabuses:
            return []
        items = [
            {
                'recipient_id': entry['user_id'],
                'message': (
                    f'Đề cương "{entry["syllabus_name"]}" đã bị xóa '
                    f'do mẫu đề cương "{template_name}" bị xóa.'
                ),
                'redirect_url': '/',
            }
            for entry in affected_syllabuses
            if entry.get('user_id') and entry.get('syllabus_name')
        ]
        return cls.notify_users(items)

    @classmethod
    def notify_template_published_syllabuses(cls, template) -> list:
        """Thông báo qua DB và Redis tới từng giảng viên về đề cương mới được thêm khi ban hành template."""
        if not template:
            return []
        recipients = cls.collect_template_syllabus_recipients(template)
        items = [
            {
                'recipient_id': entry['user_id'],
                'message': (
                    f'Đề cương "{entry["syllabus_name"]}" vừa được thêm mới '
                    f'từ mẫu đề cương "{template.name}" đã ban hành.'
                ),
                'redirect_url': f'/syllabuses/{entry["syllabus_id"]}',
            }
            for entry in recipients
        ]
        return cls.notify_users(items)

    @classmethod
    def notify_syllabus_assignment_changed(cls, syllabus, old_user_id, new_user_id) -> list:
        """Gửi thông báo tới giảng viên cũ và mới khi thay đổi phân công đề cương."""
        if not syllabus or old_user_id == new_user_id:
            return []
        items = []
        if new_user_id:
            items.append({
                'recipient_id': new_user_id,
                'message': f'Bạn vừa được phân công đề cương "{syllabus.name}".',
                'redirect_url': f'/syllabuses/{syllabus.id}'
            })

        if old_user_id:
            items.append({
                'recipient_id': old_user_id,
                'message': f'Đề cương "{syllabus.name}" đã được chuyển giao cho giảng viên khác.',
                'redirect_url': '/',
            })

        return cls.notify_users(items)

    @classmethod
    def notify_syllabus_deadline_updated(cls, syllabus) -> list:
        """Gửi thông báo tới giảng viên phụ trách khi thời hạn biên soạn đề cương thay đổi."""
        if not syllabus:
            return []
        start_str = syllabus.start_date_edition.strftime('%d/%m/%Y') if syllabus.start_date_edition else '...'
        end_str = syllabus.end_date_edition.strftime('%d/%m/%Y') if syllabus.end_date_edition else '...'
        msg = f'Thời gian biên soạn đề cương "{syllabus.name}" đã cập nhật ({start_str} - {end_str}).'
        return cls.notify_lecturer_syllabus(syllabus=syllabus, message=msg)

    @classmethod
    def notify_bulk_deadlines_updated(cls, syllabus_ids) -> list:
        """Gửi thông báo hàng loạt tới giảng viên sau khi cập nhật deadline nhiều đề cương."""
        if not syllabus_ids:
            return []
        from syllabuses.models import Syllabus
        syllabuses = (
            Syllabus.objects.filter(id__in=syllabus_ids).select_related('lecturer__user')
            .only('id', 'name', 'start_date_edition', 'end_date_edition', 'lecturer__user_id')
        )
        items = []
        for syl in syllabuses:
            user_id = getattr(getattr(syl, 'lecturer', None), 'user_id', None)
            if not user_id:
                continue
            start_str = syl.start_date_edition.strftime('%d/%m/%Y') if syl.start_date_edition else '...'
            end_str = syl.end_date_edition.strftime('%d/%m/%Y') if syl.end_date_edition else '...'
            items.append({
                'recipient_id': user_id,
                'message': f'Thời gian biên soạn đề cương "{syl.name}" đã cập nhật ({start_str} - {end_str}).',
                'redirect_url': f'/syllabuses/{syl.id}',
            })
        return cls.notify_users(items=items)


    @staticmethod
    def _build_user_notification_payload(notif) -> dict:
        """Tạo payload JSON chuẩn cho thông báo cá nhân của người dùng."""
        now_iso = datetime.now(tz=timezone.utc).isoformat()
        return {
            'event_id': str(uuid.uuid4()),
            'action': 'user_notification',
            'emitted_at': now_iso,
            'notification': {
                'id': notif.id,
                'message': notif.message,
                'redirect_url': notif.redirect_url,
                'is_read': notif.is_read,
                'created_at': notif.created_at.isoformat() if notif.created_at else now_iso,
            },
        }

    @classmethod
    def _publish_user_notification(cls, notif) -> None:
        """Đẩy 1 thông báo cá nhân của người dùng lên kênh Redis tương ứng."""
        payload = cls._build_user_notification_payload(notif)
        cls._publish_safe(f'{USER_NOTIFY_CHANNEL_PREFIX}{notif.recipient_id}', payload)

    @classmethod
    def _publish_batch_safe(cls, messages: list[tuple[str, dict]]) -> None:
        """Đẩy lô sự kiện lên Redis bằng Pipeline (1 round-trip) khi có >2 thông báo."""
        if not messages:
            return
        if len(messages) <= 2:
            for channel, payload in messages:
                cls._publish_safe(channel, payload)
            return
        start_ts = time.perf_counter()
        try:
            pipe = _redis_client.pipeline(transaction=False)
            for channel, payload in messages:
                pipe.publish(channel, json.dumps(payload))
            pipe.execute()
            observe_publish_latency('user_notify_batch', time.perf_counter() - start_ts)
        except Exception:
            record_event_dropped('redis_pipeline_publish_error')

    @staticmethod
    def _publish_safe(channel: str, payload: dict) -> None:
        """Publish payload JSON lên Redis, đo thời gian xử lý và bỏ qua lỗi kết nối."""
        start_ts = time.perf_counter()
        try:
            _redis_client.publish(channel, json.dumps(payload))
            observe_publish_latency(channel, time.perf_counter() - start_ts)
        except Exception:
            record_event_dropped('redis_publish_error')
