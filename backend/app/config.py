from pydantic_settings import BaseSettings
from typing import Optional
import json
import os
from pathlib import Path
from cryptography.fernet import Fernet
import base64


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # Database
    database_url: str = "sqlite:///./tracker.db"

    # eBay API credentials
    ebay_app_id: Optional[str] = None
    ebay_cert_id: Optional[str] = None
    ebay_dev_id: Optional[str] = None

    # Scheduling
    scan_schedule_hour: int = 9  # Default: 9 AM
    scan_schedule_minute: int = 0
    auto_scan_enabled: bool = True  # Enable/disable automatic scanning

    # API settings
    api_rate_limit: int = 5000  # eBay daily rate limit

    # MPB.com web scraping settings
    mpb_enabled: bool = True
    mpb_rate_limit_seconds: int = 5  # Minimum seconds between requests
    mpb_timeout_seconds: int = 30
    mpb_max_retries: int = 3

    # Fred Miranda forum settings
    fm_enabled: bool = True
    fm_username: Optional[str] = None
    fm_password: Optional[str] = None

    # User agent for web scraping
    user_agent: str = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"

    # Authentication
    jwt_secret_key: str = "change-this-secret-key-in-production-to-something-random-and-secure"
    jwt_algorithm: str = "HS256"
    jwt_expiration_minutes: int = 60 * 24  # 24 hours

    class Config:
        env_file = ".env"

    def _get_settings_dir(self) -> Path:
        """Get the settings directory (~/.shopping)."""
        settings_dir = Path.home() / ".shopping"
        settings_dir.mkdir(exist_ok=True, mode=0o700)  # Create with restrictive permissions
        return settings_dir

    def _get_encryption_key(self) -> bytes:
        """Get or create encryption key."""
        key_file = self._get_settings_dir() / ".key"

        if key_file.exists():
            # Load existing key
            with open(key_file, 'rb') as f:
                return f.read()
        else:
            # Generate new key
            key = Fernet.generate_key()
            with open(key_file, 'wb') as f:
                f.write(key)
            # Set restrictive permissions
            os.chmod(key_file, 0o600)
            return key

    def _encrypt_value(self, value: str) -> str:
        """Encrypt a sensitive value."""
        if not value:
            return value
        key = self._get_encryption_key()
        f = Fernet(key)
        encrypted = f.encrypt(value.encode())
        return base64.b64encode(encrypted).decode()

    def _decrypt_value(self, encrypted_value: str) -> str:
        """Decrypt a sensitive value."""
        if not encrypted_value:
            return encrypted_value
        try:
            key = self._get_encryption_key()
            f = Fernet(key)
            encrypted_bytes = base64.b64decode(encrypted_value.encode())
            decrypted = f.decrypt(encrypted_bytes)
            return decrypted.decode()
        except Exception:
            # If decryption fails, return empty string
            return ""

    def save_to_file(self, settings_file: str = "user_settings.json"):
        """Save user-configurable settings to a JSON file with encrypted passwords."""
        # Only save user-modifiable settings
        user_settings = {
            "scan_schedule_hour": self.scan_schedule_hour,
            "scan_schedule_minute": self.scan_schedule_minute,
            "auto_scan_enabled": self.auto_scan_enabled,
            "ebay_app_id": self.ebay_app_id,
            "ebay_cert_id": self._encrypt_value(self.ebay_cert_id) if self.ebay_cert_id else None,
            "ebay_dev_id": self._encrypt_value(self.ebay_dev_id) if self.ebay_dev_id else None,
            "mpb_rate_limit_seconds": self.mpb_rate_limit_seconds,
            "fm_username": self.fm_username,
            "fm_password": self._encrypt_value(self.fm_password) if self.fm_password else None,
        }

        settings_path = self._get_settings_dir() / settings_file
        with open(settings_path, 'w') as f:
            json.dump(user_settings, f, indent=2)
        # Set restrictive permissions
        os.chmod(settings_path, 0o600)

    def load_from_file(self, settings_file: str = "user_settings.json"):
        """Load user-configurable settings from JSON file if it exists, decrypting passwords."""
        settings_path = self._get_settings_dir() / settings_file
        if settings_path.exists():
            with open(settings_path, 'r') as f:
                user_settings = json.load(f)
                # Update settings with values from file, decrypting sensitive fields
                for key, value in user_settings.items():
                    if hasattr(self, key):
                        # Decrypt password fields
                        if key in ['ebay_cert_id', 'ebay_dev_id', 'fm_password'] and value:
                            setattr(self, key, self._decrypt_value(value))
                        else:
                            setattr(self, key, value)


settings = Settings()
# Load persistent user settings on startup
settings.load_from_file()
