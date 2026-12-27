import sse from "k6/x/sse";
import { check, sleep } from "k6";
import { Counter, Rate, Trend } from "k6/metrics";
import { buildSseUrl, getVuToken, IS_SMOKE } from "./helpers.js";

const connectTime = new Trend("sse_stress_connect_time_ms", true);
const errorRate = new Rate("sse_stress_error_rate");
const rejected429Count = new Counter("sse_rejected_429_total");

export const options = {
  scenarios: {
    stepped_stress: {
      executor: "ramping-vus",
      startVUs: 0,
      stages: IS_SMOKE
        ? [
            { duration: "10s", target: 30 },
            { duration: "15s", target: 60 },
            { duration: "5s", target: 0 },
          ]
        : [
            { duration: "2m", target: 250 },
            { duration: "3m", target: 500 },
            { duration: "3m", target: 750 },
            { duration: "3m", target: 1000 },
            { duration: "3m", target: 1500 },
            { duration: "3m", target: 2000 },
            { duration: "1m", target: 0 },
          ],
      exec: "runLongConnection",
    },
    reconnect_storm: {
      executor: "ramping-arrival-rate",
      startRate: 5,
      timeUnit: "1s",
      preAllocatedVUs: IS_SMOKE ? 20 : 200,
      maxVUs: IS_SMOKE ? 50 : 500,
      stages: IS_SMOKE
        ? [
            { duration: "10s", target: 15 },
            { duration: "10s", target: 0 },
          ]
        : [
            { duration: "30s", target: 100 },
            { duration: "30s", target: 100 },
            { duration: "30s", target: 0 },
          ],
      startTime: IS_SMOKE ? "5s" : "5m",
      exec: "runReconnectBurst",
    },
  },
  thresholds: {
    sse_stress_error_rate: ["rate<0.05"],
  },
};

export function runLongConnection() {
  const token = getVuToken(__VU);
  const startedAt = Date.now();
  const res = sse.open(buildSseUrl(token), { timeout: "45s" }, (client) => {
    client.on("open", () => {
      connectTime.add(Date.now() - startedAt);
    });
  });

  if (res && res.status === 429) {
    rejected429Count.add(1);
    return;
  }
  const ok = check(res, { "stress SSE 200": (r) => r && r.status === 200 });
  errorRate.add(!ok);
}

export function runReconnectBurst() {
  const token = getVuToken(__VU);
  const startedAt = Date.now();
  const res = sse.open(buildSseUrl(token), { timeout: "3s" }, (client) => {
    client.on("open", () => {
      connectTime.add(Date.now() - startedAt);
    });
  });

  if (res && res.status === 429) {
    rejected429Count.add(1);
    return;
  }
  const ok = check(res, { "reconnect storm 200": (r) => r && r.status === 200 });
  errorRate.add(!ok);
  sleep(0.5);
}
