import sse from "k6/x/sse";
import { check, sleep } from "k6";
import { Counter, Rate, Trend } from "k6/metrics";
import { buildSseUrl, getVuToken, IS_SMOKE, safeParseJson } from "./helpers.js";

const soakConnectTime = new Trend("sse_soak_connect_time_ms", true);
const soakErrorRate = new Rate("sse_soak_error_rate");
const soakEventsReceived = new Counter("sse_soak_events_received_total");

const SOAK_VUS = Number(__ENV.SOAK_VUS || (IS_SMOKE ? 20 : 300));
const SOAK_DURATION = __ENV.SOAK_DURATION || (IS_SMOKE ? "1m" : "4h");
const SESSION_TTL_SEC = Number(__ENV.SESSION_TTL_SEC || (IS_SMOKE ? 25 : 900));

export const options = {
  scenarios: {
    soak_endurance: {
      executor: "ramping-vus",
      startVUs: 0,
      stages: [
        { duration: IS_SMOKE ? "10s" : "3m", target: SOAK_VUS },
        { duration: SOAK_DURATION, target: SOAK_VUS },
        { duration: IS_SMOKE ? "10s" : "2m", target: 0 },
      ],
      gracefulRampDown: "15s",
    },
  },
  thresholds: {
    sse_soak_connect_time_ms: ["p(95)<500"],
    sse_soak_error_rate: ["rate<0.005"],
  },
};

export default function () {
  const token = getVuToken(__VU);
  const startedAt = Date.now();
  // Tạo độ lệch nhẹ (jitter) để mô phỏng 5% client luân phiên reconnect đều đặn
  const jitterSec = Math.floor((__VU % 20) * (SESSION_TTL_SEC * 0.02));
  const holdSec = SESSION_TTL_SEC + jitterSec;

  const res = sse.open(buildSseUrl(token), { timeout: `${holdSec}s` }, (client) => {
    client.on("open", () => {
      soakConnectTime.add(Date.now() - startedAt);
    });

    client.on("event", (event) => {
      const payload = safeParseJson(event.data);
      if (payload) {
        soakEventsReceived.add(1, { action: payload.action || "unknown" });
      }
    });
  });

  const ok = check(res, { "soak SSE 200": (r) => r && r.status === 200 });
  soakErrorRate.add(!ok);
  sleep(2);
}
