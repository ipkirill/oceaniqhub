# Photo / visual log

Date-stamped tank photos for coral growth comparison. Manual upload + mock placeholder; Pi Camera / schedule later.

## Behaviour

| Action | Result |
|---|---|
| Upload JPEG/PNG/WebP | Stored under `media/photos/{id}.*`, metadata in `config/photo_log.json` |
| Mock shot | Generated teal PNG (no camera) |
| Compare | UI picks two frames A/B side-by-side |
| Rotation | Keep last **60** photos (oldest file + meta removed) |

Metadata uses persist category `LOG` (SD-wear policy). Image files stay local for offline viewing; cloud outbox gets **metadata** events (`photos` stream) when Oceaniq Cloud sync is enabled. Binary object storage is a Go-cloud TODO.

## API

| Method | Path | Notes |
|---|---|---|
| GET | `/api/photos?limit=` | newest first |
| POST | `/api/photos` | multipart `file`, optional `note`, `taken_at` |
| POST | `/api/photos/mock` | `{ note?, taken_at? }` |
| PATCH | `/api/photos/{id}` | note / taken_at |
| DELETE | `/api/photos/{id}` | |
| GET | `/api/photos/{id}/file` | image bytes |

Journal: `photo_added`, `photo_deleted`.

## UI

Nav **Photos** → gallery, upload, mock, A/B compare. Dashboard link next to Tests / Water change.

## Out of scope (later)

Pi Camera / USB webcam, cron capture, AI coral diff, full cloud blob upload.
