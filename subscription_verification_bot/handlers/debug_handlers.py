from telegram import Update
from telegram.ext import ContextTypes
import logging
from config import Config

logger = logging.getLogger(__name__)


async def get_channel_id_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Получить ID канала - запусти эту команду В КАНАЛЕ"""

    if update.effective_user.id != Config.ADMIN_ID:
        await update.message.reply_text("❌ Доступ запрещен")
        return

    # Получаем информацию о чате где отправлена команда
    chat = update.effective_chat

    info_text = f"""
📌 <b>Информация о чате/канале:</b>

<b>ID:</b> <code>{chat.id}</code>
<b>Type:</b> {chat.type}
<b>Title:</b> {chat.title}
<b>Username:</b> @{chat.username or 'N/A'}

<b>Скопируй эту строку в .env:</b>
<code>CHANNEL_ID={chat.id}</code>

<b>Если это публичный канал, используй:</b>
<code>CHANNEL_USERNAME={chat.username}</code>
    """

    await update.message.reply_text(info_text, parse_mode="HTML")
    logger.info(f"Channel info sent: ID={chat.id}, Username={chat.username}")
