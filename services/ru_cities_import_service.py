import logging
from dataclasses import dataclass

from database.locations import location_db


logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class RuCitiesImportService:
    async def import_from_csv(self, csv_path: str) -> int:
        await location_db.init_db()
        inserted = await location_db.import_ru_cities_from_csv(csv_path)
        logger.info("Imported ru_cities from csv: path=%s inserted=%s", csv_path, inserted)
        return inserted
