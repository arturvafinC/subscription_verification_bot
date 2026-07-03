import aiohttp
import logging
from typing import Dict, Any, Optional
from datetime import datetime

logger = logging.getLogger(__name__)


class BitrixService:
    """Сервис для работы с Bitrix24"""

    def __init__(self, webhook_url: str):
        self.webhook_url = webhook_url

    async def add_contact(self, user_data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        Добавить контакт в Bitrix24

        Args:
            user_data: {
                'user_id': int,
                'first_name': str,
                'last_name': str,
                'username': str,
                'phone': str (optional),
                'is_subscribed': bool,
                'notifications_enabled': bool
            }
        """
        try:
            payload = {
                "fields": {
                    "NAME": user_data.get('first_name', ''),
                    "LAST_NAME": user_data.get('last_name', ''),
                    "PHONE": [{"VALUE": user_data.get('phone', '')}],
                    "EMAIL": [{"VALUE": user_data.get('username', '')}],
                    "COMMENTS": f"Telegram ID: {user_data['user_id']}\n"
                                f"Подписан: {'Да' if user_data.get('is_subscribed') else 'Нет'}\n"
                                f"Уведомления: {'Да' if user_data.get('notifications_enabled') else 'Нет'}",
                    "SOURCE": [
                        {
                            "TYPE": "TELEGRAM",
                            "VALUE": str(user_data['user_id'])
                        }
                    ]
                }
            }

            async with aiohttp.ClientSession() as session:
                async with session.post(
                        f"{self.webhook_url}crm.contact.add",
                        json=payload,
                        timeout=aiohttp.ClientTimeout(total=10)
                ) as resp:
                    result = await resp.json()

                    if result.get('result'):
                        contact_id = result['result']
                        logger.info(f"✅ Контакт добавлен в Bitrix24: ID={contact_id}, User={user_data['user_id']}")
                        return {'contact_id': contact_id, 'status': 'created'}
                    else:
                        logger.error(f"❌ Ошибка Bitrix24: {result.get('errors', 'Unknown error')}")
                        return None

        except Exception as e:
            logger.error(f"Ошибка при добавлении контакта в Bitrix24: {e}")
            return None

    async def update_contact(self, bitrix_id: int, user_data: Dict[str, Any]) -> bool:
        """Обновить контакт в Bitrix24"""
        try:
            payload = {
                "id": bitrix_id,
                "fields": {
                    "COMMENTS": f"Updated: {datetime.now().isoformat()}\n"
                                f"Подписан: {'Да' if user_data.get('is_subscribed') else 'Нет'}\n"
                                f"Уведомления: {'Да' if user_data.get('notifications_enabled') else 'Нет'}"
                }
            }

            async with aiohttp.ClientSession() as session:
                async with session.post(
                        f"{self.webhook_url}crm.contact.update",
                        json=payload,
                        timeout=aiohttp.ClientTimeout(total=10)
                ) as resp:
                    result = await resp.json()

                    if result.get('result'):
                        logger.info(f"✅ Контакт обновлен в Bitrix24: ID={bitrix_id}")
                        return True
                    else:
                        logger.error(f"❌ Ошибка обновления Bitrix24: {result.get('errors')}")
                        return False

        except Exception as e:
            logger.error(f"Ошибка при обновлении контакта в Bitrix24: {e}")
            return False


class AmoCRMService:
    """Сервис для работы с AmoCRM"""

    def __init__(self, api_url: str, api_token: str):
        self.api_url = api_url
        self.api_token = api_token
        self.headers = {
            "Authorization": f"Bearer {api_token}",
            "Content-Type": "application/json"
        }

    async def add_contact(self, user_data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        Добавить контакт в AmoCRM

        Args:
            user_data: {
                'user_id': int,
                'first_name': str,
                'last_name': str,
                'username': str,
                'is_subscribed': bool,
                'notifications_enabled': bool
            }
        """
        try:
            contact_name = f"{user_data.get('first_name', '')} {user_data.get('last_name', '')}".strip()

            payload = {
                "add": [
                    {
                        "name": contact_name,
                        "custom_fields": [
                            {
                                "id": 1234567,  # Telegram ID
                                "values": [
                                    {
                                        "value": str(user_data['user_id'])
                                    }
                                ]
                            },
                            {
                                "id": 1234568,  # Telegram Username
                                "values": [
                                    {
                                        "value": user_data.get('username', '')
                                    }
                                ]
                            },
                            {
                                "id": 1234569,  # Подписан на канал
                                "values": [
                                    {
                                        "value": "Да" if user_data.get('is_subscribed') else "Нет"
                                    }
                                ]
                            },
                            {
                                "id": 1234570,  # Уведомления включены
                                "values": [
                                    {
                                        "value": "Да" if user_data.get('notifications_enabled') else "Нет"
                                    }
                                ]
                            }
                        ]
                    }
                ]
            }

            async with aiohttp.ClientSession() as session:
                async with session.post(
                        f"{self.api_url}contacts",
                        json=payload,
                        headers=self.headers,
                        timeout=aiohttp.ClientTimeout(total=10)
                ) as resp:
                    result = await resp.json()

                    if resp.status == 200 and result.get('_embedded', {}).get('contacts'):
                        contact_id = result['_embedded']['contacts'][0]['id']
                        logger.info(f"✅ Контакт добавлен в AmoCRM: ID={contact_id}, User={user_data['user_id']}")
                        return {'contact_id': contact_id, 'status': 'created'}
                    else:
                        logger.error(f"❌ Ошибка AmoCRM: {result}")
                        return None

        except Exception as e:
            logger.error(f"Ошибка при добавлении контакта в AmoCRM: {e}")
            return None

    async def update_contact(self, amocrm_id: int, user_data: Dict[str, Any]) -> bool:
        """Обновить контакт в AmoCRM"""
        try:
            payload = {
                "update": [
                    {
                        "id": amocrm_id,
                        "custom_fields": [
                            {
                                "id": 1234569,  # Подписан на канал
                                "values": [
                                    {
                                        "value": "Да" if user_data.get('is_subscribed') else "Нет"
                                    }
                                ]
                            },
                            {
                                "id": 1234570,  # Уведомления
                                "values": [
                                    {
                                        "value": "Да" if user_data.get('notifications_enabled') else "Нет"
                                    }
                                ]
                            }
                        ]
                    }
                ]
            }

            async with aiohttp.ClientSession() as session:
                async with session.patch(
                        f"{self.api_url}contacts",
                        json=payload,
                        headers=self.headers,
                        timeout=aiohttp.ClientTimeout(total=10)
                ) as resp:
                    if resp.status == 200:
                        logger.info(f"✅ Контакт обновлен в AmoCRM: ID={amocrm_id}")
                        return True
                    else:
                        logger.error(f"❌ Ошибка обновления AmoCRM: {await resp.text()}")
                        return False

        except Exception as e:
            logger.error(f"Ошибка при обновлении контакта в AmoCRM: {e}")
            return False
