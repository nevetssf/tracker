"""
Base class for marketplace integrations.

All marketplace clients (eBay, MPB, KEH, etc.) must inherit from this
abstract base class and implement the required methods.
"""

from abc import ABC, abstractmethod
from typing import List, Dict, Optional
import re
import logging

logger = logging.getLogger(__name__)


class MarketplaceClient(ABC):
    """Abstract base class for marketplace API clients and scrapers."""

    @property
    @abstractmethod
    def marketplace_name(self) -> str:
        """
        Return the marketplace identifier (lowercase).

        Examples: 'ebay', 'mpb', 'keh'

        Returns:
            str: Marketplace name identifier
        """
        pass

    @abstractmethod
    async def search_items(self, keywords: str, limit: int = 100) -> List[Dict]:
        """
        Search for items matching the given keywords.

        All implementations must return normalized dictionaries with these fields:
        - marketplace_item_id (str): Unique ID within this marketplace
        - title (str): Item title/name
        - condition (str): Item condition
        - price (float): Item price
        - shipping_cost (float): Shipping cost (0.0 if unknown/included)
        - total_cost (float): price + shipping_cost
        - seller_name (str): Seller name
        - seller_rating (Optional[float]): Seller rating/score
        - seller_feedback_count (Optional[int]): Number of reviews/feedback
        - item_location (str): Item location
        - url (str): Full URL to item listing
        - image_url (Optional[str]): URL to item image

        Args:
            keywords: Search keywords/query string
            limit: Maximum number of items to return (default 100)

        Returns:
            List of normalized item dictionaries

        Raises:
            Exception: On API/scraping errors (log and return empty list if recoverable)
        """
        pass

    @abstractmethod
    async def is_available(self) -> bool:
        """
        Check if this marketplace client is configured and working.

        Used to determine which marketplaces are active. Should check:
        - Required credentials/config are present
        - API/site is reachable (optional lightweight check)

        Returns:
            bool: True if marketplace is available, False otherwise
        """
        pass

    def _filter_by_keywords(self, items: List[Dict], keywords: str, threshold: float = 0.5) -> List[Dict]:
        """
        Filter items to only keep those that match most of the search keywords.

        Args:
            items: List of item dictionaries with 'title' field
            keywords: Original search keywords
            threshold: Minimum proportion of keywords that must match (default 0.5 = 50%)

        Returns:
            Filtered list of items that match the keyword threshold
        """
        # Common stopwords to ignore
        stopwords = {
            'the', 'a', 'an', 'and', 'or', 'but', 'in', 'on', 'at', 'to', 'for',
            'of', 'with', 'by', 'from', 'as', 'is', 'was', 'are', 'been', 'be',
            'have', 'has', 'had', 'do', 'does', 'did', 'will', 'would', 'should',
            'could', 'may', 'might', 'must', 'can', 'this', 'that', 'these', 'those'
        }

        # Extract meaningful keywords (remove stopwords, split on whitespace/punctuation)
        keyword_words = [
            word.lower().strip()
            for word in re.split(r'[\s\-_,\.]+', keywords)
            if word.lower().strip() and word.lower().strip() not in stopwords and len(word.strip()) > 2
        ]

        if not keyword_words:
            # If no meaningful keywords, return all items
            logger.warning(f"No meaningful keywords extracted from: {keywords}")
            return items

        logger.info(f"Filtering results by keywords: {keyword_words} (threshold: {threshold * 100}%)")

        filtered_items = []
        for item in items:
            title = item.get('title', '').lower()

            # Count how many keywords appear in the title
            matches = sum(1 for kw in keyword_words if kw in title)
            match_ratio = matches / len(keyword_words)

            if match_ratio >= threshold:
                filtered_items.append(item)
                logger.debug(f"✓ Kept: {item.get('title')} (matched {matches}/{len(keyword_words)} keywords)")
            else:
                logger.debug(f"✗ Filtered out: {item.get('title')} (matched {matches}/{len(keyword_words)} keywords)")

        logger.info(f"Keyword filtering: kept {len(filtered_items)}/{len(items)} items")
        return filtered_items
