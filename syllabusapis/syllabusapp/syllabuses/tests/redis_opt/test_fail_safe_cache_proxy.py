from unittest.mock import MagicMock

from django.test import SimpleTestCase

from services.cache.fail_safe_cache_proxy import FailSafeCacheProxy


class FailSafeCacheProxyTests(SimpleTestCase):
    def test_get_and_get_typed_handle_hit_mismatch_and_exception(self):
        backend = MagicMock()
        backend.get.return_value = {"ok": True}
        proxy = FailSafeCacheProxy(label="TestCache", backend=backend)

        self.assertEqual(proxy.get("k1"), {"ok": True})
        self.assertEqual(proxy.get_typed("k1", dict), {"ok": True})
        self.assertIsNone(proxy.get_typed("k1", bytes))

        backend.get.side_effect = ConnectionError("Redis down")
        self.assertEqual(proxy.get("k1", default="fallback"), "fallback")
        self.assertIsNone(proxy.get_typed("k1", dict))

    def test_set_get_many_set_many_delete_are_fail_safe(self):
        backend = MagicMock()
        proxy = FailSafeCacheProxy(label="TestCache", backend=backend)

        self.assertTrue(proxy.set("k1", "v1", timeout=60))
        backend.set.assert_called_once_with("k1", "v1", timeout=60)

        backend.get_many.return_value = {"a": "1"}
        self.assertEqual(proxy.get_many(["a"]), {"a": "1"})
        self.assertEqual(proxy.get_many([]), {})

        self.assertTrue(proxy.set_many({"a": "1"}, timeout=30))
        self.assertFalse(proxy.set_many({}, timeout=30))

        self.assertTrue(proxy.delete("k1"))
        self.assertFalse(proxy.delete(""))

        backend.set.side_effect = RuntimeError("down")
        backend.get_many.side_effect = RuntimeError("down")
        backend.set_many.side_effect = RuntimeError("down")
        backend.delete.side_effect = RuntimeError("down")

        self.assertFalse(proxy.set("k1", "v1", timeout=60))
        self.assertEqual(proxy.get_many(["a"]), {})
        self.assertFalse(proxy.set_many({"a": "1"}, timeout=30))
        self.assertFalse(proxy.delete("k1"))

    def test_delete_prefix_uses_delete_pattern_or_local_store(self):
        redis_backend = MagicMock()
        redis_proxy = FailSafeCacheProxy(label="TestCache", backend=redis_backend)
        redis_proxy.delete_prefix("faculty:")
        redis_backend.delete_pattern.assert_called_once_with("faculty:*")

        class LocalBackend:
            def __init__(self):
                self._cache = {"faculty:p1": 1, "faculty:p2": 2, "subject:p1": 3}
                self._expire_info = {"faculty:p1": 99, "faculty:p2": 99, "subject:p1": 99}

        local_backend = LocalBackend()
        local_proxy = FailSafeCacheProxy(label="LocalCache", backend=local_backend)
        local_proxy.delete_prefix("faculty:")
        self.assertEqual(list(local_backend._cache.keys()), ["subject:p1"])
        self.assertEqual(list(local_backend._expire_info.keys()), ["subject:p1"])
