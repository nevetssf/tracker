import httpx
from typing import List, Dict, Optional
from .config import settings
from .marketplace_base import MarketplaceClient
import logging

logger = logging.getLogger(__name__)


class EbayAPIClient(MarketplaceClient):
    """Client for interacting with eBay Finding API."""

    # eBay Finding API endpoint
    FINDING_API_URL = "https://svcs.ebay.com/services/search/FindingService/v1"

    def __init__(self):
        self.app_id = settings.ebay_app_id
        if not self.app_id:
            logger.warning("eBay App ID not configured. Set EBAY_APP_ID in .env")

    @property
    def marketplace_name(self) -> str:
        """Return the marketplace identifier."""
        return "ebay"

    async def is_available(self) -> bool:
        """Check if eBay API client is configured and available."""
        return bool(self.app_id)

    async def search_items(self, keywords: str, limit: int = 100) -> List[Dict]:
        """
        Search for items on eBay using the Finding API.

        Args:
            keywords: Search keywords
            limit: Maximum number of results (max 100 per request)

        Returns:
            List of item dictionaries with normalized fields
        """
        if not self.app_id:
            raise ValueError("eBay App ID not configured")

        params = {
            "OPERATION-NAME": "findItemsAdvanced",
            "SERVICE-VERSION": "1.0.0",
            "SECURITY-APPNAME": self.app_id,
            "RESPONSE-DATA-FORMAT": "JSON",
            "REST-PAYLOAD": "",
            "keywords": keywords,
            "paginationInput.entriesPerPage": min(limit, 100),
            "sortOrder": "StartTimeNewest"
        }

        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.get(self.FINDING_API_URL, params=params)
                response.raise_for_status()
                data = response.json()

                items = self._parse_response(data)
                # Filter results to only keep items that match the keywords
                filtered_items = self._filter_by_keywords(items, keywords)
                return filtered_items

        except httpx.HTTPError as e:
            logger.error(f"eBay API request failed: {e}")
            raise

    def _parse_response(self, data: Dict) -> List[Dict]:
        """Parse eBay API response into normalized item dictionaries."""
        items = []

        try:
            search_result = data.get("findItemsAdvancedResponse", [{}])[0]
            search_results = search_result.get("searchResult", [{}])[0]
            raw_items = search_results.get("item", [])

            for raw_item in raw_items:
                item = self._normalize_item(raw_item)
                if item:
                    items.append(item)

        except (KeyError, IndexError) as e:
            logger.error(f"Error parsing eBay response: {e}")

        return items

    def _normalize_item(self, raw_item: Dict) -> Optional[Dict]:
        """Normalize a single eBay item into our standard format."""
        try:
            # Extract price information
            selling_status = raw_item.get("sellingStatus", [{}])[0]
            current_price = selling_status.get("currentPrice", [{}])[0]
            price = float(current_price.get("__value__", 0))

            # Extract shipping cost
            shipping_info = raw_item.get("shippingInfo", [{}])[0]
            shipping_cost_data = shipping_info.get("shippingServiceCost", [{}])[0]
            shipping_cost = float(shipping_cost_data.get("__value__", 0))

            # Extract seller info
            seller_info = raw_item.get("sellerInfo", [{}])[0]
            seller_name = seller_info.get("sellerUserName", [""])[0]

            # Feedback score as proxy for rating
            feedback_score = seller_info.get("feedbackScore", [None])[0]
            positive_percentage = seller_info.get("positiveFeedbackPercent", [None])[0]

            return {
                "marketplace_item_id": raw_item.get("itemId", [""])[0],
                "title": raw_item.get("title", [""])[0],
                "condition": raw_item.get("condition", [{}])[0].get("conditionDisplayName", [""])[0],
                "price": price,
                "shipping_cost": shipping_cost,
                "total_cost": price + shipping_cost,
                "seller_name": seller_name,
                "seller_rating": float(positive_percentage) if positive_percentage else None,
                "seller_feedback_count": int(feedback_score) if feedback_score else None,
                "item_location": raw_item.get("location", [""])[0],
                "url": raw_item.get("viewItemURL", [""])[0],
                "image_url": raw_item.get("galleryURL", [""])[0],
            }

        except (KeyError, ValueError, TypeError) as e:
            logger.error(f"Error normalizing item: {e}")
            return None
