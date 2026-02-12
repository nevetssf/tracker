import asyncio
import logging
from typing import List, Dict
from urllib.parse import quote_plus
from playwright.async_api import async_playwright, Page
from bs4 import BeautifulSoup
import re
from io import BytesIO
from PIL import Image
import pytesseract
from .marketplace_base import MarketplaceClient
from .config import settings

logger = logging.getLogger(__name__)


class KEHClient(MarketplaceClient):
    """KEH.com marketplace client using Playwright for web scraping."""

    def __init__(self):
        self.base_url = "https://www.keh.com"
        self.rate_limit_seconds = settings.mpb_rate_limit_seconds  # Reuse MPB rate limit
        self.timeout_seconds = settings.mpb_timeout_seconds
        self.last_request_time = 0

    @property
    def marketplace_name(self) -> str:
        return "keh"

    async def is_available(self) -> bool:
        """Check if KEH scraping is enabled."""
        return settings.mpb_enabled  # Reuse MPB enabled setting for now

    async def search_items(self, keywords: str, limit: int = 100) -> List[Dict]:
        """Search for items on KEH.com."""
        logger.info(f"Searching KEH.com for: {keywords}")

        # Rate limiting
        current_time = asyncio.get_event_loop().time()
        time_since_last = current_time - self.last_request_time
        if time_since_last < self.rate_limit_seconds:
            wait_time = self.rate_limit_seconds - time_since_last
            logger.info(f"Rate limiting: waiting {wait_time:.1f} seconds before KEH request")
            await asyncio.sleep(wait_time)

        self.last_request_time = asyncio.get_event_loop().time()

        try:
            async with async_playwright() as p:
                # Use Firefox for better Cloudflare compatibility
                browser = await p.firefox.launch(
                    headless=True,
                    firefox_user_prefs={
                        "general.useragent.override": settings.user_agent
                    }
                )

                context = await browser.new_context(
                    viewport={'width': 1920, 'height': 1080},
                    user_agent=settings.user_agent
                )

                page = await context.new_page()

                # Add stealth scripts
                await page.add_init_script("""
                    Object.defineProperty(navigator, 'webdriver', {get: () => undefined});
                    Object.defineProperty(navigator, 'plugins', {get: () => [1, 2, 3, 4, 5]});
                    Object.defineProperty(navigator, 'languages', {get: () => ['en-US', 'en']});
                """)

                # Construct search URL
                encoded_keywords = quote_plus(keywords)
                search_url = f"{self.base_url}/shop/search?q={encoded_keywords}"
                logger.info(f"KEH search URL: {search_url}")

                # Navigate to search page
                await page.goto(search_url, wait_until='domcontentloaded', timeout=self.timeout_seconds * 1000)
                await asyncio.sleep(2)  # Wait for dynamic content

                html = await page.content()

                # Extract product URLs from search results using structured data
                product_urls = await self._extract_product_urls_from_structured_data(page, html)
                logger.info(f"Found {len(product_urls)} product URLs on KEH")

                items = []
                max_products = min(30, len(product_urls))

                # Navigate to each product page to get individual condition variations
                for idx, product_url in enumerate(product_urls[:max_products], 1):
                    try:
                        logger.info(f"Loading product {idx}/{max_products}: {product_url}")

                        await page.goto(product_url, wait_until='domcontentloaded', timeout=self.timeout_seconds * 1000)
                        await asyncio.sleep(1)

                        product_html = await page.content()

                        # Extract all condition variations from this product page
                        variations = await self._extract_product_variations(page, product_html, product_url)
                        items.extend(variations)

                        logger.info(f"  Found {len(variations)} variations")

                    except Exception as e:
                        logger.error(f"Error loading product {product_url}: {e}")
                        continue

                await browser.close()
                logger.info(f"KEH search completed. Found {len(items)} total items")

                # Filter results to only keep items that match the keywords
                filtered_items = self._filter_by_keywords(items, keywords)
                return filtered_items


        except Exception as e:
            logger.error(f"Error searching KEH.com: {e}")
            return []

    async def _extract_product_urls_from_structured_data(self, page: Page, html: str) -> List[str]:
        """Extract product URLs from structured data (schema.org meta tags)."""
        soup = BeautifulSoup(html, 'lxml')
        product_urls = []

        # Find all product-item divs
        product_divs = soup.find_all('div', {'class': 'product-item'})
        logger.info(f"Found {len(product_divs)} product-item divs")

        for product_div in product_divs:
            url_meta = product_div.find('meta', {'itemprop': 'url'})
            if url_meta:
                url = url_meta.get('content', '')
                if url and url not in product_urls:
                    product_urls.append(url)

        return product_urls

    async def _extract_product_variations(self, page: Page, html: str, url: str) -> List[Dict]:
        """Extract individual condition variations from a product page using schema.org Product markup."""
        soup = BeautifulSoup(html, 'lxml')
        variations = []
        seen_items = set()  # Track unique SKU combinations

        # Look for divs with schema.org Product markup
        # KEH uses: <div itemscope itemtype="https://schema.org/Product">
        product_divs = soup.find_all('div', attrs={'itemscope': True, 'itemtype': 'https://schema.org/Product'})
        logger.info(f"Found {len(product_divs)} schema.org Product items on page")

        for idx, product_div in enumerate(product_divs, 1):
            try:
                # Extract structured data from meta tags
                name_meta = product_div.find('meta', {'itemprop': 'name'})
                sku_meta = product_div.find('meta', {'itemprop': 'sku'})
                price_meta = product_div.find('meta', {'itemprop': 'price'})

                if not name_meta or not sku_meta or not price_meta:
                    logger.debug(f"  Item {idx}: Missing required meta tags")
                    continue

                # Extract values from meta tags
                title = name_meta.get('content', '').strip()
                sku = sku_meta.get('content', '').strip()
                price_str = price_meta.get('content', '').strip()

                if not title or not sku or not price_str:
                    logger.debug(f"  Item {idx}: Empty meta tag values")
                    continue

                # Parse price
                try:
                    price = float(price_str)
                except ValueError:
                    logger.debug(f"  Item {idx}: Invalid price: {price_str}")
                    continue

                # Validate price range
                if price < 100.0 or price > 50000.0:
                    logger.debug(f"  Item {idx}: Price out of range: ${price}")
                    continue

                # Check for duplicates using SKU
                if sku in seen_items:
                    logger.debug(f"  Item {idx}: Duplicate SKU: {sku}")
                    continue

                seen_items.add(sku)

                # Extract condition/grade from the div text
                # KEH displays grades like "LN-", "EX+", "EX" in span elements
                div_text = product_div.get_text()
                condition = self._extract_condition(div_text)

                if condition == "Unknown":
                    # Try to extract from spans specifically
                    grade_spans = product_div.find_all('span', class_=re.compile(r'grade|condition', re.I))
                    for span in grade_spans:
                        span_text = span.get_text(strip=True)
                        condition = self._extract_condition(span_text)
                        if condition != "Unknown":
                            break

                # If still unknown, use a default but still include the item
                if condition == "Unknown":
                    logger.warning(f"  Item {idx}: Could not determine condition, using 'Used'")
                    condition = "Used"

                variation = {
                    "marketplace_item_id": f"keh-{sku}",
                    "title": title,
                    "condition": condition,
                    "price": price,
                    "shipping_cost": 0.0,
                    "total_cost": price,
                    "seller_name": "KEH Camera",
                    "seller_rating": None,
                    "seller_feedback_count": None,
                    "item_location": "Atlanta, GA",
                    "url": url,
                    "image_url": None
                }

                variations.append(variation)
                logger.info(f"  ✓ Item {idx}: {condition} - ${price} - {title} (SKU: {sku})")

            except Exception as e:
                logger.error(f"Error parsing product {idx}: {e}")
                continue

        logger.info(f"Total variations extracted: {len(variations)}")
        return variations

    def _parse_variation_element(self, elem, base_title: str, url: str, idx: int) -> Dict:
        """Parse a single condition variation element."""
        text = elem.get_text()

        # Extract condition
        condition = self._extract_condition(text)

        # Extract price
        price_match = re.search(r'\$?([\d,]+\.?\d*)', text)
        if not price_match:
            return None

        price = float(price_match.group(1).replace(',', ''))

        # Validate price
        if price < 1.0 or price > 50000.0:
            return None

        # Extract SKU or ID if present
        sku_match = re.search(r'(\d{6,})', text)
        item_id = sku_match.group(1) if sku_match else f"{hash(url)}-{idx}"

        return {
            "marketplace_item_id": f"keh-{item_id}",
            "title": f"{base_title} - {condition}",
            "condition": condition,
            "price": price,
            "shipping_cost": 0.0,
            "total_cost": price,
            "seller_name": "KEH Camera",
            "seller_rating": None,
            "seller_feedback_count": None,
            "item_location": "Atlanta, GA",
            "url": url,
            "image_url": None
        }

    def _extract_price_from_page(self, soup: BeautifulSoup) -> float:
        """Extract price from product page."""
        # Look for price in various common locations
        price_elem = soup.find(['span', 'div', 'p'], class_=re.compile(r'price', re.I))
        if price_elem:
            price_text = price_elem.get_text()
            price_match = re.search(r'\$?([\d,]+\.?\d*)', price_text)
            if price_match:
                return float(price_match.group(1).replace(',', ''))
        return 0.0

    def _extract_condition(self, text: str) -> str:
        """Extract KEH condition grade from text using their specific grading system."""
        text_upper = text.upper()

        # KEH's condition grades in order of priority (most specific first)
        # Format: (pattern, display_name)
        keh_grades = [
            ('LIKE NEW MINUS', 'Like New Minus'),
            ('LIKE-NEW MINUS', 'Like New Minus'),
            ('LN-', 'Like New Minus'),
            ('LIKE NEW PLUS', 'Like New Plus'),
            ('LIKE-NEW PLUS', 'Like New Plus'),
            ('LN+', 'Like New Plus'),
            ('LIKE NEW', 'Like New'),
            ('LIKE-NEW', 'Like New'),
            ('LN', 'Like New'),
            ('EXCELLENT PLUS', 'Excellent Plus'),
            ('EXCELLENT+', 'Excellent Plus'),
            ('EX+', 'Excellent Plus'),
            ('EXCELLENT MINUS', 'Excellent Minus'),
            ('EXCELLENT-', 'Excellent Minus'),
            ('EX-', 'Excellent Minus'),
            ('EXCELLENT', 'Excellent'),
            ('EX', 'Excellent'),
            ('BARGAIN', 'Bargain'),
            ('BGN', 'Bargain'),
            ('UGLY', 'Ugly'),
            ('UGG', 'Ugly'),
            ('AS-IS', 'As-Is'),
            ('AS IS', 'As-Is'),
        ]

        for pattern, display_name in keh_grades:
            if pattern in text_upper:
                return display_name

        return "Unknown"

    async def _extract_product_group_links_OLD(self, page: Page, html: str, keywords: str = "") -> List[str]:
        """Extract product group/family links from clickable images using OCR."""
        soup = BeautifulSoup(html, 'lxml')
        group_links = []

        # Extract search keywords for matching
        search_terms = [term.lower() for term in keywords.split() if len(term) > 2]
        logger.info(f"Looking for images with text related to: {search_terms}")

        # Get all clickable images using Playwright locators
        try:
            image_links = await page.locator('a:has(img)').all()
            logger.info(f"Found {len(image_links)} clickable images on page")

            for idx, link_element in enumerate(image_links[:20], 1):  # Limit to 20 images
                try:
                    href = await link_element.get_attribute('href')
                    logger.info(f"Image {idx}: href={href}")

                    if not href or 'item-' in href:
                        logger.info(f"  Skipping - no href or direct item link")
                        continue

                    # Skip obviously irrelevant links
                    if any(pattern in href.lower() for pattern in ['cart', 'account', 'login', 'checkout']):
                        logger.info(f"  Skipping - irrelevant pattern")
                        continue

                    # Get the image element
                    img_element = link_element.locator('img').first
                    logger.info(f"  Taking screenshot of image...")

                    # Take a screenshot of the image
                    screenshot_bytes = await img_element.screenshot()
                    logger.info(f"  Screenshot size: {len(screenshot_bytes)} bytes")

                    # Use OCR to extract text from the image
                    image = Image.open(BytesIO(screenshot_bytes))
                    ocr_text = pytesseract.image_to_string(image).lower().strip()

                    logger.info(f"  OCR TEXT: '{ocr_text}'")
                    logger.info(f"  OCR length: {len(ocr_text)} characters")

                    # Calculate relevance score
                    relevance_score = sum(1 for term in search_terms if term in ocr_text)
                    logger.info(f"  Relevance score: {relevance_score} (searching for: {search_terms})")

                    if relevance_score > 0 and href not in group_links and '/shop/' in href:
                        logger.info(f"✓✓✓ RELEVANT IMAGE FOUND (score={relevance_score}): {href}")
                        logger.info(f"    Full OCR: '{ocr_text}'")
                        group_links.append(href)
                    else:
                        logger.info(f"✗ Skipped (score={relevance_score})")

                except Exception as e:
                    logger.error(f"Error processing image {idx}: {e}", exc_info=True)
                    continue

        except Exception as e:
            logger.error(f"Error extracting clickable images: {e}")

        logger.info(f"Found {len(group_links)} relevant images after OCR")
        return group_links

    def _is_no_results_page(self, html: str) -> bool:
        """Check if the page shows a 'no results' message."""
        soup = BeautifulSoup(html, 'lxml')
        text = soup.get_text().lower()

        # Only consider it "no results" if we see the message AND no product elements
        no_results_phrases = [
            'please try another search',
            'no results found',
            'no products found',
            '0 results'
        ]

        has_no_results_message = any(phrase in text for phrase in no_results_phrases)

        # Check if there are any product-like elements on the page
        has_products = bool(
            soup.find_all(['div', 'article', 'li'], class_=re.compile(r'product|item', re.I)) or
            soup.find_all('a', href=re.compile(r'/shop/|item-'))
        )

        # Only return True if we have the message AND no products
        return has_no_results_message and not has_products

    async def _extract_product_links(self, page: Page, html: str) -> List[str]:
        """Extract individual product page links (must contain 'item-')."""
        soup = BeautifulSoup(html, 'lxml')
        product_links = []

        # Only look for actual product pages with item IDs
        # KEH product URLs typically contain "item-" followed by a number
        for link in soup.find_all('a', href=re.compile(r'item-\d+')):
            href = link.get('href')
            if href and href not in product_links:
                # Make sure it's not a navigation/utility link
                if not any(pattern in href.lower() for pattern in ['?', '#', 'cart', 'compare']):
                    product_links.append(href)
                    logger.debug(f"Found product: {href}")

        logger.info(f"Extracted {len(product_links)} actual product links (with item IDs)")
        return product_links

    async def _extract_product_data(self, page: Page, html: str, url: str) -> List[Dict]:
        """Extract product data from a product page."""
        soup = BeautifulSoup(html, 'lxml')
        items = []

        # Try to extract product information
        title_elem = soup.find(['h1', 'h2'], class_=re.compile(r'product|title|name', re.I))
        if not title_elem:
            title_elem = soup.find('h1')

        title = title_elem.get_text(strip=True) if title_elem else "Unknown Item"

        # Look for condition options (KEH uses grades like BGN, EX, LN, etc.)
        condition_options = soup.find_all(['button', 'div', 'option'], class_=re.compile(r'condition|grade', re.I))

        if condition_options:
            # Multiple conditions available
            for option in condition_options:
                item_data = self._extract_item_from_element(soup, option, title, url)
                if item_data:
                    items.append(item_data)
                    logger.info(f"  ✓ {title} - ${item_data['price']} ({item_data['condition']})")
        else:
            # Single item
            item_data = self._extract_item_from_element(soup, soup, title, url)
            if item_data:
                items.append(item_data)
                logger.info(f"  ✓ {title} - ${item_data['price']} ({item_data['condition']})")

        return items

    def _extract_item_from_element(self, soup: BeautifulSoup, element, title: str, url: str) -> Dict:
        """Extract item data from a specific element (condition option or page)."""
        try:
            # Validate title looks like a product
            if not title or len(title) < 5 or title.lower() in ['unknown item', 'please try', 'search', 'no results']:
                return None

            # Extract condition
            condition = "Unknown"
            condition_elem = element.find(string=re.compile(r'BGN|EX|LN|AS-IS|NEW|GOOD|EXCELLENT|MINT', re.I))
            if condition_elem:
                condition = condition_elem.strip()
            elif hasattr(element, 'get_text'):
                text = element.get_text(strip=True)
                if any(grade in text.upper() for grade in ['BGN', 'EX', 'LN', 'AS-IS', 'NEW']):
                    condition = text

            # Extract price
            price = 0.0
            price_elem = element.find(string=re.compile(r'\$[\d,]+\.?\d*'))
            if not price_elem:
                price_elem = soup.find(['span', 'div', 'p'], class_=re.compile(r'price', re.I))

            if price_elem:
                price_text = price_elem if isinstance(price_elem, str) else price_elem.get_text(strip=True)
                price_match = re.search(r'\$?([\d,]+\.?\d*)', price_text)
                if price_match:
                    price = float(price_match.group(1).replace(',', ''))

            # Validate price is reasonable (between $1 and $50,000)
            if price < 1.0 or price > 50000.0:
                logger.debug(f"Skipping item with invalid price: ${price}")
                return None

            # Extract item ID from URL
            item_id_match = re.search(r'item-(\d+)', url)
            if not item_id_match:
                # Fallback: use hash of URL + condition
                item_id = str(hash(url + condition))[-10:]
            else:
                item_id = item_id_match.group(1)

            # KEH typically includes shipping in price or offers free shipping
            shipping_cost = 0.0

            return {
                "marketplace_item_id": f"keh-{item_id}-{condition.replace(' ', '-').lower()}",
                "title": title,
                "condition": condition,
                "price": price,
                "shipping_cost": shipping_cost,
                "total_cost": price + shipping_cost,
                "seller_name": "KEH Camera",
                "seller_rating": None,
                "seller_feedback_count": None,
                "item_location": "Atlanta, GA",  # KEH is based in Atlanta
                "url": url,
                "image_url": None  # Could extract if needed
            }

        except Exception as e:
            logger.error(f"Error extracting item data: {e}")
            return None
