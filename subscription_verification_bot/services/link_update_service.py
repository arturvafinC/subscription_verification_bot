import logging
from dataclasses import dataclass
from datetime import datetime

from database.locations import location_db


logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class LinkUpdateService:
    bot_username: str
    country_code: str = "01"

    async def update_ru_city_links(self, year: int | None = None, month: int | None = None) -> int:
        if not self.bot_username:
            raise ValueError("BOT_USERNAME is required to generate start links")

        if year is None or month is None:
            now = datetime.now()
            year = now.year if year is None else year
            month = now.month if month is None else month

        month_int = int(month)
        if month_int < 1 or month_int > 12:
            raise ValueError("month must be between 1 and 12")

        await location_db.init_db()
        updated = await location_db.update_ru_city_links(
            bot_username=self.bot_username,
            country_code=self.country_code,
            year=int(year),
            month=month_int,
        )
        logger.info(
            "Updated ru_cities start links: updated=%s, year=%s, month=%s",
            updated,
            year,
            f"{month_int:02d}",
        )
        return updated
