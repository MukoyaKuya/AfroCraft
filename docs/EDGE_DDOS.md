# Edge DDoS protection (Cloudflare + app layers)

Volumetric DDoS is best handled **in front of** the app. Ujuzi.Space rate limits
and temporary IP blocks reduce application abuse; they will not absorb multi-Gbps
floods. Put Cloudflare (or equivalent CDN/WAF) in orange-cloud mode for public
DNS, then keep Caddy/nginx as the origin reverse proxy.

## Recommended production layout

```
Internet → Cloudflare (CDN/WAF, orange cloud)
        → Caddy (TLS to origin, body size, headers)
        → Daphne / Django (AbuseThrottleMiddleware, ratelimits, honeypots)
```

Nginx (`nginx/nginx.conf`) is an alternate edge for local/docker setups with
`limit_req` / `limit_conn`. Stock `caddy:2-alpine` does **not** include a
rate-limit module — do not expect Caddy alone to throttle floods.

## Django settings

| Setting | Purpose |
|--------|---------|
| `BEHIND_CLOUDFLARE=True` | Trust `CF-Connecting-IP` when `REMOTE_ADDR` is a trusted proxy |
| `ABUSE_THROTTLE_ENABLED` | Soft 429 / hard temp `BlockedIP` (default: on when `DEBUG=False`) |
| `WS_CONNECTION_CAP_ENABLED` | Cap public WebSocket connects per IP |

Set in the environment (see `.env.example`):

```bash
BEHIND_CLOUDFLARE=True
```

Only enable `BEHIND_CLOUDFLARE` when Cloudflare (or a proxy that sets
`CF-Connecting-IP`) sits in front of Caddy. Spoofed headers from the open
internet are ignored unless `REMOTE_ADDR` is in `TRUSTED_PROXY_IPS`.

## What the app already does

- **Nginx** (optional): per-IP request and connection limits; tighter zones for login/register/password-reset.
- **AbuseThrottleMiddleware**: after ~60 req/10s → 429; ~120 → temporary IP block (~15 min). Exempts `/static/`, `/media/`, `/webhooks/`, `/health`, `/flower/`. Never auto-blocks loopback.
- **WebSocket caps**: SkillHub feed + job board connections limited per IP.
- **Auth**: django-ratelimit on login/register/password-reset; honeypot field on those forms.

## Checklist after go-live

1. Orange-cloud the apex and `www` (and API host if separate).
2. Set `BEHIND_CLOUDFLARE=True` on the origin.
3. Confirm real client IPs appear in security logs (not only Cloudflare edge IPs).
4. Keep Cloudflare under-attack / WAF rules available for incident response.
