import asyncio
import logging
import re
from typing import List, Dict
from urllib.parse import quote_plus, urljoin
from playwright.async_api import async_playwright, Page
from bs4 import BeautifulSoup
from .marketplace_base import MarketplaceClient
from .config import settings

logger = logging.getLogger(__name__)


class LeicaStoreBostonClient(MarketplaceClient):
    """Leica Store Boston marketplace client using Playwright."""

    def __init__(self):
        self.base_url = "https://www.leicastoreboston.com"
        self.rate_limit_seconds = settings.mpb_rate_limit_seconds
        self.timeout_seconds = settings.mpb_timeout_seconds
        self.last_request_time = 0

    @property
    def marketplace_name(self) -> str:
        return "leicaboston"

    async def is_available(self) -> bool:
        """Check if Leica Store Boston scraping is enabled."""
        return settings.mpb_enabled  # Reuse MPB enabled setting

    async def search_items(self, keywords: str, limit: int = 100) -> List[Dict]:
        """Search for items on Leica Store Boston."""
        logger.info(f"Searching Leica Store Boston for: {keywords}")

        # Rate limiting
        current_time = asyncio.get_event_loop().time()
        time_since_last = current_time - self.last_request_time
        if time_since_last < self.rate_limit_seconds:
            wait_time = self.rate_limit_seconds - time_since_last
            logger.info(f"Rate limiting: waiting {wait_time:.1f} seconds before Leica Store Boston request")
            await asyncio.sleep(wait_time)

        self.last_request_time = asyncio.get_event_loop().time()

        try:
            async with async_playwright() as p:
                browser = await p.firefox.launch(headless=True)
                context = await browser.new_context(
                    viewport={'width': 1920, 'height': 1080},
                    user_agent=settings.user_agent
                )
                page = await context.new_page()

                # Search URL - adjust based on actual site structure
                search_url = f"{self.base_url}/search?q={quote_plus(keywords)}"
                logger.info(f"Leica Store Boston search URL: {search_url}")

                await page.goto(search_url, wait_until='domcontentloaded', timeout=self.timeout_seconds * 1000)
                await asyncio.sleep(2)

                html = await page.content()
                items = self._parse_search_results(html)

                await browser.close()
                logger.info(f"Leica Store Boston search completed. Found {len(items)} items")

                # Filter results to only keep items that match the keywords
                filtered_items = self._filter_by_keywords(items, keywords)
                return filtered_items[:limit]

        except Exception as e:
            logger.error(f"Error searching Leica Store Boston: {e}")
            return []

    def _parse_search_results(self, html: str) -> List[Dict]:
        """Parse Leica Store Boston search results."""
        soup = BeautifulSoup(html, 'lxml')
        items = []

        # Look for common product listing patterns
        # Adjust selectors based on actual site structure
        product_divs = soup.find_all(['div', 'article', 'li'], class_=re.compile(r'product|item', re.I))
        logger.info(f"Found {len(product_divs)} potential product elements")

        for idx, product in enumerate(product_divs[:50], 1):
            try:
                # Extract title
                title_elem = product.find(['h2', 'h3', 'h4', 'a'], class_=re.compile(r'title|name|product', re.I))
                if not title_elem:
                    title_elem = product.find('a')
                if not title_elem:
                    continue

                title = title_elem.get_text(strip=True)
                if len(title) < 5:
                    continue

                # Extract URL
                url = title_elem.get('href', '')
                if url and not url.startswith('http'):
                    url = urljoin(self.base_url, url)

                # Extract price
                price_elem = product.find(['span', 'div', 'p'], class_=re.compile(r'price', re.I))
                if not price_elem:
                    price_elem = product.find(string=re.compile(r'\$[\d,]+'))

                if not price_elem:
                    continue

                price_text = price_elem if isinstance(price_elem, str) else price_elem.get_text(strip=True)
                price_match = re.search(r'\$\s*(\d{1,3}(?:,?\d{3})*(?:\.\d{2})?)', price_text)
                if not price_match:
                    continue

                price = float(price_match.group(1).replace(',', ''))

                # Validate price
                if price < 10.0 or price > 50000.0:
                    continue

                # Extract condition
                condition = self._extract_condition(product.get_text())

                # Generate item ID - use URL number if available, otherwise hash title + price
                item_id_match = re.search(r'/(\d+)', url) if url else None
                if item_id_match:
                    item_id = item_id_match.group(1)
                else:
                    # Hash title + price to ensure uniqueness
                    unique_string = f"{title}_{price}"
                    item_id = str(abs(hash(unique_string)))

                item = {
                    "marketplace_item_id": f"lsb-{item_id}",
                    "title": title,
                    "condition": condition,
                    "price": price,
                    "shipping_cost": 0.0,
                    "total_cost": price,
                    "seller_name": "Leica Store Boston",
                    "seller_rating": None,
                    "seller_feedback_count": None,
                    "item_location": "Boston, MA",
                    "url": url,
                    "image_url": None
                }

                items.append(item)
                logger.info(f"  ✓ {title} - ${price}")

            except Exception as e:
                logger.debug(f"Error parsing Leica Store Boston product {idx}: {e}")
                continue

        return items

    def _extract_condition(self, text: str) -> str:
        """Extract condition from text."""
        text_upper = text.upper()
        conditions = [
            ('MINT', 'Mint'),
            ('EXCELLENT', 'Excellent'),
            ('VERY GOOD', 'Very Good'),
            ('GOOD', 'Good'),
            ('NEW', 'New'),
            ('LIKE NEW', 'Like New'),
            ('USED', 'Used'),
        ]

        for pattern, display in conditions:
            if pattern in text_upper:
                return display

        return "Used"
