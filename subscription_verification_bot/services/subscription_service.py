from telegram.ext import ContextTypes
from telegram.error import BadRequest
from telegram import InlineKeyboardButton, InlineKeyboardMarkup
from utils.constants import UserStatus, CallbackQuery, ADMIN_LINKS
import logging

logger = logging.getLogger(__name__)


class SubscriptionService:
    """Сервис для работы с подписками"""

    def __init__(self, channel_id: int):
        self.channel_id = channel_id

    async def check_subscription(
            self,
            user_id: int,
            context: ContextTypes.DEFAULT_TYPE,
            admin_link: str | None = None
    ) -> bool:
        """Проверка подписки пользователя на канал"""
        target_channel_id = self.channel_id

        # Если есть ссылка на канал города, пробуем извлечь username
        if admin_link:
            extracted_id = self._extract_chat_id_from_link(admin_link)
            if extracted_id:
                target_channel_id = extracted_id
                logger.debug(f"Using city-specific channel: {target_channel_id} (from {admin_link})")

        try:
            logger.debug(f"Checking subscription for user {user_id} in channel {target_channel_id}")

            member = await context.bot.get_chat_member(
                chat_id=target_channel_id,
                user_id=user_id
            )

            is_subscribed = member.status in [
                UserStatus.CREATOR.value,
                UserStatus.ADMINISTRATOR.value,
                UserStatus.MEMBER.value
            ]

            logger.info(f"User {user_id} subscription status: {member.status} (subscribed={is_subscribed})")
            return is_subscribed

        except BadRequest as e:
            error_msg = str(e).lower()
            logger.error(f"BadRequest error for user {user_id} in channel {target_channel_id}: {e}")

            if "user not found" in error_msg or "not a member" in error_msg:
                logger.info(f"User {user_id} is not a member of channel {target_channel_id}")
                return False
            elif "chat not found" in error_msg:
                logger.error(
                    f"❌ Chat not found for {target_channel_id}. "
                    f"Проверь корректность ссылки/ID канала."
                )

                if target_channel_id != self.channel_id and self.channel_id:
                    logger.info("Falling back to default channel check")
                    return await self.check_subscription(user_id, context, admin_link=None)

                return False
            elif "bot was kicked" in error_msg or "bot is not" in error_msg:
                logger.error(f"❌ БОТ НЕ ИМЕЕТ ДОСТУПА К КАНАЛУ {target_channel_id}")
                return False
            else:
                logger.error(f"Unknown BadRequest: {e}")
                return False

        except Exception as e:
            logger.error(f"Unexpected error checking subscription for user {user_id}: {e}", exc_info=True)
            return False

    def _extract_chat_id_from_link(self, link: str) -> str | None:
        """Извлекает @username или ID из ссылки"""
        if not link:
            return None
        
        link = link.strip()
        
        # Если это уже ID или username
        if link.startswith("@") or link.startswith("-100") or (link.replace("-", "").isdigit()):
            return link
            
        if "t.me/" in link:
            try:
                parts = link.split("t.me/")[-1].split("/")
                username = parts[0].split("?")[0]
                if username.startswith("+"):
                    return None
                return f"@{username}"
            except Exception:
                return None
                
        return None

    @staticmethod
    def create_keyboard_not_subscribed() -> InlineKeyboardMarkup:
        """Клавиатура для неподписанных пользователей"""
        keyboard = [
            [InlineKeyboardButton(
                "🕹 Забрать материалы",
                callback_data=CallbackQuery.CHECK_SUBSCRIPTION.value
            )],
            [InlineKeyboardButton(
                "🕹 Зарегистрироваться на новую конфу",
                url=ADMIN_LINKS["conference"]
            )],
            # [InlineKeyboardButton(
            #     "🔔 Включить уведомления",
            #     callback_data=CallbackQuery.TOGGLE_NOTIFICATIONS.value
            # )]
        ]
        return InlineKeyboardMarkup(keyboard)

    @staticmethod
    def create_keyboard_subscribed(is_admin: bool = False) -> InlineKeyboardMarkup:
        """Клавиатура для подписанных пользователей"""
        keyboard = [
            [InlineKeyboardButton(
                "🕹 Забрать материалы",
                callback_data=CallbackQuery.CHECK_SUBSCRIPTION.value
            )],
            [InlineKeyboardButton(
                "🕹 Зарегистрироваться на новую конфу",
                url=ADMIN_LINKS["conference"]
             )],
            # [InlineKeyboardButton(
            #     "🔔 Включить уведомления",
            #     callback_data=CallbackQuery.TOGGLE_NOTIFICATIONS.value
            # )]
        ]

        # Добавляем кнопку рассылки для админов
        if is_admin:
            keyboard.append([InlineKeyboardButton(
                "🕹 Сделать рассылку",
                callback_data=CallbackQuery.ADMIN_SEND_BROADCAST.value
            )])

        return InlineKeyboardMarkup(keyboard)
