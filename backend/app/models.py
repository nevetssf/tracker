from sqlalchemy import Column, Integer, String, Float, DateTime, ForeignKey, Boolean
from sqlalchemy.orm import relationship
from datetime import datetime
from .database import Base


class SearchQuery(Base):
    """Represents a saved search query for tracking items."""
    __tablename__ = "search_queries"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, unique=True, index=True)  # e.g., "Nikon 85mm LTM"
    keywords = Column(String)  # Search keywords
    active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    last_scanned_at = Column(DateTime, nullable=True)

    items = relationship("Item", back_populates="search_query")


class Item(Base):
    """Represents an eBay item being tracked."""
    __tablename__ = "items"

    id = Column(Integer, primary_key=True, index=True)
    ebay_item_id = Column(String, unique=True, index=True)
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
