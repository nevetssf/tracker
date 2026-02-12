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


class FredMirandaClient(MarketplaceClient):
    """Fred Miranda Buy & Sell forum client using Playwright."""

    def __init__(self):
        self.base_url = "https://www.fredmiranda.com"
        self.forum_url = "https://www.fredmiranda.com/forum/board/10"  # Buy & Sell Photo-Gear forum
        self.rate_limit_seconds = settings.mpb_rate_limit_seconds
        self.timeout_seconds = settings.mpb_timeout_seconds
        self.last_request_time = 0
        # Persistent browser data directory to save cookies
        from pathlib import Path
        self.browser_data_dir = Path.home() / ".shopping" / "fm_browser_data"
        self.browser_data_dir.mkdir(parents=True, exist_ok=True)

    @property
    def marketplace_name(self) -> str:
        return "fredmiranda"

    async def is_available(self) -> bool:
        """Check if Fred Miranda credentials are configured."""
        return (
            settings.fm_enabled and
            settings.fm_username is not None and
            settings.fm_password is not None
        )

    async def _login(self, page: Page) -> bool:
        """Login to Fred Miranda forum with two-step process (Cloudflare in between)."""
        try:
            logger.info("Logging in to Fred Miranda...")

            # Navigate to login page with extended timeout
            await page.goto(f"{self.base_url}/forum/login.php",
                          wait_until='networkidle',
                          timeout=60000)  # 60 seconds
            logger.info("Login page loaded, waiting for Cloudflare...")
            await asyncio.sleep(5)

            # Wait for Cloudflare challenge to complete (extended timeout)
            # Look for the username field to be interactable
            try:
                await page.wait_for_selector('input[name="username"]', state='visible', timeout=45000)  # 45 seconds
                logger.info("Username field is visible")
            except Exception as e:
                logger.error(f"Cloudflare challenge may have blocked us: {e}")
                return False

            # Give extra time for any remaining Cloudflare checks
            await asyncio.sleep(3)

            # Step 1: Type username slowly (more human-like)
            logger.info("Step 1: Typing username...")
            username_input = page.locator('input[name="username"]')
            await username_input.click()
            await asyncio.sleep(0.5)
            await username_input.type(settings.fm_username, delay=100)  # 100ms between keystrokes
            await asyncio.sleep(1)

            # Check if there's a "Next" button or if password field is already visible
            logger.info("Checking for password field...")
            password_visible = await page.locator('input[name="password"]').is_visible()

            if not password_visible:
                logger.info("Waiting for Cloudflare to show password field...")
                await asyncio.sleep(8)

                try:
                    await page.wait_for_selector('input[name="password"]', state='visible', timeout=45000)  # 45 seconds
                    logger.info("Password field appeared")
                except Exception as e:
                    logger.error(f"Password field never appeared: {e}")
                    return False

            await asyncio.sleep(3)

            # Step 2: Type password slowly
            logger.info("Step 2: Typing password...")
            password_input = page.locator('input[name="password"]')
            await password_input.click()
            await asyncio.sleep(0.5)
            await password_input.type(settings.fm_password, delay=100)
            await asyncio.sleep(1)

            # Click login button
            logger.info("Clicking login button...")
            await page.click('input[name="login"]')

            # Wait for navigation after login
            await asyncio.sleep(5)

            # Check if login was successful by looking for logout link
            html = await page.content()
            if 'logout' in html.lower() or 'log out' in html.lower():
                logger.info("✓ Successfully logged in to Fred Miranda")
                return True
            else:
                logger.error("Fred Miranda login failed - no logout link found")
                # Log part of the page for debugging
                logger.debug(f"Page content sample: {html[:500]}")
                return False

        except Exception as e:
            logger.error(f"Error logging in to Fred Miranda: {e}")
            return False

    async def search_items(self, keywords: str, limit: int = 100) -> List[Dict]:
        """Search for items in Fred Miranda Buy & Sell forum."""
        logger.info(f"Searching Fred Miranda for: {keywords}")

        # Rate limiting
        current_time = asyncio.get_event_loop().time()
        time_since_last = current_time - self.last_request_time
        if time_since_last < self.rate_limit_seconds:
            wait_time = self.rate_limit_seconds - time_since_last
            logger.info(f"Rate limiting: waiting {wait_time:.1f} seconds before Fred Miranda request")
            await asyncio.sleep(wait_time)

        self.last_request_time = asyncio.get_event_loop().time()

        try:
            async with async_playwright() as p:
                # Use Chromium with persistent context to save cookies/state
                logger.info(f"Using persistent browser data: {self.browser_data_dir}")
                context = await p.chromium.launch_persistent_context(
                    user_data_dir=str(self.browser_data_dir),
                    headless=False,  # Run visible browser to avoid detection
                    viewport={'width': 1920, 'height': 1080},
                    user_agent=settings.user_agent,
                    locale='en-US',
                    timezone_id='America/New_York',
                    args=[
                        '--disable-blink-features=AutomationControlled',
                        '--disable-dev-shm-usage',
                        '--no-sandbox',
                    ]
                )

                # Get or create the first page
                if len(context.pages) > 0:
                    page = context.pages[0]
                else:
                    page = await context.new_page()

                # Add manual stealth techniques
                await page.add_init_script("""
                    // Remove webdriver property
                    Object.defineProperty(navigator, 'webdriver', {
                        get: () => undefined
                    });

                    // Mock plugins
                    Object.defineProperty(navigator, 'plugins', {
                        get: () => [1, 2, 3, 4, 5]
                    });

                    // Mock languages
                    Object.defineProperty(navigator, 'languages', {
                        get: () => ['en-US', 'en']
                    });

                    // Mock chrome object
                    window.chrome = {
                        runtime: {}
                    };

                    // Mock permissions
                    const originalQuery = window.navigator.permissions.query;
                    window.navigator.permissions.query = (parameters) => (
                        parameters.name === 'notifications' ?
                            Promise.resolve({ state: Notification.permission }) :
                            originalQuery(parameters)
                    );
                """)

                # Check if already logged in (from previous session)
                await page.goto(self.base_url, wait_until='domcontentloaded', timeout=30000)
                await asyncio.sleep(2)
                html = await page.content()

                already_logged_in = 'logout' in html.lower() or 'log out' in html.lower()

                if already_logged_in:
                    logger.info("✓ Already logged in to Fred Miranda (using saved cookies)")
                else:
                    # Need to login
                    logger.info("Not logged in, attempting login...")
                    if not await self._login(page):
                        logger.error("Failed to login to Fred Miranda, skipping search")
                        await context.close()
                        return []

                # Navigate to Buy & Sell forum
                await page.goto(self.forum_url,
                              wait_until='domcontentloaded',
                              timeout=self.timeout_seconds * 1000)
                await asyncio.sleep(2)

                # Use forum search
                search_url = f"{self.base_url}/forum/search.php?keywords={quote_plus(keywords)}&fid[]=10&sf=titleonly&sr=topics"
                logger.info(f"Fred Miranda search URL: {search_url}")

                await page.goto(search_url,
                              wait_until='domcontentloaded',
                              timeout=self.timeout_seconds * 1000)
                await asyncio.sleep(2)

                html = await page.content()
                items = self._parse_search_results(html, keywords)

                await context.close()
                logger.info(f"Fred Miranda search completed. Found {len(items)} items")
                return items[:limit]

        except Exception as e:
            logger.error(f"Error searching Fred Miranda: {e}")
            return []

    def _parse_search_results(self, html: str, keywords: str) -> List[Dict]:
        """Parse Fred Miranda forum search results."""
        soup = BeautifulSoup(html, 'lxml')
        items = []

        # Find all topic rows (forum posts)
        # Fred Miranda uses <li class="row"> for each topic
        topic_rows = soup.find_all('li', class_='row')
        logger.info(f"Found {len(topic_rows)} topic rows")

        for row in topic_rows:
            try:
                # Extract topic link and title
                title_elem = row.find('a', class_='topictitle')
                if not title_elem:
                    continue

                title = title_elem.get_text(strip=True)
                url = title_elem.get('href', '')
                if url and not url.startswith('http'):
                    url = urljoin(self.base_url, url)

                # Extract price using regex from title
                # Common patterns: $500, $1,200, $1500 USD, etc.
                price_match = re.search(r'\$\s*(\d{1,3}(?:,?\d{3})*(?:\.\d{2})?)', title)
                if not price_match:
                    # Skip posts without clear prices
                    continue

                price = float(price_match.group(1).replace(',', ''))

                # Validate price range
                if price < 10.0 or price > 50000.0:
                    continue

                # Extract condition from title using keywords
                condition = self._extract_condition(title)

                # Extract seller username
                seller_elem = row.find('dd', class_='author')
                seller_name = "Unknown"
                if seller_elem:
                    seller_link = seller_elem.find('a')
                    if seller_link:
                        seller_name = seller_link.get_text(strip=True)

                # Extract post date
                date_elem = row.find('time')
                post_date = "Unknown"
                if date_elem:
                    post_date = date_elem.get_text(strip=True)

                # Generate unique ID from URL
                item_id_match = re.search(r't=(\d+)', url)
                item_id = item_id_match.group(1) if item_id_match else str(abs(hash(url)))

                item = {
                    "marketplace_item_id": f"fm-{item_id}",
                    "title": title,
                    "condition": condition,
                    "price": price,
                    "shipping_cost": 0.0,  # Usually not specified in forum posts
                    "total_cost": price,
                    "seller_name": seller_name,
                    "seller_rating": None,  # FM doesn't show ratings in search
                    "seller_feedback_count": None,
                    "item_location": post_date,  # Use post date as location field
                    "url": url,
                    "image_url": None
                }

                items.append(item)
                logger.info(f"  ✓ {title} - ${price}")

            except Exception as e:
                logger.debug(f"Error parsing Fred Miranda topic: {e}")
                continue

        return items

    def _extract_condition(self, text: str) -> str:
        """Extract condition from post title using common keywords."""
        text_upper = text.upper()

        condition_patterns = [
            (r'\bMINT[-\s]', 'Mint-'),
            (r'\bMINT\+', 'Mint+'),
            (r'\bMINT\b', 'Mint'),
            (r'\bLIKE\s+NEW\b', 'Like New'),
            (r'\bEXCELLENT\+', 'Excellent+'),
            (r'\bEXCELLENT\b', 'Excellent'),
            (r'\bVERY\s+GOOD\b', 'Very Good'),
            (r'\bGOOD\b', 'Good'),
            (r'\bNEW\b', 'New'),
            (r'\bBRAND\s+NEW\b', 'Brand New'),
            (r'\bNIB\b', 'New in Box'),
            (r'\bUSED\b', 'Used'),
        ]

        for pattern, condition in condition_patterns:
            if re.search(pattern, text_upper):
                return condition

        return "Used"  # Default condition
