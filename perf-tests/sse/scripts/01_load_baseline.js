import sse from "k6/x/sse";
import { check } from "k6";
import { Counter, Gauge, Rate, Trend } from "k6/metrics";
import { buildSseUrl, getVuToken, IS_SMOKE, safeParseJson } from "./helpers.js";

const sseConnectTime = new Trend("sse_connect_time_ms", true);
const sseEventsReceived = new Counter("sse_events_received_total");
const sseActiveVus = new Gauge("sse_client_active_connections");
const sseErrorRate = new Rate("sse_connection_error_rate");

const HOLD_SECONDS = Number(__ENV.HOLD_SECONDS || (IS_SMOKE ? 15 : 60));

export const options = {
  scenarios: {
    sse_load: {
      executor: "ramping-vus",
      startVUs: 0,
      stages: IS_SMOKE
        ? [
            { duration: "10s", target: 20 },
            { duration: "20s", target: 20 },
            { duration: "5s", target: 0 },
          ]
        : [
            { duration: "3m", target: 100 },
            { duration: "5m", target: 100 },
            { duration: "3m", target: 300 },
            { duration: "10m", target: 300 },
            { duration: "3m", target: 500 },
            { duration: "10m", target: 500 },
            { duration: "2m", target: 0 },
          ],
      gracefulRampDown: "10s",
    },
  },
  thresholds: {
    sse_connect_time_ms: ["p(95)<500", "p(99)<1000"],
    sse_connection_error_rate: ["rate<0.005"],
  },
};

export default function () {
  const token = getVuToken(__VU);
  const url = buildSseUrl(token);
  const startedAt = Date.now();
  let connected = false;

  const response = sse.open(url, { timeout: `${HOLD_SECONDS}s` }, (client) => {
    client.on("open", () => {
      connected = true;
      sseConnectTime.add(Date.now() - startedAt);
      sseActiveVus.add(1);
      sseErrorRate.add(0);
    });

    client.on("event", (event) => {
      const payload = safeParseJson(event.data);
      if (payload) {
        sseEventsReceived.add(1, { action: payload.action || "unknown" });
      }
    });

    client.on("error", (err) => {
      const msg = String(err || "").toLowerCase();
      if (msg.includes("context canceled") || msg.includes("context deadline exceeded")) {
        return;
      }
      sseErrorRate.add(1);
    });
  });

  if (connected) {
    sseActiveVus.add(0);
  }

  const ok = check(response, {
    "SSE status is 200": (r) => r && r.status === 200,
  });
  if (!ok) {
    sseErrorRate.add(1);
  }
}
