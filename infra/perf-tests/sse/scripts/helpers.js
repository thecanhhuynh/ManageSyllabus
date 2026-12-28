import { SharedArray } from "k6/data";

export const BASE_URL = (__ENV.BASE_URL || "http://host.docker.internal:8000").replace(/\/+$/, "");
export const TOKENS_FILE = __ENV.TOKENS_FILE || "/scripts/tokens.json";
export const IS_SMOKE = __ENV.SMOKE === "1";

const tokenBundle = new SharedArray("sse_token_bundle", () => {
  const raw = open(TOKENS_FILE);
  return [JSON.parse(raw)];
});

export function getTokenBundle() {
  return tokenBundle[0];
}

export function getVuToken(vuId) {
  const { tokens } = getTokenBundle();
  if (!tokens || tokens.length === 0) {
    throw new Error("tokens.json khong co VU token nao. Hay chay seed_sse_perf_tokens truoc.");
  }
  return tokens[(vuId - 1) % tokens.length];
}

export function buildSseUrl(token) {
  return `${BASE_URL}/sse/sync-stream/?token=${encodeURIComponent(token)}`;
}

export function safeParseJson(rawData) {
  if (!rawData) return null;
  try {
    return JSON.parse(rawData);
  } catch {
    return null;
  }
}
