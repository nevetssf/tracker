# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

A multi-marketplace price tracking application that monitors item listings, tracks price changes, and presents data through a web interface. Currently supports eBay with plans to add KEH.com, MPB.com, and other photography equipment marketplaces. The system runs scheduled scans, stores historical data, and provides a tabbed interface for managing multiple search queries.

**Tech Stack:**
- Backend: Python 3.11 + FastAPI
- Frontend: React 18 + Vite + TanStack Table
- Database: SQLite (local file)
- Scheduler: APScheduler
- Marketplace APIs: eBay Finding API (with more to be added)
- Deployment: Docker + Docker Compose

## Development Commands

### Backend (FastAPI)

```bash
cd backend

# Setup virtual environment
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Run development server (with auto-reload)
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

# Run without reload
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Backend API will be available at `http://localhost:8000`
API docs available at `http://localhost:8000/docs` (FastAPI auto-generated Swagger UI)

### Frontend (React + Vite)

```bash
cd frontend

# Install dependencies
npm install

# Run development server
npm run dev

# Build for production
npm run build

# Preview production build
npm run preview
```

Frontend will be available at `http://localhost:3000`

### Docker (Production/Container Mode)

```bash
# Build and start all services
docker-compose up -d

# View logs
docker-compose logs -f

# Stop services
docker-compose down

# Rebuild after code changes
docker-compose up -d --build

# Stop and remove volumes (deletes database)
docker-compose down -v
```

### Environment Configuration

Before running, copy and configure environment variables:
```bash
cp backend/.env.example backend/.env
# Edit backend/.env with your eBay API credentials
```

## Architecture

### Backend Structure

**`backend/app/main.py`**: FastAPI application with API endpoints. Handles:
- Search query CRUD operations
- Item listing retrieval
- Manual scan triggering
- Lifespan events (startup/shutdown for scheduler)

**`backend/app/models.py`**: SQLAlchemy ORM models defining three main entities:
- `SearchQuery`: User-defined searches (name, keywords, active status)
- `Item`: eBay listings with all tracked attributes (price, seller, location, etc.)
- `PriceHistory`: Historical record of price changes for items

**`backend/app/ebay_api.py`**: eBay Finding API client (`EbayAPIClient`).
- Uses eBay Finding API v1 (REST)
- Normalizes eBay's verbose JSON responses into clean dictionaries
- Respects rate limits (5000 calls/day by default)

**`backend/app/scheduler.py`**: APScheduler-based task runner.
- `scan_all_queries()`: Main scheduled job that scans all active queries
- `scan_query()`: Scans a single query, updates existing items, adds new ones
- Records price changes in `PriceHistory` table when detected
- Uses CronTrigger for daily execution

**`backend/app/database.py`**: SQLAlchemy database setup.
- Connection pooling configuration
- Session management via `get_db()` dependency
- `init_db()` creates tables on startup

**`backend/app/config.py`**: Pydantic Settings for configuration.
- Loads from environment variables
- Provides defaults for all settings
- Used throughout the application via `settings` singleton

### Frontend Structure

**`frontend/src/App.jsx`**: Main application component.
- Manages application state (queries, items, active tab)
- Handles API calls via axios
- Coordinates between QueryManager and ItemsTable

**`frontend/src/components/ItemsTable.jsx`**: TanStack Table component.
- Sortable columns (click headers to sort)
- Clickable item titles that open eBay listings
- Formats prices, dates, and ratings

**`frontend/src/components/QueryManager.jsx`**: Search query creation form.
- Appears in sidebar
- Inline add/cancel interface

### Data Flow

1. **User creates search query** → POST `/queries` → Stored in `SearchQuery` table
2. **Manual or scheduled scan** → `scan_query()` → eBay API request → Parse results
3. **For each eBay item**:
   - Check if `ebay_item_id` exists in database
   - If new: Create `Item` record
   - If existing and price changed: Create `PriceHistory` record and update `Item`
4. **Frontend loads items** → GET `/queries/{id}/items` → Display in sortable table
5. **Daily scheduler** → Runs at configured time → Scans all active queries

### Database Schema

**search_queries**
- `id`, `name`, `keywords`, `active`, `created_at`, `last_scanned_at`

**items**
- `id`, `ebay_item_id`, `search_query_id`, `title`, `condition`, `price`, `shipping_cost`, `total_cost`
- `seller_name`, `seller_rating`, `seller_feedback_count`, `item_location`
- `url`, `image_url`, `first_seen`, `last_updated`, `is_active`

**price_history**
- `id`, `item_id`, `price`, `shipping_cost`, `total_cost`, `recorded_at`

## Important Patterns

### eBay API Integration

- **Rate Limiting**: eBay Finding API has daily rate limits (5000 calls/day for sandbox, 5000/day for production)
- **Response Parsing**: eBay API returns arrays for single values (e.g., `"title": [{"__value__": "..."}]`)
- **Finding API Endpoint**: `https://svcs.ebay.com/services/search/FindingService/v1`
- **Authentication**: Uses App ID in query params (not OAuth for Finding API)
- **Pagination**: Max 100 items per request via `paginationInput.entriesPerPage`

### Scheduler Behavior

- Scheduler starts on FastAPI application startup (lifespan event)
- Uses `AsyncIOScheduler` (async-compatible)
- Daily scans run at time specified in `SCAN_SCHEDULE_HOUR` and `SCAN_SCHEDULE_MINUTE`
- Manual scans via API do not affect scheduled scan timing
- Database sessions are created/closed per scan operation

### Database Sessions

- Uses dependency injection pattern: `db: Session = Depends(get_db)`
- Sessions auto-close after request via try/finally in `get_db()`
- Scheduler creates its own sessions via `SessionLocal()`
- Always commit after modifications, rollback on exceptions

### Frontend API Calls

- All API calls proxied through Vite dev server: `/api/*` → `http://localhost:8000/*`
- In production, configure reverse proxy or update `API_BASE_URL`
- Uses axios for HTTP requests
- Error handling displays messages in UI

## eBay API Setup

To use this application, you need eBay API credentials:

1. Register at [eBay Developers Program](https://developer.ebay.com/)
2. Create an application in the [Developer Portal](https://developer.ebay.com/my/keys)
3. Get your credentials: App ID (Client ID), Cert ID (Client Secret), Dev ID
4. Add to `backend/.env`:
   ```
   EBAY_APP_ID=your_app_id
   EBAY_CERT_ID=your_cert_id
   EBAY_DEV_ID=your_dev_id
   ```
5. Start with Sandbox environment, then request production access

**Note**: The Finding API uses simple App ID authentication. The Browse API (v1) would require OAuth tokens.

## Docker Deployment

The application is designed for container deployment:

- `docker-compose.yml` orchestrates frontend and backend services
- Database persists in named volume `tracker-data`
- Backend exposes port 8000, frontend exposes port 3000
- Environment variables loaded from `backend/.env`
- Both services restart automatically unless stopped

For Linux server deployment:
```bash
# On server
git clone <repo>
cd tracker
cp backend/.env.example backend/.env
# Edit .env with credentials
docker-compose up -d
```

Access via server's local IP address on your network.

## Local Network Access

The application is configured for local network access only:

- Frontend Vite server binds to `0.0.0.0` (all interfaces)
- Backend FastAPI binds to `0.0.0.0`
- CORS allows all origins (restrict in production if needed)
- No authentication/authorization implemented (assumes trusted network)

Access from other devices: `http://<server-ip>:3000`

## Common Development Scenarios

### Adding a new field to track

1. Update `Item` model in `backend/app/models.py`
2. Update `_normalize_item()` in `backend/app/ebay_api.py` to extract field
3. Update `ItemResponse` Pydantic model in `backend/app/main.py`
4. Add column to `ItemsTable.jsx` in frontend
5. Delete `tracker.db` or run Alembic migration to update schema

### Changing scan frequency

Edit `backend/.env`:
```
SCAN_SCHEDULE_HOUR=14  # 2 PM
SCAN_SCHEDULE_MINUTE=30  # 30 minutes past
```

### Switching to PostgreSQL

1. Update `DATABASE_URL` in `backend/.env`:
   ```
   DATABASE_URL=postgresql://user:password@localhost/tracker
   ```
2. Remove SQLite-specific `connect_args` from `backend/app/database.py`
3. Add `psycopg2-binary` to `requirements.txt`

### Adding a new search

Use the "+ Add Search" button in the UI sidebar, or via API:
```bash
curl -X POST http://localhost:8000/queries \
  -H "Content-Type: application/json" \
  -d '{"name": "Nikon 85mm LTM", "keywords": "Nikon 85mm f2 LTM Leica"}'
```

## Testing Considerations

Currently no automated tests. When adding tests:

- Backend: Use `pytest` with `pytest-asyncio` for async tests
- Test database: Use separate SQLite file or in-memory (`:memory:`)
- Mock eBay API responses in tests (use `httpx_mock` or `responses`)
- Frontend: Use Vitest (built into Vite) + React Testing Library

## Future Enhancements

Planned features:
- **KEH.com integration**: Add support for KEH Camera marketplace
- **MPB.com integration**: Add support for MPB photo/video marketplace
- **Additional marketplaces**: Support for other camera equipment sites
- **Email/push notifications**: Alerts for price drops
- **Price history charts**: Visual representation of price trends over time
- **Advanced filtering**: Filter by price range, condition, location, seller rating
- **Export functionality**: Export data to CSV, JSON
- **User authentication**: Multi-user support for shared deployments

### Adding New Marketplaces

When adding a new marketplace (e.g., KEH, MPB):
1. Create a new API client (e.g., `keh_api.py`, `mpb_api.py`) following the pattern in `ebay_api.py`
2. Add marketplace-specific configuration to `config.py`
3. Update `Item` model to handle marketplace-specific fields (consider adding a `source` field)
4. Update scheduler to scan all configured marketplaces
5. Update frontend to display marketplace source for each item
