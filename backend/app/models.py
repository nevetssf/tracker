from sqlalchemy import Column, Integer, String, Float, DateTime, ForeignKey, Boolean, UniqueConstraint
from sqlalchemy.orm import relationship
from datetime import datetime
from .database import Base


class User(Base):
    """User account for authentication."""
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String, unique=True, index=True)
    hashed_password = Column(String)
    created_at = Column(DateTime, default=datetime.utcnow)


class SearchQuery(Base):
    """Represents a saved search query for tracking items."""
    __tablename__ = "search_queries"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, unique=True, index=True)  # e.g., "Nikon 85mm LTM"
    keywords = Column(String)  # Search keywords
    marketplace = Column(String, nullable=True)  # Comma-separated: "ebay", "mpb", "ebay,mpb", etc.
    active = Column(Boolean, default=True)
    display_order = Column(Integer, default=0, index=True)  # For drag-and-drop reordering
    created_at = Column(DateTime, default=datetime.utcnow)
    last_scanned_at = Column(DateTime, nullable=True)

    items = relationship("Item", back_populates="search_query")


class Item(Base):
    """Represents a marketplace item being tracked (eBay, MPB, KEH, etc.)."""
    __tablename__ = "items"
    __table_args__ = (
        UniqueConstraint('marketplace', 'marketplace_item_id', name='uix_marketplace_item'),
    )

    id = Column(Integer, primary_key=True, index=True)
    marketplace = Column(String, nullable=False, default="ebay", index=True)  # "ebay", "mpb", "keh", etc.
    marketplace_item_id = Column(String, index=True)  # Unique within marketplace
    search_query_id = Column(Integer, ForeignKey("search_queries.id"))

    # Item details
    title = Column(String)
    condition = Column(String)
    price = Column(Float)
    shipping_cost = Column(Float, default=0.0)
    total_cost = Column(Float)  # price + shipping

    # Seller info
    seller_name = Column(String)
    seller_rating = Column(Float, nullable=True)
    seller_feedback_count = Column(Integer, nullable=True)

    # Location
    item_location = Column(String)

    # Links
    url = Column(String)
    image_url = Column(String, nullable=True)

    # Tracking
    first_seen = Column(DateTime, default=datetime.utcnow)
    last_updated = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    is_active = Column(Boolean, default=True)  # False if listing ended
    user_deleted = Column(Boolean, default=False)  # True if user dismissed/deleted this item

    search_query = relationship("SearchQuery", back_populates="items")
    price_history = relationship("PriceHistory", back_populates="item")


class PriceHistory(Base):
    """Tracks price changes for items over time."""
    __tablename__ = "price_history"

    id = Column(Integer, primary_key=True, index=True)
    item_id = Column(Integer, ForeignKey("items.id"))
    price = Column(Float)
    shipping_cost = Column(Float)
    total_cost = Column(Float)
    recorded_at = Column(DateTime, default=datetime.utcnow)

    item = relationship("Item", back_populates="price_history")
