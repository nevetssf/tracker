from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from typing import List
from contextlib import asynccontextmanager
import logging

from .database import get_db, init_db
from .models import SearchQuery, Item
from .scheduler import start_scheduler, stop_scheduler, scan_query
from .config import settings
from pydantic import BaseModel

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


# Pydantic models for API
class SearchQueryCreate(BaseModel):
    name: str
    keywords: str


class SearchQueryResponse(BaseModel):
    id: int
    name: str
    keywords: str
    active: bool
    last_scanned_at: str | None

    class Config:
        from_attributes = True


class ItemResponse(BaseModel):
    id: int
    ebay_item_id: str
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
    first_seen: str
    last_updated: str
    is_active: bool

    class Config:
        from_attributes = True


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


@app.get("/queries", response_model=List[SearchQueryResponse])
async def list_queries(db: Session = Depends(get_db)):
    """List all search queries."""
    queries = db.query(SearchQuery).all()
    return queries


@app.post("/queries", response_model=SearchQueryResponse)
async def create_query(query: SearchQueryCreate, db: Session = Depends(get_db)):
    """Create a new search query."""
    # Check if query already exists
    existing = db.query(SearchQuery).filter(SearchQuery.name == query.name).first()
    if existing:
        raise HTTPException(status_code=400, detail="Query with this name already exists")

    new_query = SearchQuery(name=query.name, keywords=query.keywords)
    db.add(new_query)
    db.commit()
    db.refresh(new_query)
    return new_query


@app.post("/queries/{query_id}/scan")
async def trigger_scan(query_id: int, db: Session = Depends(get_db)):
    """Manually trigger a scan for a specific query."""
    query = db.query(SearchQuery).filter(SearchQuery.id == query_id).first()
    if not query:
        raise HTTPException(status_code=404, detail="Query not found")

    await scan_query(db, query)
    return {"status": "success", "message": f"Scan completed for query: {query.name}"}


@app.get("/queries/{query_id}/items", response_model=List[ItemResponse])
async def list_items(query_id: int, db: Session = Depends(get_db)):
    """List all items for a specific query."""
    query = db.query(SearchQuery).filter(SearchQuery.id == query_id).first()
    if not query:
        raise HTTPException(status_code=404, detail="Query not found")

    items = db.query(Item).filter(
        Item.search_query_id == query_id,
        Item.is_active == True
    ).all()
    return items


@app.delete("/queries/{query_id}")
async def delete_query(query_id: int, db: Session = Depends(get_db)):
    """Delete a search query (soft delete by marking inactive)."""
    query = db.query(SearchQuery).filter(SearchQuery.id == query_id).first()
    if not query:
        raise HTTPException(status_code=404, detail="Query not found")

    query.active = False
    db.commit()
    return {"status": "success", "message": f"Query deactivated: {query.name}"}
