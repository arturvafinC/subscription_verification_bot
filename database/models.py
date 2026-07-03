from dataclasses import dataclass, field
from typing import Optional
from datetime import datetime


@dataclass
class User:
    """Модель пользователя Telegram"""
    user_id: int
    first_name: str
    region: str
    location_code: Optional[str] = None
    country: Optional[str] = None
    city: Optional[str] = None
    country_code: Optional[str] = None
    city_code: Optional[str] = None
    ru_region_code: Optional[str] = None
    phone_city_code: Optional[str] = None
    phone_country_code: Optional[str] = None
    last_name: Optional[str] = None
    username: Optional[str] = None
    language_code: Optional[str] = None
    is_bot: bool = False
    is_premium: Optional[bool] = None
    is_subscribed: bool = False
    notifications_enabled: bool = False
    bitrix_id: Optional[str] = None
    amocrm_id: Optional[str] = None
    added_date: Optional[datetime] = field(default_factory=datetime.now)
    last_checked: Optional[datetime] = None

    def __repr__(self) -> str:
        return (f"User({self.user_id}, {self.first_name}, "
                f"subscribed={self.is_subscribed}, "
                f"notifications={self.notifications_enabled}, "
                f"region={self.region}, "
                f"bitrix_id={self.bitrix_id}, amocrm_id={self.amocrm_id})")
