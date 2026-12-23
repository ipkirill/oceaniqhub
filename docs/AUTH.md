# Access control (passwords)

No username — only a password unlock. Roles:

| Role | Default password | Can |
|---|---|---|
| **guest** | — | View dashboard, alarms, journal, tests, photos, water-change, most settings (read) |
| **admin** | `admin` | Controls, ACK, feed/maintenance, equipment, setpoints, probes, cloud prefs, photo/test writes |
| **developer** | `developer` | Everything admin can + Alarm lab / simulators (`/settings/lab`) |

Developer is checked first if both passwords match the same string.

## Session

Unlock returns a signed HMAC token (~10 years TTL). The browser stores it in `localStorage` (`oceaniqhub.auth.token`) and sends `Authorization: Bearer …` (and `X-Oceaniq-Token`) on API calls. **No auto-logout** — use **Lock** in the nav when you want guest mode again.

Set a stable `AUTH_SECRET` on production Pi so tokens survive password-material changes. If empty, the secret is derived from the password pair (tokens break if you change passwords).

## Config (`.env`)

```env
AUTH_SECRET=
AUTH_ADMIN_PASSWORD=admin
AUTH_DEVELOPER_PASSWORD=developer
```

## API

- `GET /api/auth/me` — current role (+ whether passwords are configured)
- `POST /api/auth/unlock` — `{ "password": "…" }` → `{ role, token, expires_at }`
- `POST /api/auth/lock` — journal-only; client drops the token

Mutating routes require admin (or developer). Lab + `/api/simulate/*` require developer.

## UI

Nav shows role + Unlock / Lock. Password modal matches the dashboard glass look. Guest actions that need admin open the unlock dialog (and API `403` also opens it).
