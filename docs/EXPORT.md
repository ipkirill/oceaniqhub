# Export / backup

Local download of this hub’s tank data (one Pi = one tank). No cloud required. Formats align with future Oceaniq Cloud ingest (`stream` / `kind` / `payload`).

## JSON backup

`GET /api/export/backup.json` → attachment `oceaniqhub-backup-YYYYMMDD.json`

```json
{
  "version": 1,
  "exported_at": "...",
  "format": "oceaniqhub.backup",
  "tank": { "name", "tank_id", "volume_l" },
  "parameters": { },
  "devices": [ ],
  "probes": [ ],
  "scenes": { },
  "cloud_prefs": { },
  "alarms_history": [ ],
  "alarms_active": [ ],
  "journal": [ ],
  "tests": [ ],
  "feed_log": [ ],
  "water_changes": [ ],
  "maintenance": [ ],
  "ingest_hint": { }
}
```

- Device token is **never** included in `cloud_prefs`.
- Photo binaries are not packaged (SD-safe). Metadata stays in normal photo APIs.
- Import / restore UI is out of scope; this JSON is the intended future restore shape.

## CSV

UTF-8 with BOM (Excel-friendly), header row:

| Path | File | Contents |
|---|---|---|
| `GET /api/export/tests.csv` | `oceaniqhub-tests-YYYYMMDD.csv` | Manual test log |
| `GET /api/export/alarms.csv` | `oceaniqhub-alarms-YYYYMMDD.csv` | Alarm history |
| `GET /api/export/journal.csv` | `oceaniqhub-journal-YYYYMMDD.csv` | Recent journal (≤250) |

## Auth & journal

All export routes require **admin**. Each download logs `export_downloaded` with `params.kind` ∈ `backup` | `tests` | `alarms` | `journal`.

## UI

Settings → **Export / backup** (`/settings/export`): download buttons use authenticated `apiFetch` + blob save.

## Files

| Path | Role |
|---|---|
| `backend/app/services/export_backup.py` | Build dict + CSV strings |
| `backend/app/api/routes.py` | `/api/export/*` |
| `frontend/src/pages/settings/SettingsExportPage.tsx` | Settings page |

## Out of scope

- Import / restore UI
- Photo binary archive
- Pushing the backup file as a single cloud blob (outbox already syncs streams when cloud is configured)
