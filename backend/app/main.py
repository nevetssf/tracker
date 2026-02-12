from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from typing import List, Optional
from contextlib import asynccontextmanager
from collections import deque
from datetime import datetime
import logging

from .database import get_db, init_db
from .models import SearchQuery, Item, User, PriceHistory
from .scheduler import start_scheduler, stop_scheduler, scan_query, scheduler
from .marketplace_registry import MarketplaceRegistry
from .config import settings
from .auth import (
    get_password_hash,
    authenticate_user,
    create_access_token,
    get_current_user,
    get_current_user_optional
)
from pydantic import BaseModel

# Configure logging with custom handler to capture logs
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# In-memory log storage (stores last 500 log entries)
log_buffer = deque(maxlen=500)

class LogBufferHandler(logging.Handler):
    """Custom handler that stores logs in memory."""
    def emit(self, record):
        log_entry = self.format(record)
        timestamp = datetime.fromtimestamp(record.created).strftime('%H:%M:%S')
        log_buffer.append(f"[{timestamp}] {log_entry}")

# Add buffer handler to root logger
buffer_handler = LogBufferHandler()
buffer_handler.setLevel(logging.INFO)
buffer_handler.setFormatter(logging.Formatter('%(levelname)s:%(name)s: %(message)s'))
logging.getLogger().addHandler(buffer_handler)


# Pydantic models for API
class UserCreate(BaseModel):
    username: str
    password: str


class UserLogin(BaseModel):
    username: str
    password: str


class Token(BaseModel):
    access_token: str
    token_type: str


class UserResponse(BaseModel):
    id: int
    username: str
    created_at: datetime

    class Config:
        from_attributes = True


class PasswordChange(BaseModel):
    current_password: str
    new_password: str


class SettingsUpdate(BaseModel):
    scan_schedule_hour: Optional[int] = None
    scan_schedule_minute: Optional[int] = None
    auto_scan_enabled: Optional[bool] = None
    ebay_app_id: Optional[str] = None
    ebay_cert_id: Optional[str] = None
    ebay_dev_id: Optional[str] = None
    mpb_rate_limit_seconds: Optional[int] = None
    fm_username: Optional[str] = None
    fm_password: Optional[str] = None


class SettingsResponse(BaseModel):
    scan_schedule_hour: int
    scan_schedule_minute: int
    auto_scan_enabled: bool
    ebay_app_id: Optional[str]
    ebay_cert_id: Optional[str]
    ebay_dev_id: Optional[str]
    mpb_enabled: bool
    mpb_rate_limit_seconds: int
    fm_enabled: bool
    fm_username: Optional[str]


class SearchQueryCreate(BaseModel):
    name: str
    keywords: str
    marketplace: str = "ebay,mpb"  # Default to both marketplaces


class SearchQueryResponse(BaseModel):
    id: int
    name: str
    keywords: str
    marketplace: str | None
    active: bool
    last_scanned_at: datetime | None

    class Config:
        from_attributes = True
        json_encoders = {
            datetime: lambda v: v.isoformat() if v else None
        }


class ItemResponse(BaseModel):
    id: int
    marketplace: str  # "ebay", "mpb", "keh", etc.
    marketplace_item_id: str  # Unique ID within marketplace
    title: str
    condition: str
    price: float
    shipping_cost: float
    total_cost: float
    seller_name: str
    seller_rating: float | None
    seller_feedback_count: int | None
    item_location: str
    url: str
    image_url: str | None
    first_seen: datetime
    last_updated: datetime
    is_active: bool

    class Config:
        from_attributes = True
        json_encoders = {
            datetime: lambda v: v.isoformat() if v else None
        }


class MarketplaceInfo(BaseModel):
    name: str
    display_name: str
    available: bool


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup and shutdown events."""
    # Startup
    logger.info("Starting Price Tracker API")
    init_db()
    start_scheduler(settings.scan_schedule_hour, settings.scan_schedule_minute)
    yield
    # Shutdown
    stop_scheduler()
    logger.info("Shutting down Price Tracker API")


app = FastAPI(
    title="Price Tracker",
    description="Track prices from multiple marketplaces (eBay, KEH, MPB, etc.)",
    version="0.1.0",
    lifespan=lifespan
)

# CORS middleware for local network access
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Restrict this in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
async def root():
    """Health check endpoint."""
    return {"status": "ok", "message": "Price Tracker API"}


# Authentication endpoints
@app.post("/auth/register", response_model=UserResponse)
async def register(user: UserCreate, db: Session = Depends(get_db)):
    """Register a new user (only allowed if no users exist)."""
    # Check if any users exist
    existing_users = db.query(User).count()
    if existing_users > 0:
        raise HTTPException(status_code=400, detail="Registration is disabled. User already exists.")

    # Check if username is taken
    existing_user = db.query(User).filter(User.username == user.username).first()
    if existing_user:
        raise HTTPException(status_code=400, detail="Username already registered")

    # Create new user
    hashed_password = get_password_hash(user.password)
    new_user = User(username=user.username, hashed_password=hashed_password)
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    logger.info(f"New user registered: {user.username}")
    return new_user


@app.post("/auth/login", response_model=Token)
async def login(user_login: UserLogin, db: Session = Depends(get_db)):
    """Login and receive JWT token."""
    user = authenticate_user(db, user_login.username, user_login.password)
    if not user:
        raise HTTPException(
            status_code=401,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    access_token = create_access_token(data={"sub": user.username})
    logger.info(f"User logged in: {user.username}")
    return {"access_token": access_token, "token_type": "bearer"}


@app.get("/auth/me", response_model=UserResponse)
async def get_me(current_user: User = Depends(get_current_user)):
    """Get current user info."""
    return current_user


@app.get("/auth/check")
async def check_auth_required(db: Session = Depends(get_db)):
    """Check if authentication is required (i.e., if any users exist)."""
    user_count = db.query(User).count()
    return {"auth_required": user_count > 0}


# Settings endpoints
@app.get("/settings", response_model=SettingsResponse)
async def get_settings(current_user: User = Depends(get_current_user)):
    """Get current application settings."""
    return {
        "scan_schedule_hour": settings.scan_schedule_hour,
        "scan_schedule_minute": settings.scan_schedule_minute,
        "auto_scan_enabled": settings.auto_scan_enabled,
        "ebay_app_id": settings.ebay_app_id,
        "ebay_cert_id": settings.ebay_cert_id,
        "ebay_dev_id": settings.ebay_dev_id,
        "mpb_enabled": settings.mpb_enabled,
        "mpb_rate_limit_seconds": settings.mpb_rate_limit_seconds,
        "fm_enabled": settings.fm_enabled,
        "fm_username": settings.fm_username,
    }


@app.put("/settings")
async def update_settings(
    settings_update: SettingsUpdate,
    current_user: User = Depends(get_current_user)
):
    """Update application settings and restart scheduler if needed."""
    restart_scheduler = False
    control_scheduler = False

    # Update settings
    if settings_update.scan_schedule_hour is not None:
        settings.scan_schedule_hour = settings_update.scan_schedule_hour
        restart_scheduler = True

    if settings_update.scan_schedule_minute is not None:
        settings.scan_schedule_minute = settings_update.scan_schedule_minute
        restart_scheduler = True

    if settings_update.auto_scan_enabled is not None:
        settings.auto_scan_enabled = settings_update.auto_scan_enabled
        control_scheduler = True

    if settings_update.ebay_app_id is not None:
        settings.ebay_app_id = settings_update.ebay_app_id

    if settings_update.ebay_cert_id is not None:
        settings.ebay_cert_id = settings_update.ebay_cert_id

    if settings_update.ebay_dev_id is not None:
        settings.ebay_dev_id = settings_update.ebay_dev_id

    if settings_update.mpb_rate_limit_seconds is not None:
        settings.mpb_rate_limit_seconds = settings_update.mpb_rate_limit_seconds

    if settings_update.fm_username is not None:
        settings.fm_username = settings_update.fm_username

    if settings_update.fm_password is not None:
        settings.fm_password = settings_update.fm_password

    # Save settings to disk so they persist across restarts
    settings.save_to_file()
    logger.info("Settings saved to disk")

    # Control scheduler based on auto_scan_enabled
    if control_scheduler or restart_scheduler:
        if settings.auto_scan_enabled:
            stop_scheduler()
            start_scheduler(settings.scan_schedule_hour, settings.scan_schedule_minute)
            logger.info(f"Scheduler started with schedule: {settings.scan_schedule_hour:02d}:{settings.scan_schedule_minute:02d}")
        else:
            stop_scheduler()
            logger.info("Automatic scanning disabled")

    return {"status": "success", "message": "Settings updated"}


@app.put("/auth/password")
async def change_password(
    password_change: PasswordChange,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Change the current user's password."""
    from .auth import verify_password, get_password_hash

    # Verify current password
    if not verify_password(password_change.current_password, current_user.hashed_password):
        raise HTTPException(status_code=400, detail="Current password is incorrect")

    # Update to new password
    current_user.hashed_password = get_password_hash(password_change.new_password)
    db.commit()

    logger.info(f"Password changed for user: {current_user.username}")
    return {"status": "success", "message": "Password updated successfully"}


@app.get("/queries", response_model=List[SearchQueryResponse])
async def list_queries(
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional)
):
    """List all search queries, sorted by display order."""
    queries = db.query(SearchQuery).order_by(SearchQuery.display_order, SearchQuery.id).all()
    return queries


@app.post("/queries", response_model=SearchQueryResponse)
async def create_query(
    query: SearchQueryCreate,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional)
):
    """Create a new search query."""
    # Check if query already exists
    existing = db.query(SearchQuery).filter(SearchQuery.name == query.name).first()
    if existing:
        raise HTTPException(status_code=400, detail="Query with this name already exists")

    new_query = SearchQuery(
        name=query.name,
        keywords=query.keywords,
        marketplace=query.marketplace
    )
    db.add(new_query)
    db.commit()
    db.refresh(new_query)
    return new_query


@app.put("/queries/reorder")
async def reorder_queries(
    order: List[int],
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional)
):
    """Update the display order of queries based on the provided list of IDs."""
    for index, query_id in enumerate(order):
        query = db.query(SearchQuery).filter(SearchQuery.id == query_id).first()
        if query:
            query.display_order = index

    db.commit()
    return {"status": "success", "message": "Query order updated"}


@app.post("/queries/{query_id}/scan")
async def trigger_scan(
    query_id: int,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional)
):
    """Manually trigger a scan for a specific query."""
    query = db.query(SearchQuery).filter(SearchQuery.id == query_id).first()
    if not query:
        raise HTTPException(status_code=404, detail="Query not found")

    await scan_query(db, query)

    # Update last_scanned_at timestamp
    query.last_scanned_at = datetime.utcnow()
    db.commit()

    return {"status": "success", "message": f"Scan completed for query: {query.name}"}


@app.get("/queries/{query_id}/items", response_model=List[ItemResponse])
async def list_items(
    query_id: int,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional)
):
    """List all items for a specific query (excluding user-deleted items)."""
    query = db.query(SearchQuery).filter(SearchQuery.id == query_id).first()
    if not query:
        raise HTTPException(status_code=404, detail="Query not found")

    items = db.query(Item).filter(
        Item.search_query_id == query_id,
        Item.is_active == True,
        Item.user_deleted == False
    ).all()
    return items


@app.put("/queries/{query_id}", response_model=SearchQueryResponse)
async def update_query(
    query_id: int,
    query_update: SearchQueryCreate,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional)
):
    """Update an existing search query."""
    query = db.query(SearchQuery).filter(SearchQuery.id == query_id).first()
    if not query:
        raise HTTPException(status_code=404, detail="Query not found")

    # Check if new name conflicts with another query
    if query_update.name != query.name:
        existing = db.query(SearchQuery).filter(
            SearchQuery.name == query_update.name,
            SearchQuery.id != query_id
        ).first()
        if existing:
            raise HTTPException(status_code=400, detail="Query with this name already exists")

    # Check if search criteria changed (keywords or marketplace)
    criteria_changed = (
        query_update.keywords != query.keywords or
        query_update.marketplace != query.marketplace
    )

    if criteria_changed:
        # Delete all items for this query since search criteria changed
        # Items will be rebuilt fresh on next scan
        items_to_delete = db.query(Item).filter(Item.search_query_id == query_id).all()
        for item in items_to_delete:
            # Delete price history first
            db.query(PriceHistory).filter(PriceHistory.item_id == item.id).delete()
            db.delete(item)
        logger.info(f"Deleted {len(items_to_delete)} items due to search criteria change")

    # Update fields
    query.name = query_update.name
    query.keywords = query_update.keywords
    query.marketplace = query_update.marketplace

    db.commit()
    db.refresh(query)
    logger.info(f"Updated query: {query.name}")
    return query


@app.delete("/queries/{query_id}")
async def delete_query(
    query_id: int,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional)
):
    """Delete a search query and only delete items if they're not in other queries."""
    query = db.query(SearchQuery).filter(SearchQuery.id == query_id).first()
    if not query:
        raise HTTPException(status_code=404, detail="Query not found")

    query_name = query.name

    # Get items associated with this query
    items = db.query(Item).filter(Item.search_query_id == query_id).all()

    deleted_items = 0
    kept_items = 0

    for item in items:
        # Check if this item (by marketplace + marketplace_item_id) exists in any other query
        other_query_item = db.query(Item).filter(
            Item.marketplace == item.marketplace,
            Item.marketplace_item_id == item.marketplace_item_id,
            Item.search_query_id != query_id
        ).first()

        if other_query_item:
            # Item exists in another query, just mark this one as deleted but keep the data
            logger.info(f"Keeping item '{item.title}' - found in another search")
            db.delete(item)  # Delete this association
            kept_items += 1
        else:
            # Item only exists in this query, safe to fully delete
            logger.info(f"Deleting item '{item.title}' - not found in other searches")
            # Delete price history for this item
            db.query(PriceHistory).filter(PriceHistory.item_id == item.id).delete()
            # Delete the item
            db.delete(item)
            deleted_items += 1

    # Delete the query itself
    db.delete(query)
    db.commit()

    logger.info(f"Deleted query '{query_name}': {deleted_items} items deleted, {kept_items} items kept (in other searches)")
    return {
        "status": "success",
        "message": f"Query deleted: {query_name}",
        "items_deleted": deleted_items,
        "items_kept": kept_items
    }


@app.get("/marketplaces", response_model=List[MarketplaceInfo])
async def list_marketplaces():
    """List all available marketplace integrations."""
    available_clients = await MarketplaceRegistry.get_available_clients()
    all_marketplaces = MarketplaceRegistry.get_all_marketplace_names()

    result = []
    for name in all_marketplaces:
        result.append(MarketplaceInfo(
            name=name,
            display_name=name.upper(),
            available=(name in available_clients)
        ))

    return result


@app.get("/logs")
async def get_logs():
    """Get recent log entries."""
    return {"logs": list(log_buffer)}


@app.delete("/logs")
async def clear_logs():
    """Clear all log entries."""
    log_buffer.clear()
    return {"status": "success", "message": "Logs cleared"}


@app.delete("/items/{item_id}")
async def delete_item(
    item_id: int,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional)
):
    """Soft delete an item (mark as user_deleted so it won't be re-added in scans)."""
    item = db.query(Item).filter(Item.id == item_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Item not found")

    item_title = item.title

    # Mark as user-deleted instead of actually deleting
    item.user_deleted = True
    db.commit()

    logger.info(f"User deleted item: {item_title}")
    return {"status": "success", "message": f"Item deleted: {item_title}"}
