"""
MPB.com marketplace client using web scraping.

Since MPB.com does not provide a public API, this client uses respectful
web scraping with aggressive rate limiting and proper error handling.
"""

import httpx
import asyncio
from typing import List, Dict, Optional
from bs4 import BeautifulSoup
from datetime import datetime
from .config import settings
from .marketplace_base import MarketplaceClient
import logging
import re

logger = logging.getLogger(__name__)


class MPBClient(MarketplaceClient):
    """Client for scraping MPB.com used camera equipment marketplace."""

    BASE_URL = "https://www.mpb.com"
    SEARCH_URL = f"{BASE_URL}/en-us/search"

    def __init__(self):
        self.rate_limit_seconds = settings.mpb_rate_limit_seconds
        self.timeout = settings.mpb_timeout_seconds
        self.max_retries = settings.mpb_max_retries
        self.last_request_time = 0.0
        self.enabled = settings.mpb_enabled
        self._consecutive_failures = 0
        self._circuit_breaker_until = 0.0

    @property
    def marketplace_name(self) -> str:
        """Return the marketplace identifier."""
        return "mpb"

    async def is_available(self) -> bool:
        """Check if MPB scraping is enabled and not in circuit breaker mode."""
        if not self.enabled:
            return False

        # Circuit breaker: disable temporarily after repeated failures
        if self._circuit_breaker_until > datetime.now().timestamp():
            logger.warning("MPB client in circuit breaker mode")
            return False

        return True

    async def search_items(self, keywords: str, limit: int = 100) -> List[Dict]:
        """
        Search for items on MPB.com via web scraping.

        Args:
            keywords: Search keywords
            limit: Maximum number of results (not strictly enforced due to pagination)

        Returns:
            List of normalized item dictionaries
        """
        if not await self.is_available():
            logger.info("MPB client not available, skipping")
            return []

        try:
            # Rate limiting
            await self._rate_limit()

            # Build search URL
            params = {
                "q": keywords,
                "sort": "relevance"
            }

            headers = {
                "User-Agent": settings.user_agent,
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                "Accept-Language": "en-US,en;q=0.9",
                "Accept-Encoding": "gzip, deflate, br",
                "DNT": "1",
                "Connection": "keep-alive",
                "Upgrade-Insecure-Requests": "1"
            }

            # Fetch search results with retries
            html = await self._fetch_with_retry(self.SEARCH_URL, params, headers)

            if not html:
                logger.warning(f"No HTML content received for keywords: {keywords}")
                return []

            # Parse HTML and extract items
            items = self._parse_search_results(html)
            logger.info(f"MPB scraper found {len(items)} items for '{keywords}'")

            # Reset failure counter on success
            self._consecutive_failures = 0

            return items[:limit] if limit else items

        except Exception as e:
            logger.error(f"MPB search failed for '{keywords}': {e}")
            self._handle_failure()
            return []

    async def _fetch_with_retry(
        self,
        url: str,
        params: Dict,
        headers: Dict,
    ) -> Optional[str]:
        """Fetch URL with exponential backoff retry logic."""
        for attempt in range(self.max_retries):
            try:
                async with httpx.AsyncClient(timeout=self.timeout) as client:
                    response = await client.get(url, params=params, headers=headers)

                    # Check for rate limiting or blocking
                    if response.status_code == 429:
                        wait_time = 60 * (attempt + 1)
                        logger.warning(f"MPB rate limited (429), waiting {wait_time}s")
                        await asyncio.sleep(wait_time)
                        continue

                    if response.status_code == 403:
                        logger.error("MPB returned 403 Forbidden - possible blocking")
                        return None

                    response.raise_for_status()
                    return response.text

            except httpx.TimeoutException:
                logger.warning(f"MPB request timeout (attempt {attempt + 1}/{self.max_retries})")
                if attempt < self.max_retries - 1:
                    await asyncio.sleep(2 ** attempt)  # Exponential backoff

            except httpx.HTTPError as e:
                logger.error(f"MPB HTTP error (attempt {attempt + 1}): {e}")
                if attempt < self.max_retries - 1:
                    await asyncio.sleep(2 ** attempt)

        return None

    def _parse_search_results(self, html: str) -> List[Dict]:
        """
        Parse MPB.com search results HTML.

        Note: This parser is based on MPB.com's structure as of 2024/2025.
        The site structure may change, requiring updates to selectors.
        """
        items = []

        try:
            soup = BeautifulSoup(html, 'lxml')

            # MPB.com uses a product grid with article elements
            # Selectors may need adjustment based on actual site structure
            product_cards = soup.find_all('article', class_=re.compile(r'product|item|card'))

            # Fallback: try data attributes or common patterns
            if not product_cards:
                product_cards = soup.find_all('div', attrs={'data-product-id': True})

            # Fallback: try list items in product lists
            if not product_cards:
                product_cards = soup.find_all('li', class_=re.compile(r'product|item'))

            logger.debug(f"Found {len(product_cards)} potential product cards in HTML")

            for card in product_cards:
                try:
                    item = self._extract_item_data(card)
                    if item:
                        items.append(item)
                except Exception as e:
                    logger.debug(f"Failed to parse product card: {e}")
                    continue

        except Exception as e:
            logger.error(f"Error parsing MPB search results: {e}")

        return items

    def _extract_item_data(self, card) -> Optional[Dict]:
        """Extract item data from a product card element."""
        try:
            # Extract product URL and ID
            link = card.find('a', href=True)
            if not link:
                return None

            url = link['href']
            if not url.startswith('http'):
                url = self.BASE_URL + url

            # Extract product ID from URL or data attribute
            product_id = card.get('data-product-id')
            if not product_id:
                # Try to extract from URL (e.g., /product/12345-name)
                id_match = re.search(r'/product[s]?/(\d+)', url)
                if id_match:
                    product_id = id_match.group(1)
                else:
                    # Use URL as unique ID if no numeric ID found
                    product_id = url.split('/')[-1]

            # Extract title
            title_elem = card.find(['h2', 'h3', 'h4'], class_=re.compile(r'title|name|product'))
            if not title_elem:
                title_elem = card.find('a', href=True)
            title = title_elem.get_text(strip=True) if title_elem else "Unknown"

            # Extract price
            price_elem = card.find(class_=re.compile(r'price'))
            if not price_elem:
                price_elem = card.find('span', attrs={'data-price': True})

            price = 0.0
            if price_elem:
                price_text = price_elem.get_text(strip=True)
                # Extract numeric value (e.g., "$1,234.56" -> 1234.56)
                price_match = re.search(r'[\d,]+\.?\d*', price_text.replace(',', ''))
                if price_match:
                    price = float(price_match.group())

            # Extract condition (MPB uses grades like "Excellent", "Like New", etc.)
            condition_elem = card.find(class_=re.compile(r'condition|grade'))
            condition = condition_elem.get_text(strip=True) if condition_elem else "Used"

            # Extract image
            img = card.find('img')
            image_url = None
            if img:
                # Try different image attributes
                image_url = img.get('src') or img.get('data-src') or img.get('data-lazy-src')
                if image_url and not image_url.startswith('http'):
                    image_url = self.BASE_URL + image_url

            # MPB is typically the seller
            seller_name = "MPB.com"

            # Extract location if available
            location_elem = card.find(class_=re.compile(r'location'))
            item_location = location_elem.get_text(strip=True) if location_elem else "Various"

            # MPB typically includes shipping in price or offers free shipping
            shipping_cost = 0.0

            return {
                "marketplace_item_id": str(product_id),
                "title": title,
                "condition": condition,
                "price": price,
                "shipping_cost": shipping_cost,
                "total_cost": price + shipping_cost,
                "seller_name": seller_name,
                "seller_rating": None,  # MPB doesn't show seller ratings
                "seller_feedback_count": None,
                "item_location": item_location,
                "url": url,
                "image_url": image_url,
            }

        except Exception as e:
            logger.debug(f"Error extracting item data: {e}")
            return None

    async def _rate_limit(self):
        """Enforce rate limiting between requests."""
        current_time = datetime.now().timestamp()
        time_since_last = current_time - self.last_request_time

        if time_since_last < self.rate_limit_seconds:
            wait_time = self.rate_limit_seconds - time_since_last
            logger.debug(f"Rate limiting: waiting {wait_time:.2f}s before MPB request")
            await asyncio.sleep(wait_time)

        self.last_request_time = datetime.now().timestamp()

    def _handle_failure(self):
        """Handle consecutive failures with circuit breaker pattern."""
        self._consecutive_failures += 1

        # After 3 consecutive failures, enable circuit breaker for 1 hour
        if self._consecutive_failures >= 3:
            cooldown = 3600  # 1 hour
            self._circuit_breaker_until = datetime.now().timestamp() + cooldown
            logger.error(
                f"MPB client entering circuit breaker mode for {cooldown}s "
                f"after {self._consecutive_failures} consecutive failures"
            )
