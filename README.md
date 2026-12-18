# Task Manager — Backend

FastAPI API shared by the web app and (future) mobile app. Uses SQLite locally and Turso (hosted libSQL) in production.

## Local development
```bash
cp .env.example .env        # set APP_PASSWORD and SECRET_KEY
uv sync
uv run uvicorn app.main:app --reload   # http://localhost:8000/docs
uv run pytest
uv run ruff check . && uv run ruff format .
```

## API (v1)
All routes are under `/api/v1`. Task routes need `Authorization: Bearer <token>`.

| Method | Path | Notes |
|---|---|---|
| GET | `/health` | |
| POST | `/auth/login` | `{"password": "..."}` → `{"access_token": "..."}` |
| GET | `/tasks` | `?date=YYYY-MM-DD` or `?from=&to=`, optional `&status=` |
| POST | `/tasks` | `{"title", "due_date", "notes?", "status?"}` |
| GET/PATCH/DELETE | `/tasks/{id}` | PATCH accepts any of `title, notes, due_date, status` |
| GET | `/tasks/home` | `?today=` → today's tasks + overdue open tasks, sorted: overdue, today open, today Completed, today Cancelled |
| GET | `/tasks/upcoming` | `?today=&q=&date=&cursor=&limit=7` → future tasks grouped by date (ascending) |
| GET | `/tasks/past` | `?today=&cursor=&limit=7` → past tasks grouped by date (descending) |

`status` is one of `Backlog` (default), `In Progress`, `Completed`, `Cancelled`.

`today` is the client's local date (`YYYY-MM-DD`; defaults to the server's date). Upcoming/past return
`{"groups": [{"date", "tasks": [...]}], "next_cursor"}` with `limit` dates per page; pass `next_cursor`
back as `cursor` for the next page (`null` means no more).

## Production (Vercel + Turso)
```bash
brew install tursodatabase/tap/turso
turso auth login
turso db create taskmanager
turso db show taskmanager --url     # libsql://... → use as sqlite+libsql://<host>?secure=true
turso db tokens create taskmanager
```
Vercel env vars: `DATABASE_URL`, `TURSO_AUTH_TOKEN`, `APP_PASSWORD`, `SECRET_KEY`, `ALLOWED_ORIGINS` (the web app URL).
Vercel auto-detects the FastAPI app (entrypoint `api/index.py`) and routes every path to it,
so no `vercel.json` rewrites are needed — a rewrite to `/api/index` would make every route 404.
