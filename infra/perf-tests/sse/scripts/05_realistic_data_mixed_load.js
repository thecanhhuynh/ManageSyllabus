import http from "k6/http";
import sse from "k6/x/sse";
import { check, sleep } from "k6";
import { Counter, Rate, Trend } from "k6/metrics";
import {
  BASE_URL,
  buildSseUrl,
  getTokenBundle,
  getVuToken,
  safeParseJson,
} from "./helpers.js";

const styleE2eLatency = new Trend("sse_style_updated_e2e_ms", true);
const specialistTriggerLatency = new Trend("specialist_publish_http_ms", true);
const syllabusReadLatency = new Trend("rest_syllabus_detail_ms", true);
const notifReadLatency = new Trend("rest_notifications_list_ms", true);

const styleReceived = new Counter("sse_style_updated_received_total");
const userNotifReceived = new Counter("sse_user_notification_received_total");
const triggersSent = new Counter("specialist_triggers_sent_total");
const restErrorRate = new Rate("rest_api_error_rate");

const SUBSCRIBER_VUS = Number(__ENV.SUBSCRIBER_VUS || 50);
const READER_VUS = Number(__ENV.READER_VUS || 15);
const TEST_DURATION_SEC = Number(__ENV.TEST_DURATION_SEC || 40);
const BROADCAST_INTERVAL_SEC = Number(__ENV.BROADCAST_INTERVAL_SEC || 8);
const PAYLOAD_KB = Number(__ENV.PAYLOAD_KB || 4);

function buildRealisticLabelOverrides(triggerSentMs, payloadKb) {
  const overrides = {
    credit: {
      _perf_sent_ms: String(triggerSentMs),
      credit_total: "Tổng số tín chỉ (TC)",
      credit_theory: "Lý thuyết",
      credit_practice: "Thực hành",
    },
  };
  const targetBytes = Math.max(256, payloadKb * 1024);
  let idx = 1;
  while (JSON.stringify(overrides).length < targetBytes) {
    overrides[`section_${idx}`] = {
      title: `Nhãn tùy biến mục ${idx} cho mẫu đề cương chuẩn đào tạo đại học 2026`,
      note: "Dữ liệu mô phỏng cấu hình label_overrides kích thước thực tế khi Specialist phát hành mẫu.",
    };
    idx += 1;
  }
  return overrides;
}

export const options = {
  scenarios: {
    sse_subscribers: {
      executor: "constant-vus",
      vus: SUBSCRIBER_VUS,
      duration: `${TEST_DURATION_SEC}s`,
      exec: "runSubscriber",
    },
    specialist_broadcaster: {
      executor: "constant-vus",
      vus: 1,
      startTime: "6s",
      duration: `${Math.max(12, TEST_DURATION_SEC - 10)}s`,
      exec: "runBroadcaster",
    },
    lecturer_rest_readers: {
      executor: "constant-vus",
      vus: READER_VUS,
      startTime: "3s",
      duration: `${Math.max(15, TEST_DURATION_SEC - 5)}s`,
      exec: "runRestReader",
    },
  },
  thresholds: {
    sse_style_updated_e2e_ms: ["p(95)<1000", "p(99)<2000"],
    rest_syllabus_detail_ms: ["p(95)<1000"],
    rest_api_error_rate: ["rate<0.02"],
  },
};

export function runSubscriber() {
  const token = getVuToken(__VU);
  const url = buildSseUrl(token);
  const seenIds = new Set();

  sse.open(url, { timeout: `${TEST_DURATION_SEC}s` }, (client) => {
    client.on("event", (event) => {
      const receivedMs = Date.now();
      const payload = safeParseJson(event.data);
      if (!payload) return;

      const eventId = payload.event_id || event.id;
      if (eventId && seenIds.has(eventId)) return;
      if (eventId) seenIds.add(eventId);

      if (payload.action === "style_updated") {
        styleReceived.add(1);
        const sentMs = Number(payload?.label_overrides?.credit?._perf_sent_ms);
        if (!Number.isNaN(sentMs) && sentMs > 0) {
          styleE2eLatency.add(Math.max(0, receivedMs - sentMs));
        }
        return;
      }

      if (payload.action === "user_notification") {
        userNotifReceived.add(1);
      }
    });
  });
}

export function runBroadcaster() {
  const {
    specialist_token: specialistToken,
    template_id: templateId,
    template_block_layout: baseLayout,
  } = getTokenBundle();
  const triggerSentMs = Date.now();
  const layout =
    baseLayout && Object.keys(baseLayout).length > 0
      ? JSON.parse(JSON.stringify(baseLayout))
      : {};
  layout.label_overrides = layout.label_overrides || {};
  layout.label_overrides.credit = layout.label_overrides.credit || {};
  layout.label_overrides.credit._perf_sent_ms = String(triggerSentMs);

  const body = JSON.stringify({
    notify: true,
    block_layout: layout,
  });

  const res = http.patch(
    `${BASE_URL}/templates/${templateId}/style-config/`,
    body,
    {
      headers: {
        Authorization: `Bearer ${specialistToken}`,
        "Content-Type": "application/json",
      },
      timeout: "30s",
    },
  );

  specialistTriggerLatency.add(res.timings.duration);
  const ok = check(res, { "specialist style-config 200": (r) => r.status === 200 });
  restErrorRate.add(!ok);
  if (ok) {
    triggersSent.add(1);
  }
  sleep(BROADCAST_INTERVAL_SEC);
}

export function runRestReader() {
  const { user_syllabuses: userSyllabuses, syllabus_ids: syllabusIds } = getTokenBundle();
  const token = getVuToken(__VU);
  const headers = { Authorization: `Bearer ${token}` };

  const ownedList =
    userSyllabuses && userSyllabuses.length > 0
      ? userSyllabuses[(__VU - 1) % userSyllabuses.length]
      : syllabusIds;

  if (ownedList && ownedList.length > 0) {
    const sylId = ownedList[__ITER % ownedList.length];
    const resSyl = http.get(`${BASE_URL}/syllabuses/${sylId}/`, { headers });
    syllabusReadLatency.add(resSyl.timings.duration);
    const okSyl = check(resSyl, { "GET syllabus detail 200": (r) => r.status === 200 });
    restErrorRate.add(!okSyl);
  }

  const resNotif = http.get(`${BASE_URL}/notifications/?page=1&page_size=10`, { headers });
  notifReadLatency.add(resNotif.timings.duration);
  const okNotif = check(resNotif, { "GET notifications 200": (r) => r.status === 200 });
  restErrorRate.add(!okNotif);

  sleep(2);
}
