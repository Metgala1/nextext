# NexText

NexText is a real-time messaging application built with a **Next.js** frontend and a **FastAPI** backend. It supports direct and group conversations, attachments, status updates, broadcast lists, voice/video calls, and live presence — all backed by PostgreSQL and WebSockets.

## Features

- **Direct and group conversations** — group member and admin management, group name/description/photo, mute, clear, leave.
- **Rich messaging** — text and file attachments (images, videos, documents), replies, forwarding, editing, deletion, reactions, delivered/read receipts, starring, pinning, and message search.
- **Status updates** — text, image, and video statuses with captions, audience/privacy controls, viewer lists, replies, reactions, and deletion.
- **Broadcast lists** — manage lists and recipients, send broadcast messages, and browse broadcast history.
- **Voice and video calls** — 1:1 WebRTC calls signaled over WebSockets, group calls via LiveKit, Metered TURN relay, ICE server configuration, call history, and automatic expiry of unanswered calls.
- **Contacts and blocking** — add/remove contacts and block/unblock users.
- **Realtime** — typing indicators, presence (online/offline/snapshot), message and reaction updates, and call lifecycle events.
- **Authentication** — phone number + OTP registration and login with HttpOnly session cookies.
- **UI** — responsive workspace with light/dark theme and in-app error notifications.

## Tech stack

| Layer | Technology |
| --- | --- |
| Frontend | Next.js 16 (App Router), React 19, TypeScript, Tailwind CSS v4, lucide-react |
| Realtime/calls (client) | WebSocket, WebRTC, `livekit-client` |
| Backend | FastAPI, SQLAlchemy 2 (async), Alembic, Pydantic Settings |
| Database | PostgreSQL (via `psycopg`) |
| Media storage | Supabase Storage (signed URLs) |
| Calls (server) | LiveKit, Metered TURN |
| Tooling | pnpm 11, pytest + pytest-asyncio, ruff |

## Repository layout

```text
.
├── src/                       # Next.js frontend
│   ├── app/                   # App Router pages: login, register, workspace routes
│   ├── components/            # UI components (chat, calls, status, broadcasts, auth…)
│   ├── contexts/              # Auth and error providers
│   ├── data/                  # Domain types and adapters
│   ├── hooks/                 # WebRTC and LiveKit call hooks
│   ├── lib/                   # API clients, WebSocket client, attachment workflow
│   └── styles/
├── public/                    # Static assets
├── backend/
│   ├── app/
│   │   ├── api/               # FastAPI routers
│   │   ├── core/              # Settings, security, phone utilities
│   │   ├── db/                # Engine/session setup
│   │   ├── dependencies/      # Auth dependencies
│   │   ├── models/            # SQLAlchemy models
│   │   ├── repositories/      # Data access
│   │   ├── schemas/           # Pydantic schemas
│   │   ├── services/          # Business logic
│   │   └── websockets/        # Connection manager and WS router
│   ├── migrations/            # Alembic migrations
│   ├── scripts/               # Maintenance scripts (attachment cleanup)
│   └── tests/                 # Backend test suite
├── Dockerfile                 # Frontend development container
└── package.json
```

## Getting started

### Prerequisites

- **Node.js** 20.9+ and **pnpm** 11.10.0
- **Python** 3.14+
- **PostgreSQL** running locally (or a remote URL)
- Optional: a **Supabase** project and storage bucket for media attachments
- Optional: **LiveKit** credentials for group calls, **Metered** TURN credentials for relay

Core text chat only requires PostgreSQL; media and calls degrade gracefully when their credentials aren't configured.

### 1. Backend

```bash
cd backend

python -m venv .venv
source .venv/bin/activate

pip install -e ".[dev]"

cp .env.example .env
# Edit .env — see environment variables below. Add TEST_DATABASE_URL even
# though only the test suite uses it; the settings object requires it at startup.

createdb nextext
alembic upgrade head

uvicorn app.main:app --reload --port 8000
```

The API is now at <http://localhost:8000>, with interactive docs at <http://localhost:8000/docs>.

### 2. Frontend

From the repository root:

```bash
pnpm install
```

Create `.env.local` with the backend URL:

```dotenv
NEXT_PUBLIC_API_URL=http://localhost:8000
```

Then start the dev server:

```bash
pnpm dev
```

Open <http://localhost:3000>. Register with a phone number in international E.164 format (for example `+2376XXXXXXXX`). In development, the API returns the OTP as `development_code` and the login screen displays it — no SMS provider is wired up yet.

## Environment variables

### Backend (`backend/.env`)

| Variable | Required | Description |
| --- | --- | --- |
| `DATABASE_URL` | Yes | SQLAlchemy URL, e.g. `postgresql+psycopg://user@localhost:5432/nextext` |
| `OTP_SECRET_KEY` | Yes | Secret used to derive and verify OTP codes |
| `TEST_DATABASE_URL` | Yes* | Test database URL; read at startup even when not running tests |
| `ENVIRONMENT` | No | `development` (default) or `production`; controls secure cookies and dev OTP codes |
| `FRONTEND_ORIGINS` | No | JSON array of allowed CORS origins; defaults to `http://localhost:3000` and `http://127.0.0.1:3000` |
| `SUPABASE_URL` / `SUPABASE_SECRET_KEY` | For media | Supabase project URL and storage key |
| `SUPABASE_STORAGE_BUCKET` | No | Bucket name, defaults to `nextext-media` |
| `MAX_ATTACHMENT_SIZE_BYTES` | No | Upload limit, defaults to 50 MB |
| `METERED_DOMAIN` / `METERED_TURN_API_KEY` | For TURN | Metered TURN relay credentials |
| `LIVEKIT_URL` / `LIVEKIT_API_KEY` / `LIVEKIT_API_SECRET` | For group calls | LiveKit project credentials |

\* `backend/.env.example` currently omits `TEST_DATABASE_URL`; add it to `.env` or startup will fail.

Alembic prefers `ALEMBIC_DATABASE_URL` if set, otherwise uses `DATABASE_URL`.

### Frontend

| Variable | Description |
| --- | --- |
| `NEXT_PUBLIC_API_URL` | Backend base URL; defaults to `http://localhost:8000` |

## API overview

REST endpoints are mounted under `/api/v1` (the database health check and root welcome route are the exceptions). Authentication uses the `nextext_session` HttpOnly cookie, set by `POST /api/v1/auth/login` and sent automatically by the client (`credentials: "include"`).

| Prefix | Responsibilities |
| --- | --- |
| `/auth` | Request/confirm OTP, register, login, current user (`/me`), logout |
| `/users` | Update own profile (`PATCH /me`) |
| `/contacts` | List/add/remove contacts |
| `/blocks` | List/add/remove blocked users |
| `/conversations` | Conversations, groups, members and admins, clear, mute, leave |
| `/conversations/{id}/messages` | Send/list/edit/delete messages, forward, star, pin, reactions, receipts |
| `/messages` | Starred messages (`/starred`) |
| `/attachments` | Upload, confirm, and sign attachment URLs |
| `/statuses` | Publish feed, view, viewers, replies, reactions, delete |
| `/broadcasts` | Broadcast lists, recipients, messages, history |
| `/calls` | Call setup/signaling, history, group calls, ICE servers, LiveKit tokens |
| `/ws` | WebSocket connection (cookie-authenticated) |
| `/health/database` | Database health check |

### Realtime events

After connecting to `/api/v1/ws`, clients join per-conversation rooms and exchange events such as:

- `message.created`, `inbox.message.created`, `message.updated`, `message.deleted`
- `message.delivered`, `message.read` and their `.acknowledged` confirmations
- `typing.started` / `typing.stopped`
- `presence.online` / `presence.offline` / `presence.snapshot`
- `message.reaction.updated`, `status.reaction`, `status.reaction.deleted`
- `call.*` and `group_call.*` lifecycle events (`incoming`, `offer`, `answer`, `accepted`, `rejected`, `ended`, `participant_joined`, …)

See `src/lib/websocket/events.ts` for the full typed event list.

## Database and migrations

Run Alembic commands from `backend/` with the virtual environment active:

```bash
alembic upgrade head                    # apply migrations
alembic revision --autogenerate -m "…"  # create a migration after model changes
alembic downgrade -1                    # roll back one migration
```

## Testing and checks

```bash
# Backend (from backend/, venv active)
pytest
ruff check .

# Frontend (from the repository root)
pnpm lint
pnpm build
```

Backend tests use a dedicated PostgreSQL database from `TEST_DATABASE_URL`.

## Maintenance

Remove abandoned attachment uploads that were never linked to a message:

```bash
cd backend
python -m scripts.cleanup_attachments
```

## Docker (frontend dev container)

The included `Dockerfile` installs the frontend dependencies and runs the Next.js development server on port 3000:

```bash
docker build -t nextext-web .
docker run --rm -p 3000:3000 nextext-web
```

This is a development container only — it runs `pnpm dev`, includes no backend, and there is currently no `.dockerignore`, so local files such as `.env` and `node_modules` are copied into the image. Add a `.dockerignore` and a production build stage before using it for deployment.

## Development notes

- **OTP delivery:** codes are generated and verified by the backend but not sent via SMS. Development responses include `development_code`; integrate an SMS provider before production.
- **Session cookies:** login sets a 30-day HttpOnly, `SameSite=Lax` cookie (secure in production). Logging in or out also closes existing WebSocket connections for the user.
- **Call expiry:** an in-process worker started by the FastAPI lifespan expires unanswered calls.
- **No license** has been specified for this repository yet.

## Roadmap ideas

- SMS/OTP delivery integration
- Production builds, Docker Compose, and CI
- Push notifications for offline users
- End-to-end encryption
