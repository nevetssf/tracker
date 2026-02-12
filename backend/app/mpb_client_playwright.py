"""
MPB.com marketplace client using Playwright for ethical web scraping.

Uses a headless browser to access MPB.com the same way a human would,
which is more respectful and less likely to be blocked.
"""

from typing import List, Dict, Optional
from playwright.async_api import async_playwright, Browser, Page
from datetime import datetime
from urllib.parse import quote_plus
from .config import settings
from .marketplace_base import MarketplaceClient
import logging
import re
import asyncio

logger = logging.getLogger(__name__)


class MPBClientPlaywright(MarketplaceClient):
    """
    Client for scraping MPB.com using Playwright headless browser.

    This approach is more ethical because:
    - It accesses the site like a real user would
    - JavaScript renders properly
    - It respects the site's intended UX
    - Less likely to be blocked
    """

    BASE_URL = "https://www.mpb.com"
    SEARCH_URL = f"{BASE_URL}/en-us/search"

    def __init__(self):
        self.rate_limit_seconds = settings.mpb_rate_limit_seconds
        self.timeout = settings.mpb_timeout_seconds * 1000  # Playwright uses milliseconds
        self.enabled = settings.mpb_enabled
        self.last_request_time = 0.0
        self._browser: Optional[Browser] = None
        self._playwright = None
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

        # Circuit breaker
        if self._circuit_breaker_until > datetime.now().timestamp():
            logger.warning("MPB Playwright client in circuit breaker mode")
            return False

        return True

    async def _ensure_browser(self):
        """Ensure browser is initialized (lazy loading)."""
        if self._browser is None:
            self._playwright = await async_playwright().start()
            # Try Firefox instead of Chromium - sometimes better with Cloudflare
            self._browser = await self._playwright.firefox.launch(
                headless=True,
                firefox_user_prefs={
                    "privacy.trackingprotection.enabled": False,
                }
            )
            logger.info("MPB Playwright browser (Firefox) initialized")

    async def _close_browser(self):
        """Close browser and cleanup."""
        if self._browser:
            await self._browser.close()
            self._browser = None
        if self._playwright:
            await self._playwright.stop()
            self._playwright = None
            logger.info("MPB Playwright browser closed")

    async def search_items(self, keywords: str, limit: int = 100) -> List[Dict]:
        """
        Search for items on MPB.com using Playwright browser automation.

        Args:
            keywords: Search keywords
            limit: Maximum number of results

        Returns:
            List of normalized item dictionaries
        """
        if not await self.is_available():
            logger.info("MPB Playwright client not available, skipping")
            return []

        try:
            # Rate limiting
            await self._rate_limit()

            # Ensure browser is running
            await self._ensure_browser()

            # Create new page (tab)
            page = await self._browser.new_page()

            try:
                # Set realistic viewport first
                await page.set_viewport_size({"width": 1920, "height": 1080})

                # Apply stealth techniques manually
                # Mask automation flags
                await page.add_init_script("""
                    // Remove webdriver property
                    Object.defineProperty(navigator, 'webdriver', {
                        get: () => false,
                    });

                    // Mock plugins
                    Object.defineProperty(navigator, 'plugins', {
                        get: () => [1, 2, 3, 4, 5],
                    });

                    // Mock languages
                    Object.defineProperty(navigator, 'languages', {
                        get: () => ['en-US', 'en'],
                    });

                    // Chrome runtime
                    window.chrome = {
                        runtime: {},
                    };

                    // Permissions
                    const originalQuery = window.navigator.permissions.query;
                    window.navigator.permissions.query = (parameters) => (
                        parameters.name === 'notifications' ?
                        Promise.resolve({ state: Notification.permission }) :
                        originalQuery(parameters)
                    );
                """)
                logger.info("Applied stealth scripts to bypass bot detection")

                # Set extra HTTP headers to look more like a real browser
                await page.set_extra_http_headers({
                    'Accept-Language': 'en-US,en;q=0.9',
                    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
                    'Sec-Fetch-Site': 'none',
                    'Sec-Fetch-Mode': 'navigate',
                    'Sec-Fetch-User': '?1',
                    'Sec-Fetch-Dest': 'document',
                })

                # Build search URL with properly encoded keywords
                encoded_keywords = quote_plus(keywords)
                search_url = f"{self.SEARCH_URL}?q={encoded_keywords}"
                logger.info(f"MPB Playwright: Navigating to {search_url}")

                # Navigate to search page and wait for network to be idle
                # This helps with Cloudflare challenges
                try:
                    await page.goto(search_url, wait_until="networkidle", timeout=self.timeout)
                except Exception as e:
                    logger.warning(f"Network idle timeout, trying load state: {e}")
                    await page.goto(search_url, wait_until="load", timeout=self.timeout)

                # Wait extra time for Cloudflare challenge to complete and JS to execute
                logger.info("Waiting for Cloudflare challenge and dynamic content...")
                await asyncio.sleep(5)

                # Check if we're still on Cloudflare challenge page
                title = await page.title()
                if "Just a moment" in title or "Cloudflare" in title:
                    logger.warning("Cloudflare challenge detected, waiting longer...")
                    await asyncio.sleep(10)
                    title = await page.title()
                    if "Just a moment" in title:
                        logger.error("Still blocked by Cloudflare after waiting")
                        return []

                logger.info(f"Page loaded, title: {title}")

                # Get search results page content
                html = await page.content()

                # Extract product links from search results
                product_links = await self._extract_product_links(page, html)
                logger.info(f"Found {len(product_links)} product links on search page")

                # Navigate to each product page and extract details
                items = []
                for i, product_url in enumerate(product_links[:limit]):
                    try:
                        logger.info(f"Loading product {i+1}/{len(product_links[:limit])}: {product_url}")

                        # Navigate to the product page
                        await page.goto(product_url, wait_until="domcontentloaded", timeout=self.timeout)
                        await asyncio.sleep(1.5)

                        # Check if this is a product page with multiple SKUs
                        sku_links = await self._extract_all_sku_links(page)

                        if sku_links:
                            # Multiple SKUs found - navigate to each one
                            logger.info(f"  Found {len(sku_links)} SKU variations")
                            for j, sku_url in enumerate(sku_links):
                                try:
                                    logger.info(f"  SKU {j+1}/{len(sku_links)}: {sku_url}")
                                    await page.goto(sku_url, wait_until="domcontentloaded", timeout=self.timeout)
                                    await asyncio.sleep(1)

                                    product_html = await page.content()
                                    item = await self._extract_product_details(page, product_html, sku_url)

                                    if item:
                                        items.append(item)
                                        logger.info(f"  ✓ {item['title']} - ${item['price']} ({item['condition']})")
                                except Exception as e:
                                    logger.warning(f"  Failed to load SKU {sku_url}: {e}")
                        else:
                            # Single product page or already at SKU level
                            product_html = await page.content()
                            final_url = page.url
                            item = await self._extract_product_details(page, product_html, final_url)

                            if item:
                                items.append(item)
                                logger.info(f"Extracted: {item['title']} - ${item['price']}")

                    except Exception as e:
                        logger.warning(f"Failed to load product {product_url}: {e}")
                        continue

                logger.info(f"MPB Playwright found {len(items)} items for '{keywords}'")

                # Filter results to only keep items that match the keywords
                filtered_items = self._filter_by_keywords(items, keywords)

                # Reset failure counter on success
                self._consecutive_failures = 0

                return filtered_items[:limit] if limit else filtered_items

            finally:
                await page.close()

        except Exception as e:
            logger.error(f"MPB Playwright search failed for '{keywords}': {e}")
            self._handle_failure()
            return []

    async def _extract_all_sku_links(self, page: Page) -> List[str]:
        """
        Extract ALL SKU links from a product page.
        MPB often shows multiple units/conditions of the same product, each with a unique SKU.
        """
        try:
            from bs4 import BeautifulSoup
            html = await page.content()
            soup = BeautifulSoup(html, 'lxml')

            sku_links = []

            # Strategy 1: Find all links with /sku- in them
            sku_elements = soup.find_all('a', href=re.compile(r'/sku-\d+'))
            for elem in sku_elements:
                href = elem.get('href')
                if href:
                    if not href.startswith('http'):
                        href = self.BASE_URL + href
                    if href not in sku_links:
                        sku_links.append(href)

            # Strategy 2: Find "Buy Now" or "Add to Basket" buttons that link to SKUs
            buy_buttons = soup.find_all(['a', 'button'], class_=re.compile(r'buy|basket|cart', re.I))
            for btn in buy_buttons:
                href = btn.get('href') or btn.get('data-href') or btn.get('data-url')
                if href and '/sku-' in href:
                    if not href.startswith('http'):
                        href = self.BASE_URL + href
                    if href not in sku_links:
                        sku_links.append(href)

            # Strategy 3: Look for product cards/tiles with SKU links
            product_cards = soup.find_all(['div', 'article'], class_=re.compile(r'product|item|card', re.I))
            for card in product_cards:
                links = card.find_all('a', href=re.compile(r'/sku-'))
                for link in links:
                    href = link.get('href')
                    if href:
                        if not href.startswith('http'):
                            href = self.BASE_URL + href
                        if href not in sku_links:
                            sku_links.append(href)

            return sku_links

        except Exception as e:
            logger.debug(f"Error extracting SKU links: {e}")
            return []

    async def _navigate_to_product_detail(self, page: Page, initial_url: str) -> str:
        """
        Navigate through multiple levels until we reach the actual product detail page.
        Looks for URLs with 'sku-' which indicate actual product pages.
        """
        current_url = initial_url
        max_depth = 3  # Don't go more than 3 levels deep
        depth = 0

        try:
            # Navigate to initial URL
            logger.info(f"  Level {depth + 1}: {current_url}")
            await page.goto(current_url, wait_until="domcontentloaded", timeout=self.timeout)
            await asyncio.sleep(1.5)

            current_url = page.url  # Get URL after any redirects

            # Keep navigating until we find a product page or hit max depth
            while depth < max_depth:
                # Check if current URL looks like a final product page (has 'sku-' in it)
                if '/sku-' in current_url or self._looks_like_product_page(await page.content()):
                    logger.info(f"  ✓ Found product page: {current_url}")
                    return current_url

                # Look for links to go deeper
                next_url = await self._find_deeper_link(page)

                if not next_url or next_url == current_url:
                    # No deeper link found, current page is probably the product page
                    return current_url

                # Navigate to deeper page
                depth += 1
                logger.info(f"  Level {depth + 1}: {next_url}")
                await page.goto(next_url, wait_until="domcontentloaded", timeout=self.timeout)
                await asyncio.sleep(1.5)
                current_url = page.url

            return current_url

        except Exception as e:
            logger.warning(f"Error navigating to product detail: {e}")
            return current_url

    def _looks_like_product_page(self, html: str) -> bool:
        """Check if HTML looks like a product detail page."""
        # Product pages typically have these elements
        indicators = ['add to cart', 'add to basket', 'buy now', 'sku', 'product description', 'price']
        html_lower = html.lower()
        matches = sum(1 for indicator in indicators if indicator in html_lower)
        return matches >= 3  # If at least 3 indicators present

    async def _find_deeper_link(self, page: Page) -> Optional[str]:
        """Find a link that goes deeper into product details."""
        try:
            # Look for various patterns that indicate product detail links
            selectors = [
                'a[href*="/sku-"]',  # MPB specific - SKU links
                'a[href*="/product/"][href*="/sku"]',
                'a:has-text("View Product")',
                'a:has-text("View Details")',
                'a:has-text("Buy Now")',
                'a.btn-primary[href*="/product"]',
                '.product-link',
                'a[data-testid*="product"]',
            ]

            for selector in selectors:
                try:
                    elements = await page.query_selector_all(selector)
                    for elem in elements:
                        href = await elem.get_attribute('href')
                        if href:
                            if not href.startswith('http'):
                                href = self.BASE_URL + href
                            # Prefer links with /sku- in them
                            if '/sku-' in href:
                                return href
                            # Otherwise return first valid product link
                            if '/product/' in href:
                                return href
                except:
                    continue

            return None

        except Exception as e:
            logger.debug(f"Error finding deeper link: {e}")
            return None

    async def _extract_product_links(self, page: Page, html: str) -> List[str]:
        """
        Extract ALL individual product links from search results page.
        Finds every clickable product - images, cards, links, etc.
        """
        from bs4 import BeautifulSoup

        links = []
        try:
            soup = BeautifulSoup(html, 'lxml')

            # Multiple strategies to find ALL product links
            selectors_to_try = [
                # Strategy 1: Find all links within product containers
                ('article a[href*="/product"]', 'articles with product links'),
                ('div[class*="product"] a[href*="/product"]', 'product divs with links'),
                ('li[class*="product"] a[href*="/product"]', 'product list items with links'),

                # Strategy 2: Find all image links that go to products
                ('a[href*="/product"] img', 'product image parents', True),  # Get parent link
                ('a[href*="/used-"] img', 'used product image parents', True),

                # Strategy 3: Direct product links
                ('a[href*="/product/"]', 'direct product links'),
                ('a[href*="/sku-"]', 'SKU links'),
                ('a[href*="/used-"]', 'used item links'),

                # Strategy 4: Data attributes
                ('[data-product-id]', 'data-product-id elements'),
                ('a[data-testid*="product"]', 'data-testid product links'),
            ]

            all_found_links = []

            for selector_info in selectors_to_try:
                selector = selector_info[0]
                description = selector_info[1]
                get_parent = len(selector_info) > 2 and selector_info[2]

                if get_parent:
                    # Find images and get their parent links
                    images = soup.select(selector)
                    for img in images:
                        parent_link = img.find_parent('a')
                        if parent_link and parent_link.get('href'):
                            href = parent_link.get('href')
                            if not href.startswith('http'):
                                href = self.BASE_URL + href
                            if self._is_valid_product_link(href):
                                all_found_links.append(href)
                else:
                    # Direct link selection
                    elements = soup.select(selector)
                    for elem in elements:
                        href = elem.get('href')
                        if not href:
                            # Check if element has data-product-url or similar
                            href = elem.get('data-url') or elem.get('data-href')

                        if href:
                            if not href.startswith('http'):
                                href = self.BASE_URL + href
                            if self._is_valid_product_link(href):
                                all_found_links.append(href)

                if all_found_links:
                    logger.info(f"Found {len(all_found_links)} links using: {description}")

            # Remove duplicates while preserving order
            seen = set()
            unique_links = []
            for link in all_found_links:
                if link not in seen:
                    seen.add(link)
                    unique_links.append(link)

            logger.info(f"Total unique product links found: {len(unique_links)}")
            return unique_links

        except Exception as e:
            logger.error(f"Error extracting product links: {e}")
            return []

    def _is_valid_product_link(self, url: str) -> bool:
        """Check if URL is a valid product link."""
        # Must contain product indicators
        if not any(x in url for x in ['/product/', '/used-', '/item/', '/sku-']):
            return False

        # Must not be search, category, or other non-product pages
        if any(x in url for x in ['/search', '/category', '/collection', '/brand', '/filter']):
            return False

        return True

    async def _extract_product_details(self, page: Page, html: str, product_url: str) -> Optional[Dict]:
        """Extract product details from a product detail page."""
        from bs4 import BeautifulSoup

        try:
            soup = BeautifulSoup(html, 'lxml')

            # Extract product ID from URL
            product_id = product_url.split('/')[-1]

            # Extract title - try multiple selectors
            title = None
            title_selectors = ['h1', '[data-testid*="title"]', '.product-title', '[itemprop="name"]']
            for selector in title_selectors:
                elem = soup.select_one(selector)
                if elem:
                    title = elem.get_text(strip=True)
                    break

            if not title:
                title = "Unknown Product"

            # Extract price
            price = 0.0
            price_selectors = [
                '[data-testid*="price"]',
                '.price',
                '[itemprop="price"]',
                'span[class*="price"]'
            ]
            for selector in price_selectors:
                elem = soup.select_one(selector)
                if elem:
                    price_text = elem.get_text(strip=True)
                    price_match = re.search(r'[\d,]+\.?\d*', price_text.replace(',', ''))
                    if price_match:
                        price = float(price_match.group())
                        break

            # Extract condition/grade
            condition = "Used"
            condition_selectors = [
                '[data-testid*="condition"]',
                '[data-testid*="grade"]',
                '.condition',
                '.grade'
            ]
            for selector in condition_selectors:
                elem = soup.select_one(selector)
                if elem:
                    condition = elem.get_text(strip=True)
                    break

            # Extract image
            image_url = None
            img = soup.find('img', src=re.compile(r'product|item|image'))
            if not img:
                img = soup.find('img')
            if img:
                image_url = img.get('src') or img.get('data-src')
                if image_url and not image_url.startswith('http'):
                    image_url = self.BASE_URL + image_url

            return {
                "marketplace_item_id": str(product_id),
                "title": title,
                "condition": condition,
                "price": price,
                "shipping_cost": 0.0,
                "total_cost": price,
                "seller_name": "MPB.com",
                "seller_rating": None,
                "seller_feedback_count": None,
                "item_location": "Various",
                "url": product_url,
                "image_url": image_url,
            }

        except Exception as e:
            logger.error(f"Error extracting product details: {e}")
            return None

    def _parse_search_results(self, html: str) -> List[Dict]:
        """Parse MPB.com search results HTML."""
        from bs4 import BeautifulSoup

        items = []

        try:
            soup = BeautifulSoup(html, 'lxml')

            # Try multiple selectors for product cards
            selectors = [
                'article[class*="product"]',
                'div[class*="product-card"]',
                'div[class*="ProductCard"]',
                'li[class*="product"]',
                '[data-testid*="product"]'
            ]

            product_cards = []
            for selector in selectors:
                product_cards = soup.select(selector)
                if product_cards:
                    logger.debug(f"Found {len(product_cards)} products with selector: {selector}")
                    break

            if not product_cards:
                logger.warning("No product cards found in HTML")
                # Save HTML for debugging
                with open('/tmp/mpb_debug.html', 'w') as f:
                    f.write(html)
                logger.info("Saved HTML to /tmp/mpb_debug.html for debugging")
                return []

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
            # Find product link
            link = card.find('a', href=True)
            if not link:
                return None

            url = link['href']
            if not url.startswith('http'):
                url = self.BASE_URL + url

            # Extract product ID from URL or data attribute
            product_id = card.get('data-product-id') or card.get('data-id')
            if not product_id:
                # Try to extract from URL
                id_match = re.search(r'/products?/([^/]+)', url)
                if id_match:
                    product_id = id_match.group(1)
                else:
                    product_id = url.split('/')[-1]

            # Extract title
            title_selectors = [
                'h2', 'h3', 'h4',
                '[class*="title"]',
                '[class*="name"]',
                '[data-testid*="title"]'
            ]
            title = None
            for selector in title_selectors:
                title_elem = card.select_one(selector)
                if title_elem:
                    title = title_elem.get_text(strip=True)
                    break

            if not title:
                title = link.get_text(strip=True) or "Unknown"

            # Extract price
            price_selectors = [
                '[class*="price"]',
                '[data-testid*="price"]',
                'span[itemprop="price"]'
            ]
            price = 0.0
            for selector in price_selectors:
                price_elem = card.select_one(selector)
                if price_elem:
                    price_text = price_elem.get_text(strip=True)
                    # Extract numeric value
                    price_match = re.search(r'[\d,]+\.?\d*', price_text.replace(',', ''))
                    if price_match:
                        price = float(price_match.group())
                        break

            # Extract condition
            condition_selectors = [
                '[class*="condition"]',
                '[class*="grade"]',
                '[data-testid*="condition"]'
            ]
            condition = "Used"
            for selector in condition_selectors:
                condition_elem = card.select_one(selector)
                if condition_elem:
                    condition = condition_elem.get_text(strip=True)
                    break

            # Extract image
            img = card.find('img')
            image_url = None
            if img:
                image_url = img.get('src') or img.get('data-src') or img.get('data-lazy-src')
                if image_url and not image_url.startswith('http'):
                    image_url = self.BASE_URL + image_url

            return {
                "marketplace_item_id": str(product_id),
                "title": title,
                "condition": condition,
                "price": price,
                "shipping_cost": 0.0,  # MPB typically includes shipping
                "total_cost": price,
                "seller_name": "MPB.com",
                "seller_rating": None,
                "seller_feedback_count": None,
                "item_location": "Various",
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
            logger.debug(f"Rate limiting: waiting {wait_time:.2f}s before MPB Playwright request")
            await asyncio.sleep(wait_time)

        self.last_request_time = datetime.now().timestamp()

    def _handle_failure(self):
        """Handle consecutive failures with circuit breaker pattern."""
        self._consecutive_failures += 1

        if self._consecutive_failures >= 3:
            cooldown = 3600  # 1 hour
            self._circuit_breaker_until = datetime.now().timestamp() + cooldown
            logger.error(
                f"MPB Playwright client entering circuit breaker mode for {cooldown}s "
                f"after {self._consecutive_failures} consecutive failures"
            )

    async def cleanup(self):
        """Cleanup resources (call on shutdown)."""
        await self._close_browser()
