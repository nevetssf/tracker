from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from sqlalchemy.orm import Session
from datetime import datetime
import logging
from .database import SessionLocal
from .models import SearchQuery, Item, PriceHistory
from .ebay_api import EbayAPIClient

logger = logging.getLogger(__name__)

scheduler = AsyncIOScheduler()
ebay_client = EbayAPIClient()


async def scan_all_queries():
    """Scan all active search queries for new/updated items."""
    logger.info("Starting scheduled scan of all queries")
    db = SessionLocal()

    try:
        queries = db.query(SearchQuery).filter(SearchQuery.active == True).all()
        logger.info(f"Found {len(queries)} active queries to scan")

        for query in queries:
            await scan_query(db, query)
            query.last_scanned_at = datetime.utcnow()
            db.commit()

    except Exception as e:
        logger.error(f"Error during scheduled scan: {e}")
        db.rollback()

    finally:
        db.close()


async def scan_query(db: Session, query: SearchQuery):
    """Scan a single search query and update items."""
    logger.info(f"Scanning query: {query.name}")

    try:
        # Fetch items from eBay
        results = await ebay_client.search_items(query.keywords)
        logger.info(f"Found {len(results)} items for query: {query.name}")

        for item_data in results:
            ebay_item_id = item_data["ebay_item_id"]

            # Check if item already exists
            existing_item = db.query(Item).filter(
                Item.ebay_item_id == ebay_item_id
            ).first()

            if existing_item:
                # Update existing item and track price changes
                price_changed = (
                    existing_item.price != item_data["price"] or
                    existing_item.shipping_cost != item_data["shipping_cost"]
                )

                if price_changed:
                    # Record price history
                    price_history = PriceHistory(
                        item_id=existing_item.id,
                        price=item_data["price"],
                        shipping_cost=item_data["shipping_cost"],
                        total_cost=item_data["total_cost"]
                    )
                    db.add(price_history)

                    # Update item
                    existing_item.price = item_data["price"]
                    existing_item.shipping_cost = item_data["shipping_cost"]
                    existing_item.total_cost = item_data["total_cost"]
                    existing_item.last_updated = datetime.utcnow()

                    logger.info(f"Price updated for item: {existing_item.title}")

            else:
                # Create new item
                new_item = Item(
                    search_query_id=query.id,
                    **item_data
                )
                db.add(new_item)
                logger.info(f"New item added: {item_data['title']}")

        db.commit()

    except Exception as e:
        logger.error(f"Error scanning query {query.name}: {e}")
        db.rollback()


def start_scheduler(hour: int = 9, minute: int = 0):
    """Start the scheduler with the specified time."""
    trigger = CronTrigger(hour=hour, minute=minute)
    scheduler.add_job(scan_all_queries, trigger, id="scan_all_queries")
    scheduler.start()
    logger.info(f"Scheduler started. Daily scans at {hour:02d}:{minute:02d}")


def stop_scheduler():
    """Stop the scheduler."""
    scheduler.shutdown()
    logger.info("Scheduler stopped")
