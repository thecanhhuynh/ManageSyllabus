import http from "k6/http";
import sse from "k6/x/sse";
import { check, sleep } from "k6";
import { Counter, Rate, Trend } from "k6/metrics";
import {
  BASE_URL,
  buildSseUrl,
  getTokenBundle,
  getVuToken,
  IS_SMOKE,
  safeParseJson,
} from "./helpers.js";

const e2eDeliveryLatency = new Trend("sse_e2e_delivery_latency_ms", true);
const serverTriggerLatency = new Trend("sse_server_trigger_latency_ms", true);
const eventsTriggered = new Counter("sse_events_triggered_total");
const eventsReceived = new Counter("sse_broadcast_events_received_total");
const triggerErrorRate = new Rate("sse_trigger_error_rate");

const SUBSCRIBER_VUS = Number(__ENV.SUBSCRIBER_VUS || (IS_SMOKE ? 20 : 200));
const TEST_DURATION_SEC = Number(__ENV.TEST_DURATION_SEC || (IS_SMOKE ? 30 : 180));
const BROADCAST_INTERVAL_SEC = Number(__ENV.BROADCAST_INTERVAL_SEC || 5);

export const options = {
  scenarios: {
    subscribers: {
      executor: "constant-vus",
      vus: SUBSCRIBER_VUS,
      duration: `${TEST_DURATION_SEC}s`,
      exec: "runSubscriber",
    },
    broadcaster: {
      executor: "constant-vus",
      vus: 1,
      startTime: "5s",
      duration: `${Math.max(10, TEST_DURATION_SEC - 10)}s`,
      exec: "runBroadcaster",
    },
  },
  thresholds: {
    sse_e2e_delivery_latency_ms: ["p(50)<250", "p(95)<500", "p(99)<1000"],
    sse_server_trigger_latency_ms: ["p(95)<500"],
    sse_trigger_error_rate: ["rate<0.01"],
  },
};

export function runSubscriber() {
  const token = getVuToken(__VU);
  const url = buildSseUrl(token);
  const seenEventIds = new Set();

  sse.open(url, { timeout: `${TEST_DURATION_SEC}s` }, (client) => {
    client.on("event", (event) => {
      const receivedMs = Date.now();
      const payload = safeParseJson(event.data);
      if (!payload || payload.action !== "style_updated") return;

      const eventId = payload.event_id || event.id;
      if (eventId && seenEventIds.has(eventId)) return;
      if (eventId) seenEventIds.add(eventId);

      eventsReceived.add(1);
      const sentMsRaw = payload?.label_overrides?.credit?._perf_sent_ms;
      const sentMs = Number(sentMsRaw);
      if (!Number.isNaN(sentMs) && sentMs > 0) {
        e2eDeliveryLatency.add(Math.max(0, receivedMs - sentMs));
      }
    });
  });
}

export function runBroadcaster() {
  const { specialist_token: specialistToken, template_id: templateId } = getTokenBundle();
  const triggerSentMs = Date.now();
  const body = JSON.stringify({
    notify: true,
    block_layout: {
      label_overrides: {
        credit: {
          _perf_sent_ms: String(triggerSentMs),
        },
      },
    },
  });

  const res = http.patch(
    `${BASE_URL}/templates/${templateId}/style-config/`,
    body,
    {
      headers: {
        Authorization: `Bearer ${specialistToken}`,
        "Content-Type": "application/json",
      },
    },
  );

  serverTriggerLatency.add(res.timings.duration);
  const ok = check(res, { "trigger style-config 200": (r) => r.status === 200 });
  triggerErrorRate.add(!ok);
  if (ok) {
    eventsTriggered.add(1);
  }
  sleep(BROADCAST_INTERVAL_SEC);
}
