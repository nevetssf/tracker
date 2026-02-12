from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from sqlalchemy.orm import Session
from datetime import datetime
import logging
from .database import SessionLocal
from .models import SearchQuery, Item, PriceHistory
from .marketplace_registry import MarketplaceRegistry

logger = logging.getLogger(__name__)

scheduler = AsyncIOScheduler()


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
    """Scan a single search query across all configured marketplaces."""
    # Capture query details before any database operations to avoid session issues
    query_name = query.name
    query_id = query.id
    query_keywords = query.keywords
    query_marketplace = query.marketplace

    # Parse marketplace field (comma-separated: "ebay,mpb")
    # Default to "ebay" for backward compatibility with existing queries
    marketplaces = query_marketplace.split(",") if query_marketplace else ["ebay"]
    marketplaces = [m.strip() for m in marketplaces]  # Remove whitespace

    marketplace_list = ", ".join([m.upper() for m in marketplaces])
    logger.info(f"=== Scanning query: '{query_name}' on [{marketplace_list}] ===")

    # Track which items we've seen in this scan (per marketplace)
    seen_items = set()

    for marketplace_name in marketplaces:
        try:
            # Get marketplace client
            client = await MarketplaceRegistry.get_client(marketplace_name)

            # Check if marketplace is available
            if not await client.is_available():
                logger.warning(f"{marketplace_name.upper()} not available, skipping")
                continue

            # Log the start of scanning this marketplace
            logger.info(f"Scanning {marketplace_name.upper()} for: {query_name}")

            # Fetch items from marketplace
            results = await client.search_items(query_keywords)
            logger.info(f"✓ Found {len(results)} items from {marketplace_name.upper()}")

            for item_data in results:
                marketplace_item_id = item_data["marketplace_item_id"]

                # Track that we've seen this item
                seen_items.add((marketplace_name, marketplace_item_id))

                # Check if item already exists using composite key
                existing_item = db.query(Item).filter(
                    Item.marketplace == marketplace_name,
                    Item.marketplace_item_id == marketplace_item_id
                ).first()

                if existing_item:
                    # Skip items that user has deleted
                    if existing_item.user_deleted:
                        logger.info(f"Skipping user-deleted item: {existing_item.title} ({marketplace_name})")
                        continue

                    # Mark item as still active
                    existing_item.is_active = True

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

                        logger.info(f"Price updated for item: {existing_item.title} ({marketplace_name})")

                    # Always update last_updated to track when we last checked
                    existing_item.last_updated = datetime.utcnow()

                else:
                    # Create new item with marketplace field
                    new_item = Item(
                        marketplace=marketplace_name,
                        search_query_id=query_id,
                        **item_data
                    )
                    db.add(new_item)
                    logger.info(f"New item added: {item_data['title']} from {marketplace_name}")

            db.commit()

            # Mark items that weren't found in this scan as inactive
            all_items_for_marketplace = db.query(Item).filter(
                Item.search_query_id == query_id,
                Item.marketplace == marketplace_name
            ).all()

            for item in all_items_for_marketplace:
                # Skip user-deleted items when marking as inactive
                if item.user_deleted:
                    continue
                item_key = (marketplace_name, item.marketplace_item_id)
                if item_key not in seen_items and item.is_active:
                    item.is_active = False
                    logger.info(f"Item no longer available: {item.title} ({marketplace_name})")

            db.commit()

        except ValueError as e:
            logger.error(f"Unknown marketplace '{marketplace_name}': {e}")
            db.rollback()
            continue

        except Exception as e:
            logger.error(f"Error scanning {marketplace_name} for query {query_name}: {e}")
            db.rollback()
            continue


def start_scheduler(hour: int = 9, minute: int = 0):
    """Start the scheduler with the specified time."""
    trigger = CronTrigger(hour=hour, minute=minute)
    scheduler.add_job(scan_all_queries, trigger, id="scan_all_queries", replace_existing=True)
    if not scheduler.running:
        scheduler.start()
    logger.info(f"Scheduler started. Daily scans at {hour:02d}:{minute:02d}")


def stop_scheduler():
    """Stop the scheduler."""
    scheduler.shutdown()
    logger.info("Scheduler stopped")
