"""
Marketplace registry for managing available marketplace integrations.

This registry pattern allows easy addition of new marketplaces without
modifying existing code.
"""

from typing import Dict, List
from .marketplace_base import MarketplaceClient
from .ebay_api import EbayAPIClient
from .mpb_client_playwright import MPBClientPlaywright
from .keh_client_playwright import KEHClient
from .camerawest_client_playwright import CameraWestClient
from .leicastoremiami_client_playwright import LeicaStoreMiamiClient
from .leicastoreboston_client_playwright import LeicaStoreBostonClient
from .victorycamera_client_playwright import VictoryCameraClient
from .bh_client_playwright import BHPhotoClient
from .adorama_client_playwright import AdoramaClient
from .usedphotopro_client_playwright import UsedPhotoProClient
# from .fredmiranda_client_playwright import FredMirandaClient  # Disabled: Cloudflare too aggressive
import logging

logger = logging.getLogger(__name__)


class MarketplaceRegistry:
    """
    Central registry for all marketplace integrations.

    To add a new marketplace:
    1. Create a new client class inheriting from MarketplaceClient
    2. Add it to the _clients dictionary below
    3. No other code changes needed!
    """

    _clients = {
        "ebay": EbayAPIClient,
        "mpb": MPBClientPlaywright,
        "keh": KEHClient,
        "camerawest": CameraWestClient,
        "leicamiami": LeicaStoreMiamiClient,
        "leicaboston": LeicaStoreBostonClient,
        "victory": VictoryCameraClient,
        "bh": BHPhotoClient,
        "adorama": AdoramaClient,
        "usedphotopro": UsedPhotoProClient,
        # "fredmiranda": FredMirandaClient,  # Disabled: Cloudflare too aggressive
    }

    @classmethod
    async def get_client(cls, marketplace: str) -> MarketplaceClient:
        """
        Get a marketplace client by name.

        Args:
            marketplace: Marketplace identifier (e.g., "ebay", "mpb")

        Returns:
            MarketplaceClient instance

        Raises:
            ValueError: If marketplace is not registered
        """
        if marketplace not in cls._clients:
            raise ValueError(
                f"Unknown marketplace: {marketplace}. "
                f"Available: {', '.join(cls._clients.keys())}"
            )

        client_class = cls._clients[marketplace]
        return client_class()

    @classmethod
    async def get_available_clients(cls) -> Dict[str, MarketplaceClient]:
        """
        Get all available (configured and working) marketplace clients.

        Returns:
            Dictionary mapping marketplace names to client instances
        """
        available = {}

        for name, client_class in cls._clients.items():
            try:
                client = client_class()
                if await client.is_available():
                    available[name] = client
                    logger.info(f"Marketplace '{name}' is available")
                else:
                    logger.info(f"Marketplace '{name}' is not available")
            except Exception as e:
                logger.error(f"Error checking marketplace '{name}': {e}")

        return available

    @classmethod
    def get_all_marketplace_names(cls) -> List[str]:
        """
        Get list of all registered marketplace names.

        Returns:
            List of marketplace identifiers
        """
        return list(cls._clients.keys())
