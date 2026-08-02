const SITEVERIFY_URL = 'https://challenges.cloudflare.com/turnstile/v0/siteverify'
const GATE_PATH = '/__traffic-rag-edge-turnstile'
const COOKIE_NAME = '__Host-traffic-rag-edge'
const CLEARANCE_TTL_SECONDS = 8 * 60 * 60
const MAX_TOKEN_LENGTH = 2048
const encoder = new TextEncoder()

function base64UrlEncode(bytes) {
  let binary = ''
  for (const byte of bytes) binary += String.fromCharCode(byte)
  return btoa(binary).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/g, '')
}

function readCookie(header, name) {
  if (!header) return ''
  for (const part of header.split(';')) {
    const [key, ...value] = part.trim().split('=')
    if (key === name) return value.join('=')
  }
  return ''
}

function safeReturnPath(value) {
  if (typeof value !== 'string' || !value.startsWith('/') || value.startsWith('//')) return '/'
  return value
}

function constantTimeEqual(left, right) {
  if (!left || !right || left.length !== right.length) return false
  let difference = 0
  for (let index = 0; index < left.length; index += 1) {
    difference |= left.charCodeAt(index) ^ right.charCodeAt(index)
  }
  return difference === 0
}

async function sign(payload, secret) {
  const key = await crypto.subtle.importKey(
    'raw',
    encoder.encode(secret),
    { name: 'HMAC', hash: 'SHA-256' },
    false,
    ['sign'],
  )
  const signature = await crypto.subtle.sign('HMAC', key, encoder.encode(payload))
  return base64UrlEncode(new Uint8Array(signature))
}

async function issueClearance(secret, now, randomValues) {
  const expiry = Math.floor(now() / 1000) + CLEARANCE_TTL_SECONDS
  const nonce = new Uint8Array(18)
  randomValues(nonce)
  const payload = `v1.${expiry}.${base64UrlEncode(nonce)}`
  return `${payload}.${await sign(payload, secret)}`
}

async function hasValidClearance(request, secret, now) {
  const value = readCookie(request.headers.get('cookie'), COOKIE_NAME)
  const parts = value.split('.')
  if (parts.length !== 4 || parts[0] !== 'v1') return false
  const expiry = Number(parts[1])
  if (!Number.isSafeInteger(expiry) || expiry <= Math.floor(now() / 1000)) return false
  const payload = parts.slice(0, 3).join('.')
  const expected = await sign(payload, secret)
  return constantTimeEqual(parts[3], expected)
}

function securityHeaders(contentType) {
  return new Headers({
    'cache-control': 'no-store, max-age=0',
    'content-security-policy': "default-src 'none'; base-uri 'none'; form-action 'self'; frame-src https://challenges.cloudflare.com; script-src 'unsafe-inline' https://challenges.cloudflare.com https://static.cloudflareinsights.com; style-src 'unsafe-inline'; connect-src 'self' https://cloudflareinsights.com; img-src 'self' data:",
    'content-type': contentType,
    'referrer-policy': 'no-referrer',
    'x-content-type-options': 'nosniff',
    'x-frame-options': 'DENY',
  })
}

function htmlEscape(value) {
  return value.replace(/[&<>"']/g, (character) => ({
    '&': '&amp;',
    '<': '&lt;',
    '>': '&gt;',
    '"': '&quot;',
    "'": '&#39;',
  })[character])
}

function challengeResponse(siteKey) {
  const headers = securityHeaders('text/html; charset=UTF-8')
  return new Response(`<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1" />
    <title>Xác minh truy cập</title>
    <script id="traffic-rag-edge-turnstile-api" src="https://challenges.cloudflare.com/turnstile/v0/api.js?render=explicit" defer><\/script>
    <style>
      :root { color-scheme: light dark; font-family: system-ui, sans-serif; }
      body { display: grid; min-height: 100vh; margin: 0; place-items: center; background: #f7fafc; color: #182230; }
      main { box-sizing: border-box; width: min(92vw, 30rem); padding: 2rem; border: 1px solid #d6dde7; border-radius: 1rem; background: #fff; box-shadow: 0 18px 48px #1e293b19; text-align: center; }
      h1 { font-size: 1.25rem; margin: 0 0 .75rem; }
      p { line-height: 1.5; margin: 0 0 1.25rem; }
      #turnstile { display: grid; justify-content: center; min-height: 65px; }
      #message { color: #9b1c1c; min-height: 1.4rem; margin-top: .75rem; }
      @media (prefers-color-scheme: dark) { body { background: #101828; color: #edf2f7; } main { background: #1d2939; border-color: #344054; } }
    </style>
  </head>
  <body>
    <main>
      <h1>Xác minh trước khi truy cập</h1>
      <p>Cloudflare đang kiểm tra để bảo vệ dịch vụ khỏi lưu lượng tự động.</p>
      <div id="turnstile" role="group" aria-label="Xác minh Turnstile"></div>
      <p id="message" role="status" aria-live="polite"></p>
    </main>
    <script>
      const message = document.getElementById('message');
      const returnTo = window.location.pathname + window.location.search;
      let widgetId = null;
      const renderTurnstile = () => {
        const api = window.turnstile;
        if (!api || typeof api.render !== 'function') {
          message.textContent = 'Không thể tải xác minh. Hãy tải lại trang.';
          return;
        }
        if (widgetId !== null) return;
        widgetId = api.render('#turnstile', {
          sitekey: '${htmlEscape(siteKey)}',
          action: 'edge_entry',
          callback: async (token) => {
            message.textContent = 'Đang xác minh…';
            try {
              const response = await fetch('${GATE_PATH}', {
                method: 'POST',
                headers: { 'content-type': 'application/json' },
                credentials: 'same-origin',
                body: JSON.stringify({ token, return_to: returnTo }),
              });
              const payload = await response.json();
              if (!response.ok || !payload.ok) throw new Error('verification failed');
              window.location.replace(payload.redirect_to || '/');
            } catch (_) {
              message.textContent = 'Xác minh chưa thành công. Hãy thử lại.';
              if (widgetId !== null && typeof api.reset === 'function') api.reset(widgetId);
            }
          },
          'error-callback': () => { message.textContent = 'Không thể xác minh. Hãy thử lại.'; },
          'expired-callback': () => { message.textContent = 'Phiên xác minh đã hết hạn. Hãy thử lại.'; },
        });
      };
      let readySubscribed = false;
      const waitForTurnstile = () => {
        if (widgetId !== null) return;
        const api = window.turnstile;
        if (!api) {
          window.setTimeout(waitForTurnstile, 50);
          return;
        }
        if (typeof api.ready === 'function') {
          if (readySubscribed) return;
          readySubscribed = true;
          api.ready(renderTurnstile);
          return;
        }
        if (typeof api.render === 'function') {
          renderTurnstile();
          return;
        }
        window.setTimeout(waitForTurnstile, 50);
      };
      waitForTurnstile();
    <\/script>
  </body>
</html>`, { status: 200, headers })
}

function jsonResponse(status, payload) {
  return new Response(JSON.stringify(payload), {
    status,
    headers: securityHeaders('application/json; charset=UTF-8'),
  })
}

async function verifyTurnstile(token, request, env, fetchImpl) {
  const form = new FormData()
  form.set('secret', env.TURNSTILE_SECRET)
  form.set('response', token)
  const remoteIp = request.headers.get('cf-connecting-ip')
  if (remoteIp) form.set('remoteip', remoteIp)
  let response
  try {
    response = await fetchImpl(SITEVERIFY_URL, { method: 'POST', body: form })
  } catch (_) {
    return false
  }
  if (!response.ok) return false
  let result
  try {
    result = await response.json()
  } catch (_) {
    return false
  }
  return result?.success === true && result.hostname === env.EDGE_GATE_HOSTNAME && result.action === 'edge_entry'
}

export default {
  async fetch(request, env, ctx) {
    if (env.EDGE_GATE_ENABLED !== 'true') return fetch(request)
    const url = new URL(request.url)
    if (url.hostname !== env.EDGE_GATE_HOSTNAME) return new Response('not found', { status: 404 })
    if (!env.TURNSTILE_SECRET || !env.EDGE_GATE_COOKIE_SECRET || !env.TURNSTILE_SITE_KEY) {
      return new Response('edge gate unavailable', { status: 503, headers: securityHeaders('text/plain; charset=UTF-8') })
    }
    if (url.pathname === GATE_PATH) {
      if (request.method !== 'POST') return new Response('not found', { status: 404 })
      let payload
      try {
        payload = await request.json()
      } catch (_) {
        return jsonResponse(400, { ok: false })
      }
      const token = typeof payload?.token === 'string' ? payload.token : ''
      if (!token || token.length > MAX_TOKEN_LENGTH) return jsonResponse(403, { ok: false })
      if (!(await verifyTurnstile(token, request, env, fetch))) return jsonResponse(403, { ok: false })
      const clearance = await issueClearance(env.EDGE_GATE_COOKIE_SECRET, () => Date.now(), (bytes) => crypto.getRandomValues(bytes))
      const headers = securityHeaders('application/json; charset=UTF-8')
      headers.set('set-cookie', `${COOKIE_NAME}=${clearance}; Max-Age=${CLEARANCE_TTL_SECONDS}; Path=/; Secure; HttpOnly; SameSite=Lax`)
      return new Response(JSON.stringify({ ok: true, redirect_to: safeReturnPath(payload.return_to) }), { status: 200, headers })
    }
    if (await hasValidClearance(request, env.EDGE_GATE_COOKIE_SECRET, () => Date.now())) return fetch(request)
    if (request.method === 'HEAD') return new Response(null, { status: 401, headers: securityHeaders('text/plain; charset=UTF-8') })
    if (request.method !== 'GET') return jsonResponse(403, { ok: false })
    return challengeResponse(env.TURNSTILE_SITE_KEY)
  },
}
