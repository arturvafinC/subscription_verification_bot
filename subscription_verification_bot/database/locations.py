import aiosqlite
import csv
import os
from datetime import datetime
from typing import Optional, Dict, Tuple
from telegram import Update
from telegram.ext import ContextTypes
import logging

logger = logging.getLogger(__name__)


class LocationDatabase:
    """База данных локаций с официальными кодами городов"""

    def __init__(self, db_path: str | None = None):
        if db_path:
            self.db_path = db_path
            return

        env_path = os.getenv("LOCATIONS_DB_PATH")
        if env_path:
            self.db_path = env_path
        elif os.path.exists("./data/locations.db"):
            self.db_path = "./data/locations.db"
        elif os.path.exists("locations.db"):
            self.db_path = "locations.db"
        else:
            self.db_path = "./data/locations.db"

    async def init_db(self):
        """Инициализация таблиц с официальными кодами"""
        db_dir = os.path.dirname(self.db_path)
        if db_dir:
            os.makedirs(db_dir, exist_ok=True)
        async with aiosqlite.connect(self.db_path) as db:
            # Таблица стран
            await db.execute("""
                CREATE TABLE IF NOT EXISTS countries (
                    code TEXT PRIMARY KEY,
                    name TEXT NOT NULL
                )
            """)

            # Таблица городов с официальными кодами
            await db.execute("""
                CREATE TABLE IF NOT EXISTS cities (
                    code TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    country_code TEXT,
                    FOREIGN KEY (country_code) REFERENCES countries (code)
                )
            """)

            await db.execute("""
                CREATE TABLE IF NOT EXISTS ru_regions (
                    code TEXT PRIMARY KEY,
                    name TEXT NOT NULL
                )
            """)

            await db.execute("""
                CREATE TABLE IF NOT EXISTS ru_cities (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    region_code TEXT NOT NULL,
                    city_code TEXT,
                    phone_city_code TEXT NOT NULL,
                    phone_country_code TEXT NOT NULL DEFAULT '7',
                    start_payload TEXT,
                    start_link TEXT,
                    admin TEXT,
                    admin_link TEXT,
                    FOREIGN KEY (region_code) REFERENCES ru_regions (code),
                    UNIQUE (name, region_code),
                    UNIQUE (city_code, region_code)
                )
            """)
            
            # Add admin column if it doesn't exist
            try:
                await db.execute("""
                    ALTER TABLE ru_cities ADD COLUMN admin TEXT
                """)
            except aiosqlite.OperationalError:
                # Column already exists, ignore
                pass

            # Add admin_link column if it doesn't exist
            try:
                await db.execute("""
                    ALTER TABLE ru_cities ADD COLUMN admin_link TEXT
                """)
            except aiosqlite.OperationalError:
                # Column already exists, ignore
                pass

            ru_cities_columns = {
                row[1] for row in await db.execute_fetchall("PRAGMA table_info(ru_cities)")
            }
            if 'city_code' not in ru_cities_columns:
                await db.execute("ALTER TABLE ru_cities ADD COLUMN city_code TEXT")
            if 'start_payload' not in ru_cities_columns:
                await db.execute("ALTER TABLE ru_cities ADD COLUMN start_payload TEXT")
            if 'start_link' not in ru_cities_columns:
                await db.execute("ALTER TABLE ru_cities ADD COLUMN start_link TEXT")

            # Заполняем справочники официальными кодами
            await self._populate_countries(db)
            await self._populate_cities(db)
            await self._populate_ru_regions(db)
            await db.commit()

    async def _populate_ru_regions(self, db):
        ru_regions = [
            ("01", "Республика Адыгея"),
            ("02", "Республика Башкортостан"),
            ("03", "Республика Бурятия"),
            ("04", "Республика Алтай"),
            ("05", "Республика Дагестан"),
            ("06", "Республика Ингушетия"),
            ("07", "Кабардино-Балкарская Республика"),
            ("08", "Республика Калмыкия"),
            ("09", "Карачаево-Черкесская Республика"),
            ("10", "Республика Карелия"),
            ("11", "Республика Коми"),
            ("12", "Республика Марий Эл"),
            ("13", "Республика Мордовия"),
            ("14", "Республика Саха (Якутия)"),
            ("15", "Республика Северная Осетия — Алания"),
            ("16", "Республика Татарстан"),
            ("17", "Республика Тыва"),
            ("18", "Удмуртская Республика"),
            ("19", "Республика Хакасия"),
            ("20", "Чеченская Республика"),
            ("21", "Чувашская Республика"),
            ("22", "Алтайский край"),
            ("23", "Краснодарский край"),
            ("24", "Красноярский край"),
            ("25", "Приморский край"),
            ("26", "Ставропольский край"),
            ("27", "Хабаровский край"),
            ("28", "Амурская область"),
            ("29", "Архангельская область"),
            ("30", "Астраханская область"),
            ("31", "Белгородская область"),
            ("32", "Брянская область"),
            ("33", "Владимирская область"),
            ("34", "Волгоградская область"),
            ("35", "Вологодская область"),
            ("36", "Воронежская область"),
            ("37", "Ивановская область"),
            ("38", "Иркутская область"),
            ("39", "Калининградская область"),
            ("40", "Калужская область"),
            ("41", "Камчатский край"),
            ("42", "Кемеровская область"),
            ("43", "Кировская область"),
            ("44", "Костромская область"),
            ("45", "Курганская область"),
            ("46", "Курская область"),
            ("47", "Ленинградская область"),
            ("48", "Липецкая область"),
            ("49", "Магаданская область"),
            ("50", "Московская область"),
            ("51", "Мурманская область"),
            ("52", "Нижегородская область"),
            ("53", "Новгородская область"),
            ("54", "Новосибирская область"),
            ("55", "Омская область"),
            ("56", "Оренбургская область"),
            ("57", "Орловская область"),
            ("58", "Пензенская область"),
            ("59", "Пермский край"),
            ("60", "Псковская область"),
            ("61", "Ростовская область"),
            ("62", "Рязанская область"),
            ("63", "Самарская область"),
            ("64", "Саратовская область"),
            ("65", "Сахалинская область"),
            ("66", "Свердловская область"),
            ("67", "Смоленская область"),
            ("68", "Тамбовская область"),
            ("69", "Тверская область"),
            ("70", "Томская область"),
            ("71", "Тульская область"),
            ("72", "Тюменская область"),
            ("73", "Ульяновская область"),
            ("74", "Челябинская область"),
            ("75", "Забайкальский край"),
            ("76", "Ярославская область"),
            ("77", "Москва"),
            ("78", "Санкт-Петербург"),
            ("79", "Еврейская автономная область"),
            ("83", "Ненецкий автономный округ"),
            ("86", "Ханты-Мансийский автономный округ — Югра"),
            ("87", "Чукотский автономный округ"),
            ("89", "Ямало-Ненецкий автономный округ"),
            ("92", "Севастополь"),
            ("94", "Территории, находящиеся за пределами РФ"),
        ]
        await db.executemany(
            "INSERT OR IGNORE INTO ru_regions (code, name) VALUES (?, ?)",
            ru_regions
        )

    async def import_ru_cities_from_csv(self, csv_path: str) -> int:
        inserted = 0
        async with aiosqlite.connect(self.db_path) as db:
            with open(csv_path, newline='', encoding='utf-8') as f:
                reader = csv.DictReader(f)
                rows = []
                for row in reader:
                    name = (row.get('name') or row.get('city') or '').strip()
                    region_code = (row.get('region_code') or '').strip()
                    city_code = (row.get('city_code') or row.get('code') or '').strip() or None
                    phone_city_code = (row.get('phone_city_code') or row.get('city_phone_code') or '').strip()
                    phone_country_code = (row.get('phone_country_code') or '7').strip()
                    if not name or not region_code or not phone_city_code:
                        continue
                    rows.append((name, region_code, city_code, phone_city_code, phone_country_code))

            if rows:
                cursor = await db.executemany(
                    """
                    INSERT INTO ru_cities (name, region_code, city_code, phone_city_code, phone_country_code)
                    VALUES (?, ?, ?, ?, ?)
                    ON CONFLICT(name, region_code) DO UPDATE SET
                        city_code = excluded.city_code,
                        phone_city_code = excluded.phone_city_code,
                        phone_country_code = excluded.phone_country_code
                    """,
                    rows
                )
                inserted = cursor.rowcount if cursor.rowcount is not None else 0
            await db.commit()
        return inserted

    @staticmethod
    def build_ru_payload(country_code: str, region_code: str, phone_city_code: str, year: int, month: int) -> str:
        return f"{country_code}-{region_code}-{phone_city_code}-{int(year) % 10}-{int(month):02d}"

    @staticmethod
    def build_start_link(bot_username: str, payload: str) -> str:
        return f"https://t.me/{bot_username.lstrip('@')}?start={payload}"

    @staticmethod
    def _year_from_last_digit(year_last_digit: str) -> int:
        digit = int(year_last_digit)
        current_year = datetime.now().year
        base = (current_year // 10) * 10 + digit
        if base > current_year + 1:
            base -= 10
        return base

    async def update_ru_city_links(
            self,
            bot_username: str,
            country_code: str,
            year: int,
            month: int
    ) -> int:
        updated = 0
        async with aiosqlite.connect(self.db_path) as db:
            rows = await db.execute_fetchall(
                """
                SELECT id, region_code, phone_city_code
                FROM ru_cities
                WHERE phone_city_code IS NOT NULL AND TRIM(phone_city_code) != ''
                """
            )
            updates = []
            for city_id, region_code, phone_city_code in rows:
                payload = self.build_ru_payload(country_code, region_code, phone_city_code, year, month)
                link = self.build_start_link(bot_username, payload)
                updates.append((payload, link, city_id))
            if updates:
                await db.executemany(
                    "UPDATE ru_cities SET start_payload = ?, start_link = ? WHERE id = ?",
                    updates
                )
                updated = len(updates)
            await db.commit()
        return updated

    async def _populate_countries(self, db):
        """Заполнение стран"""
        countries = [
            ("01", "Россия"),
            ("02", "Беларусь"),
            ("03", "Казахстан"),
            ("04", "Украина"),
            ("05", "США"),
            ("06", "Германия"),
            ("07", "Франция"),
            ("08", "Великобритания"),
            ("09", "Испания"),
            ("10", "Япония"),
        ]
        await db.executemany(
            "INSERT OR IGNORE INTO countries (code, name) VALUES (?, ?)",
            countries
        )

    async def _populate_cities(self, db):
        """Заполнение городов с официальными кодами"""
        cities = [
            # Россия (коды ОКТМО/ГАРТ)
            ("77", "Москва", "01"),
            ("78", "Санкт-Петербург", "01"),
            ("01", "Новосибирск", "01"),
            ("04", "Екатеринбург", "01"),
            ("16", "Казань", "01"),
            ("37", "Челябинск", "01"),
            ("44", "Омск", "01"),
            ("50", "Самара", "01"),
            ("66", "Ростов-на-Дону", "01"),
            ("73", "Уфа", "01"),

            # Германия
            ("90", "Берлин", "06"),
            ("91", "Мюнхен", "06"),
            ("92", "Франкфурт", "06"),
            ("93", "Гамбург", "06"),

            # США
            ("94", "Нью-Йорк", "05"),
            ("95", "Лос-Анджелес", "05"),
            ("96", "Чикаго", "05"),

            # Другие
            ("97", "Токио", "10"),
            ("98", "Париж", "07"),
            ("99", "Лондон", "08"),
        ]
        await db.executemany(
            "INSERT OR IGNORE INTO cities (code, name, country_code) VALUES (?, ?, ?)",
            cities
        )

    async def encode(self, country_code: str, city_code: str, year: str, conf_num: str) -> str:
        """Кодирует в формат: страна-город-год-номер"""
        # Проверяем существование кодов
        async with aiosqlite.connect(self.db_path) as db:
            country = await db.execute_fetchall(
                "SELECT name FROM countries WHERE code = ?", (country_code,)
            )
            city = await db.execute_fetchall(
                "SELECT name FROM cities WHERE code = ? AND country_code = ?",
                (city_code, country_code)
            )

            if not country or not city:
                raise ValueError("Некорректные коды страны/города")

        return f"{country_code}-{city_code}-{year}-{conf_num}"

    async def decode(self, code: str) -> Optional[Dict[str, str]]:
        """Декодирует код и возвращает данные из БД"""
        try:
            parts = code.split("-")
            if len(parts) == 4:
                country_code, city_code, year_short, conf_num = parts

                async with aiosqlite.connect(self.db_path) as db:
                    # Получаем данные из таблиц
                    country_row = await db.execute_fetchall(
                        "SELECT name FROM countries WHERE code = ?", (country_code,)
                    )
                    city_row = await db.execute_fetchall(
                        "SELECT name FROM cities WHERE code = ? AND country_code = ?",
                        (city_code, country_code)
                    )

                    if not country_row or not city_row:
                        return None

                    full_year = "20" + year_short

                    return {
                        "country": country_row[0][0],
                        "city": city_row[0][0],
                        "year": full_year,
                        "conference_number": conf_num,
                        "country_code": country_code,
                        "city_code": city_code
                    }

            if len(parts) == 5:
                country_code, region_code, phone_city_code, year_last_digit, month = parts
                year_full = self._year_from_last_digit(year_last_digit)
                month_int = int(month)
                if month_int < 1 or month_int > 12:
                    return None

                async with aiosqlite.connect(self.db_path) as db:
                    country_row = await db.execute_fetchall(
                        "SELECT name FROM countries WHERE code = ?", (country_code,)
                    )
                    if not country_row:
                        return None

                    city_row = await db.execute_fetchall(
                        """
                        SELECT name, phone_city_code, phone_country_code, admin_link
                        FROM ru_cities
                        WHERE region_code = ? AND phone_city_code = ?
                        """,
                        (region_code, phone_city_code)
                    )
                    if not city_row:
                        return None

                    return {
                        "country": country_row[0][0],
                        "city": city_row[0][0],
                        "year": str(year_full),
                        "month": f"{month_int:02d}",
                        "conference_number": f"{month_int:02d}",
                        "country_code": country_code,
                        "city_code": None,
                        "ru_region_code": region_code,
                        "phone_city_code": city_row[0][1],
                        "phone_country_code": city_row[0][2],
                        "admin_link": city_row[0][3],
                    }

            return None
        except Exception:
            return None

    async def set_city_admin(self, city_name: str, region_code: str, admin_username: str) -> bool:
        """Set admin for a specific city"""
        try:
            async with aiosqlite.connect(self.db_path) as db:
                await db.execute(
                    "UPDATE ru_cities SET admin = ? WHERE name = ? AND region_code = ?",
                    (admin_username, city_name, region_code)
                )
                await db.commit()
                return True
        except Exception as e:
            logger.error(f"Error setting city admin: {e}")
            return False

    async def set_city_admin_link(self, city_name: str, region_code: str, admin_link: str) -> bool:
        """Set admin link for a specific city"""
        try:
            async with aiosqlite.connect(self.db_path) as db:
                await db.execute(
                    "UPDATE ru_cities SET admin_link = ? WHERE name = ? AND region_code = ?",
                    (admin_link, city_name, region_code)
                )
                await db.commit()
                return True
        except Exception as e:
            logger.error(f"Error setting city admin link: {e}")
            return False

    async def get_admin_cities(self, username: str) -> list[str]:
        """Get list of cities administered by username"""
        try:
            async with aiosqlite.connect(self.db_path) as db:
                username = username.lstrip('@')
                cursor = await db.execute(
                    "SELECT name FROM ru_cities WHERE admin = ?",
                    (username,)
                )
                rows = await cursor.fetchall()
                return [row[0] for row in rows]
        except Exception as e:
            logger.error(f"Error getting admin cities: {e}")
            return []

    async def get_admin_link(self, region_code: str, phone_city_code: str) -> Optional[str]:
        """Get admin link by region and city codes"""
        try:
            async with aiosqlite.connect(self.db_path) as db:
                cursor = await db.execute(
                    "SELECT admin_link FROM ru_cities WHERE region_code = ? AND phone_city_code = ?",
                    (region_code, phone_city_code)
                )
                row = await cursor.fetchone()
                if row:
                    return row[0]
                return None
        except Exception as e:
            logger.error(f"Error getting admin link: {e}")
            return None

    async def get_city_info(self, city_name: str) -> Optional[dict]:
        """Get detailed information about a city by name"""
        try:
            async with aiosqlite.connect(self.db_path) as db:
                cursor = await db.execute(
                    """SELECT 
                        c.name,
                        c.region_code,
                        c.phone_city_code,
                        c.phone_country_code,
                        c.start_link,
                        c.admin,
                        c.admin_link,
                        r.name as region_name
                    FROM ru_cities c
                    LEFT JOIN ru_regions r ON c.region_code = r.code
                    WHERE c.name = ?""",
                    (city_name,)
                )
                rows = await cursor.fetchall()

                if not rows:
                    return None

                # If multiple cities with same name, return the first one
                # You might want to handle multiple matches differently
                row = rows[0]
                return {
                    'name': row[0],
                    'region_code': row[1],
                    'phone_city_code': row[2],
                    'phone_country_code': row[3],
                    'start_link': row[4],
                    'admin': row[5],
                    'admin_link': row[6],
                    'region_name': row[7] or f"Регион {row[1]}"
                }
        except Exception as e:
            logger.error(f"Error getting city info: {e}")
            return None

# Глобальный экземпляр БД
location_db = LocationDatabase()


async def start_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик /start с SQLite"""
    if not context.user_data.get('db_initialized', False):
        await location_db.init_db()
        context.user_data['db_initialized'] = True

    if context.args:
        code = context.args[0]
        location = await location_db.decode(code)

        if location:
            context.user_data.update(location)

            await update.message.reply_text(
                f"✅ Регистрация подтверждена!\n\n"
                f"📍 {location['city']}, {location['country']}\n"
                f"📅 {location['year']}г.\n"
                f"🔢 Конференция #{location['conference_number']}\n"
                f"🆔 Код: {code}"
            )
        else:
            await update.message.reply_text("❌ Неверный код конференции")
    else:
        await update.message.reply_text("👋 Привет! Используйте специальную ссылку для регистрации")




# Пример использования
def generate_links():
    """Генерация ссылок для конференций"""
    links = {
        "Москва-2025-12": f"https://t.me/subscription_ver_tg_bot?start=01-77-25-12",
    }
    return links
