const DEFAULT_HEALTH_URL = "https://apihoidapgiaothong.pqt69.site/health/live";
const STATE_KEY = "traffic-rag-deadman-state";

export default {
  async scheduled(_event, env, ctx) {
    ctx.waitUntil(checkHealth(env));
  },

  async fetch(_request, env) {
    const result = await checkHealth(env);
    return Response.json(result, { status: result.ok ? 200 : 503 });
  },
};

async function checkHealth(env) {
  const healthUrl = env.HEALTH_URL || DEFAULT_HEALTH_URL;
  const previous = await readState(env);
  const checkedAt = new Date().toISOString();
  let ok = false;
  let errorClass = "";

  try {
    const response = await fetch(healthUrl, {
      method: "GET",
      cf: { cacheTtl: 0, cacheEverything: false },
      signal: AbortSignal.timeout(5000),
    });
    ok = response.ok;
    if (!ok) errorClass = `http_${response.status}`;
  } catch (error) {
    errorClass = error && error.name ? error.name : "fetch_error";
  }

  if (!ok && previous.status !== "down") {
    await sendTelegram(env, {
      severity: "CRITICAL",
      event_code: "external_health_down",
      current: errorClass || "unavailable",
      threshold: "health_live_ok",
      checked_at: checkedAt,
    });
  }

  if (ok && previous.status === "down") {
    await sendTelegram(env, {
      severity: "RECOVERY",
      event_code: "external_health_recovered",
      current: "ok",
      threshold: "health_live_ok",
      checked_at: checkedAt,
    });
  }

  await writeState(env, { status: ok ? "up" : "down", checked_at: checkedAt, error_class: errorClass });
  return { ok, checked_at: checkedAt, error_class: errorClass };
}

async function readState(env) {
  if (!env.DEADMAN_STATE) return { status: "unknown" };
  const raw = await env.DEADMAN_STATE.get(STATE_KEY);
  if (!raw) return { status: "unknown" };
  try {
    return JSON.parse(raw);
  } catch {
    return { status: "unknown" };
  }
}

async function writeState(env, state) {
  if (!env.DEADMAN_STATE) return;
  await env.DEADMAN_STATE.put(STATE_KEY, JSON.stringify(state));
}

async function sendTelegram(env, event) {
  const token = env.TELEGRAM_BOT_TOKEN;
  const chatId = env.TELEGRAM_ALERT_CHAT_ID;
  if (!token || !chatId) return { sent: false, error_class: "missing_telegram_config" };

  const text = [
    `[${event.severity}] ${event.event_code}`,
    `env=${env.ENVIRONMENT || "production"} release=${env.RELEASE_ID || "unknown"}`,
    `metric=health_live current=${event.current} threshold=${event.threshold}`,
    `checked_at=${event.checked_at}`,
    "action=Check Cloudflare tunnel, FastAPI process, and Daytona sandbox health.",
  ].join("\n");

  const response = await fetch(`https://api.telegram.org/bot${token}/sendMessage`, {
    method: "POST",
    headers: { "content-type": "application/x-www-form-urlencoded" },
    body: new URLSearchParams({ chat_id: chatId, text }),
    signal: AbortSignal.timeout(5000),
  });
  return { sent: response.ok, error_class: response.ok ? "" : `http_${response.status}` };
}
