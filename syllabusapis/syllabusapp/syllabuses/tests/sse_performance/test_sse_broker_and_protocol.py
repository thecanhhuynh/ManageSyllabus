"""Unit tests cho ASGI SSE broker multiplexer, heartbeat, connection cap và Prometheus metrics."""
import asyncio
import json
from datetime import timedelta
from unittest.mock import AsyncMock, MagicMock, patch

from django.test import AsyncClient, TestCase, override_settings
from django.utils import timezone
from oauth2_provider.models import AccessToken, get_application_model

from services.realtime.notify_service import NotifyService
from services.realtime.sse_broker import SseBroker, format_sse_frame, sse_broker
from services.realtime.sse_metrics import SSE_ACTIVE_CONNECTIONS
from syllabuses.models import User


class SseBrokerAndProtocolTestCase(TestCase):
    """Kiểm thử kỹ thuật cho SseBroker, SSE framing, heartbeat, cap và metrics."""

    def setUp(self):
        self.user = User.objects.create_user(
            username="sse_perf_unit_user",
            password="Password123!",
            email="sse_perf_unit@ou.edu.vn",
            user_role="lecturer",
        )
        Application = get_application_model()
        self.app = Application.objects.create(
            name="SsePerfUnitApp",
            client_type=Application.CLIENT_CONFIDENTIAL,
            authorization_grant_type=Application.GRANT_PASSWORD,
        )
        self.token = "sse_perf_unit_token_001"
        AccessToken.objects.create(
            user=self.user,
            application=self.app,
            token=self.token,
            expires=timezone.now() + timedelta(hours=1),
            scope="read write",
        )

    def test_format_sse_frame_includes_id_retry_and_data(self):
        raw = json.dumps({"event_id": "abc-123", "action": "style_updated"})
        frame = format_sse_frame(raw)
        self.assertIn("id: abc-123\n", frame)
        self.assertIn("retry: 3000\n", frame)
        self.assertIn(f"data: {raw}\n\n", frame)

    def test_notify_payload_contains_event_id_and_emitted_at(self):
        payload = NotifyService._build_style_updated_payload(10, "Mau 2026")
        self.assertIn("event_id", payload)
        self.assertIn("emitted_at", payload)
        self.assertEqual(payload["action"], "style_updated")

    def test_broker_multiplexes_multiple_clients_on_single_redis_connection(self):
        async def _scenario():
            broker = SseBroker()
            fake_pubsub = MagicMock()
            fake_pubsub.subscribe = AsyncMock()
            fake_pubsub.unsubscribe = AsyncMock()
            fake_pubsub.close = AsyncMock()
            fake_pubsub.get_message = AsyncMock(return_value=None)
            fake_redis = MagicMock()
            fake_redis.pubsub.return_value = fake_pubsub
            fake_redis.aclose = AsyncMock()

            with patch(
                "services.realtime.sse_broker.get_async_redis_client", return_value=fake_redis
            ) as mock_factory:
                q1 = await broker.subscribe(1, ("template_style_channel",), max_per_user=5)
                q2 = await broker.subscribe(2, ("template_style_channel",), max_per_user=5)
                self.assertIsNotNone(q1)
                self.assertIsNotNone(q2)
                self.assertEqual(mock_factory.call_count, 1)

                delivered = broker.dispatch_message(
                    "template_style_channel",
                    '{"event_id":"e1","action":"style_updated"}',
                )
                self.assertEqual(delivered, 2)
                self.assertEqual((await q1.get())[0], "template_style_channel")
                self.assertEqual((await q2.get())[0], "template_style_channel")

                await broker.unsubscribe(1, ("template_style_channel",), q1)
                await broker.unsubscribe(2, ("template_style_channel",), q2)
                await broker.reset()

        asyncio.run(_scenario())

    @override_settings(SSE_HEARTBEAT_SECONDS=0.05, SSE_MAX_CONNECTIONS_PER_USER=1)
    async def test_sse_stream_emits_heartbeat_enforces_cap_and_releases_gauge(self):
        async def _fake_ensure(self_broker, new_channels):
            return None

        await sse_broker.reset()
        initial_active = SSE_ACTIVE_CONNECTIONS._value.get()
        with patch.object(
            type(sse_broker), "_ensure_pubsub_subscribed", _fake_ensure
        ):
            client = AsyncClient()
            res1 = await client.get(f"/sse/sync-stream/?token={self.token}")
            self.assertEqual(res1.status_code, 200)

            stream1 = aiter(res1.streaming_content)
            chunk_connect = await anext(stream1)
            self.assertIn(b": connected", chunk_connect)
            self.assertEqual(SSE_ACTIVE_CONNECTIONS._value.get(), initial_active + 1)

            res2 = await client.get(f"/sse/sync-stream/?token={self.token}")
            self.assertEqual(res2.status_code, 429)

            chunk_heartbeat = await anext(stream1)
            self.assertIn(b": keep-alive", chunk_heartbeat)

            await stream1.aclose()
            res1.close()
            self.assertEqual(SSE_ACTIVE_CONNECTIONS._value.get(), initial_active)
        await sse_broker.reset()

    def test_metrics_endpoint_exposes_sse_prometheus_metrics(self):
        res = self.client.get("/metrics/")
        self.assertEqual(res.status_code, 200)
        body = res.content.decode("utf-8")
        self.assertIn("sse_active_connections", body)
        self.assertIn("sse_connections_total", body)
        self.assertIn("sse_events_emitted_total", body)

    def test_normalize_channel_label_prevents_prometheus_high_cardinality(self):
        from services.realtime.sse_metrics import normalize_channel_label

        self.assertEqual(normalize_channel_label("user_notify:12345"), "user_notify")
        self.assertEqual(
            normalize_channel_label("template_style_channel"),
            "template_style_channel",
        )

    def test_notify_users_uses_redis_pipeline_for_bulk_batches(self):
        fake_pipe = MagicMock()
        fake_redis = MagicMock()
        fake_redis.pipeline.return_value = fake_pipe
        items = [
            {
                "recipient_id": self.user.id,
                "message": f"Bulk notif {idx}",
                "redirect_url": "/syllabuses/1",
            }
            for idx in range(5)
        ]
        with patch("services.realtime.notify_service._redis_client", fake_redis):
            created = NotifyService.notify_users(items)
        self.assertEqual(len(created), 5)
        fake_redis.pipeline.assert_called_once_with(transaction=False)
        self.assertEqual(fake_pipe.publish.call_count, 5)
        fake_pipe.execute.assert_called_once()
