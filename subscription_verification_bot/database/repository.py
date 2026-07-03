import sqlite3
import os
from typing import Optional, List
from datetime import datetime
from database.models import User
import logging

logger = logging.getLogger(__name__)


class UserRepository:
    """Репозиторий для работы с пользователями"""

    def __init__(self, db_path: str):
        self.db_path = db_path
        self._ensure_db_dir()
        self._init_db()

    def _init_db(self) -> None:
        """Инициализация таблицы пользователей"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                conn.execute('''
                    CREATE TABLE IF NOT EXISTS users (
                        user_id INTEGER PRIMARY KEY,
                        first_name TEXT NOT NULL,
                        last_name TEXT,
                        username TEXT UNIQUE,
                        language_code TEXT,
                        region TEXT NOT NULL,
                        location_code TEXT,
                        country TEXT,
                        city TEXT,
                        country_code TEXT,
                        city_code TEXT,
                        ru_region_code TEXT,
                        phone_city_code TEXT,
                        phone_country_code TEXT,
                        is_bot BOOLEAN NOT NULL DEFAULT 0,
                        is_premium BOOLEAN,
                        is_subscribed BOOLEAN DEFAULT 0,
                        notifications_enabled BOOLEAN DEFAULT 0,
                        bitrix_id TEXT,
                        amocrm_id TEXT,
                        added_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        last_checked TIMESTAMP
                    )
                ''')
            with sqlite3.connect(self.db_path) as conn:
                conn.execute('''
                        CREATE TABLE IF NOT EXISTS event_participants (
                            id INTEGER PRIMARY KEY AUTOINCREMENT,
                            user_id INTEGER NOT NULL,
                            event_payload TEXT NOT NULL,  -- Ваш параметр: 01-77-49576-5-12
                            checkin_number INTEGER NOT NULL, -- Порядковый номер (1, 2, 3...)
                            registered_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                            is_winner BOOLEAN DEFAULT 0,
                            FOREIGN KEY(user_id) REFERENCES users(user_id),
                            UNIQUE(user_id, event_payload) -- Защита от двойной регистрации на один ивент
                        )
                    ''')
                # Мягкая миграция для уже существующих БД
                existing_columns = {
                    row[1] for row in conn.execute("PRAGMA table_info(users)").fetchall()
                }
                if 'region' not in existing_columns:
                    conn.execute("ALTER TABLE users ADD COLUMN region TEXT NOT NULL DEFAULT ''")
                if 'location_code' not in existing_columns:
                    conn.execute('ALTER TABLE users ADD COLUMN location_code TEXT')
                if 'country' not in existing_columns:
                    conn.execute('ALTER TABLE users ADD COLUMN country TEXT')
                if 'city' not in existing_columns:
                    conn.execute('ALTER TABLE users ADD COLUMN city TEXT')
                if 'country_code' not in existing_columns:
                    conn.execute('ALTER TABLE users ADD COLUMN country_code TEXT')
                if 'city_code' not in existing_columns:
                    conn.execute('ALTER TABLE users ADD COLUMN city_code TEXT')
                if 'ru_region_code' not in existing_columns:
                    conn.execute('ALTER TABLE users ADD COLUMN ru_region_code TEXT')
                if 'phone_city_code' not in existing_columns:
                    conn.execute('ALTER TABLE users ADD COLUMN phone_city_code TEXT')
                if 'phone_country_code' not in existing_columns:
                    conn.execute('ALTER TABLE users ADD COLUMN phone_country_code TEXT')
                conn.commit()
            logger.info(f"✅ База данных инициализирована: {self.db_path}")
        except sqlite3.Error as e:
            logger.error(f"❌ Ошибка при инициализации БД: {e}")
            raise

    def _ensure_db_dir(self) -> None:
        """Создание папки для БД если её нет"""
        db_dir = os.path.dirname(self.db_path)
        if db_dir and not os.path.exists(db_dir):
            os.makedirs(db_dir, exist_ok=True)
            logger.info(f"✅ Создана папка: {db_dir}")

    def save(self, user: User) -> None:
        """Сохранение или обновление пользователя"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                conn.execute('''
                    INSERT OR REPLACE INTO users 
                    (user_id, first_name, last_name, username, language_code, 
                     region, location_code, country, city, country_code, city_code,
                     ru_region_code, phone_city_code, phone_country_code,
                     is_bot, is_premium, is_subscribed,
                     notifications_enabled, bitrix_id, amocrm_id, last_checked)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    user.user_id, user.first_name, user.last_name, user.username,
                    user.language_code,
                    user.region,
                    user.location_code,
                    user.country,
                    user.city,
                    user.country_code,
                    user.city_code,
                    user.ru_region_code,
                    user.phone_city_code,
                    user.phone_country_code,
                    user.is_bot,
                    user.is_premium,
                    user.is_subscribed,
                    user.notifications_enabled,
                    user.bitrix_id,
                    user.amocrm_id,
                    datetime.now()
                ))
                conn.commit()
            logger.debug(f"User {user.user_id} saved to DB")
        except sqlite3.Error as e:
            logger.error(f"Error saving user {user.user_id}: {e}")

    def get_by_id(self, user_id: int) -> Optional[User]:
        """Получение пользователя по ID"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                conn.row_factory = sqlite3.Row
                cursor = conn.execute(
                    'SELECT * FROM users WHERE user_id = ?',
                    (user_id,)
                )
                row = cursor.fetchone()
                return self._row_to_user(row) if row else None
        except sqlite3.Error as e:
            logger.error(f"Error fetching user {user_id}: {e}")
            return None

    def get_all(self) -> List[User]:
        """Получение всех пользователей"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                conn.row_factory = sqlite3.Row
                cursor = conn.execute('SELECT * FROM users')
                return [self._row_to_user(row) for row in cursor.fetchall()]
        except sqlite3.Error as e:
            logger.error(f"Error fetching all users: {e}")
            return []

    def get_by_city(self, city: str) -> List[User]:
        """Получение пользователей по городу"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                conn.row_factory = sqlite3.Row
                cursor = conn.execute('SELECT * FROM users WHERE city = ?', (city,))
                return [self._row_to_user(row) for row in cursor.fetchall()]
        except sqlite3.Error as e:
            logger.error(f"Error fetching users by city {city}: {e}")
            return []

    def count(self) -> int:
        """Количество пользователей"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.execute('SELECT COUNT(*) FROM users')
                return cursor.fetchone()[0]
        except sqlite3.Error as e:
            logger.error(f"Error counting users: {e}")
            return 0

    @staticmethod
    def _row_to_user(row: sqlite3.Row) -> User:
        """Преобразование строки БД в объект User"""
        return User(
            user_id=row['user_id'],
            first_name=row['first_name'],
            last_name=row['last_name'],
            username=row['username'],
            language_code=row['language_code'],
            region=row['region'] if 'region' in row.keys() else "",
            is_bot=bool(row['is_bot']),
            is_premium=bool(row['is_premium']) if row['is_premium'] is not None else None,
            is_subscribed=bool(row['is_subscribed']),
            notifications_enabled=bool(row['notifications_enabled']),
            location_code=row['location_code'] if 'location_code' in row.keys() else None,
            country=row['country'] if 'country' in row.keys() else None,
            city=row['city'] if 'city' in row.keys() else None,
            country_code=row['country_code'] if 'country_code' in row.keys() else None,
            city_code=row['city_code'] if 'city_code' in row.keys() else None,
            ru_region_code=row['ru_region_code'] if 'ru_region_code' in row.keys() else None,
            phone_city_code=row['phone_city_code'] if 'phone_city_code' in row.keys() else None,
            phone_country_code=row['phone_country_code'] if 'phone_country_code' in row.keys() else None,
            bitrix_id=row['bitrix_id'] if 'bitrix_id' in row.keys() else None,
            amocrm_id=row['amocrm_id'] if 'amocrm_id' in row.keys() else None,
            added_date=datetime.fromisoformat(row['added_date']) if row['added_date'] else None,
            last_checked=datetime.fromisoformat(row['last_checked']) if row['last_checked'] else None
        )
