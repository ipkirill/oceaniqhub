# Oceaniq Cloud + SD wear

Local-first control on the Raspberry Pi. Optional cloud sync keeps the **SD card almost write-free**: logs and history live in RAM and flush to the cloud; only essential config hits the card when the link is down.

Hub never requires cloud accounts to run the aquarium.

## Tenancy model (locked in)

| Layer | Rule |
|---|---|
| **Hub (Pi)** | Exactly **one** aquarium. No local multi-tank. |
| **Oceaniq Cloud** (future) | One **user** → many **tanks**; each tank enrolls **one** hub **device** (token). Multi-aquarium UI lives in the cloud, not on the Pi. |

Hub already carries cloud identity for that single tank:

- `tank_id` in `config/cloud.json` / Settings → Oceaniq Cloud
- `CLOUD_DEVICE_TOKEN` in `.env` (device Bearer for ingest)

When the Go cloud ships, enroll binds this Pi to one cloud tank; a second aquarium needs a **second Pi** (or another hub), not a second tank namespace on the same board.

```text
User account (cloud)
 ├── Tank A  ←── Device token ←── Pi A (OceaniqHub)
 ├── Tank B  ←── Device token ←── Pi B
 └── …
```

## Hub behaviour

### SD modes (`sd_mode`)

| Mode | When |
|---|---|
| `always` | Dev / Mac — every save writes `config/*.json` |
| `essential_offline` | **Pi default** — write `tank_params` / `devices` / `probes` only if cloud is disabled or unreachable; log files (`test_log`, `feed_log`, `water_changes`, `maintenance`) stay RAM-only |
| `memory` | Never write SD (use only with tmpfs / special setups) |

Implementation: [`backend/app/services/persist.py`](../backend/app/services/persist.py). Last-resort overflow: append-only `config/offline_spool.jsonl` (capped) when the RAM outbox is full **and** offline.

### Cloud client (scaffold)

[`backend/app/integrations/cloud.py`](../backend/app/integrations/cloud.py)

- Prefs: `config/cloud.json` (no secrets)
- Secret: `CLOUD_DEVICE_TOKEN` in `.env` (API returns masked `••••last4` only)
- Outbox streams: `journal`, `alarms`, `config`, optional `sensors`
- Flush loop → `POST {base_url}/v1/ingest` (404/501 = cloud not built yet — expected)
- Health → `GET {base_url}/v1/health`
- HTTPS required when `verify_tls` (HTTP only with `CLOUD_ALLOW_INSECURE=true`)

### Hub API

| Method | Path |
|---|---|
| GET | `/api/cloud` |
| PATCH | `/api/cloud` |
| POST | `/api/cloud/test` |

UI: **Settings → Oceaniq Cloud**.

### Logging

On `ENVIRONMENT=pi`, root log level is **WARNING** (stdout only — no log files on SD).

---

## Go cloud server — deferred

**Not building the Go API right now.** Hub-side outbox, prefs, and SD-wear modes already work; ingest still expects a future server (`404`/`501` is normal).

When resumed, prefer a `cloud/` module in this monorepo (or split later). Default local store: SQLite; Postgres later.

### Design sketch (keep for later)

**Tenancy:** User → many Tanks → one Device (hub) per tank. Hub stays single-tank; cloud is where multi-aquarium dashboards live.

```text
Hub --Bearer device token--> Go API -- SQLite/Postgres
User JWT ------------------> Go API -- blobs/photos
                             Go API -- multi-tank web/app
```

**Device API:** `GET /v1/health`, `GET /v1/devices/me`, `POST /v1/ingest`  
`{ items: [{ ts, stream, kind, tank_id, payload }] }` — must match hub client in `backend/app/integrations/cloud.py`. Ingest rejects mismatched `tank_id` vs device scope.

**User API:** register/login/refresh JWT; `GET /v1/tanks` (all tanks for account); enroll device (token once, store hash); events; config GET/PUT; photo upload.

**Stack sketch:** Go + chi + SQLite (local) / Postgres (prod) + JWT/bcrypt; local HTTP + hub `CLOUD_ALLOW_INSECURE=true`.

Remote ACK / mode change = phase 2 after ingest is solid. Local multi-tank on one Pi is **out of scope**.

### TODO checklist (unchanged backlog)

Build as `cloud/` here or separate repo `oceaniq-cloud`. Language: **Go**.

### Tenancy & auth

- [ ] Models: `User` → many `Tank` → many `Device` (hub enroll)
- [ ] User auth for web/app: email/password **or** OIDC; JWT access + refresh
- [ ] Device auth: scoped **device tokens** (create on enroll, rotate, revoke); store **hash only** at rest
- [ ] Authorization: user may only see/mutate own tanks; device token scoped to one tank
- [ ] Rate limits per IP / per device; audit log for enroll/revoke/admin

### HTTP API (contract with hub)

- [ ] `GET /v1/health` — liveness
- [ ] `GET /v1/devices/me` — validate Bearer + return tank_id / device meta
- [ ] `POST /v1/devices/enroll` — user session creates device + returns token once
- [ ] `POST /v1/ingest` — batch `{ items: [{ ts, stream, kind, tank_id, payload }] }`
- [ ] `GET /v1/tanks` / `GET /v1/tanks/{id}` — list for signed-in user
- [ ] `GET /v1/tanks/{id}/events` — journal/alarm history
- [ ] `GET/PUT /v1/tanks/{id}/config` — desired/last-known config snapshot (hub pull later)
- [ ] TLS everywhere (Let's Encrypt / reverse proxy); HSTS

### Storage

- [ ] Postgres for users, tanks, devices, events, config revisions (SQLite OK for first local cut)
- [ ] Object storage for photo / visual log (see `docs/PHOTOS.md`) — hub already enqueues `photos` meta on ingest; accept binary upload / signed URLs
- [ ] Retention policies (e.g. sensor samples 30–90d, journal longer)
- [ ] Backups / PITR

### Product rules

- [ ] Hub local control never blocked if cloud is down
- [ ] No mandatory cloud for OceaniqHub install (optional sync only)
- [ ] Multi-aquarium dashboard for one account (**cloud only** — not on the Pi)
- [ ] One device token ↔ one tank ↔ one hub
- [ ] Remote ACK / mode change — **phase 2** (after ingest is solid)

### Ops

- [ ] Deploy docs (Docker / systemd)
- [ ] Metrics + structured logs (not on the Pi SD)
- [ ] Integration test against hub `POST /api/cloud/test`

---

## Related roadmap

See `ROADMAP.md` — Go cloud (#15) and local multi-tank (#16) are **deferred**; next local item is **Scenes (#17)**. Export/backup can share ingest/export formats later.
