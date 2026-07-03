import logging
import os
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, MessageHandler, filters
from config import Config
from database.repository import UserRepository
from services.subscription_service import SubscriptionService
from services.crm_service import BitrixService, AmoCRMService
from handlers.command_handlers import (
    start_handler, help_handler, admin_handler, update_links_handler, import_ru_cities_handler,
    generate_ru_cities_csv_handler, set_city_admin_handler, city_info_handler, roll_winner, city_broadcast_handler,
    set_city_admin_link_handler
)
from handlers.callback_handlers import button_handler
from database.locations import location_db

logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=Config.LOG_LEVEL
)
logger = logging.getLogger(__name__)


async def post_init(application: Application) -> None:
    """Инициализация перед запуском"""
    await location_db.init_db()
    logger.info("📦 Locations DB initialized")


async def error_handler(update, context) -> None:
    logger.error("Unhandled exception while processing an update", exc_info=context.error)


async def broadcast_message_handler(update, context):
    """Обработчик сообщения для рассылки"""
    from utils.constants import ADMIN_USERNAMES

    # Handle city broadcast
    if context.user_data.get('waiting_for_city_broadcast'):
        if update.message.text and update.message.text == '/cancel':
            context.user_data['waiting_for_city_broadcast'] = False
            context.user_data['city_broadcast_cities'] = None
            await update.message.reply_text("❌ Рассылка отменена")
            return

        target_cities = context.user_data.get('city_broadcast_cities', [])
        user_repo = context.bot_data.get('user_repository')

        sent = 0
        failed = 0

        for city in target_cities:
            users_in_city = user_repo.get_by_city(city)
            for user in users_in_city:
                try:
                    await context.bot.copy_message(
                        chat_id=user.user_id,
                        from_chat_id=update.message.chat_id,
                        message_id=update.message.message_id
                    )
                    sent += 1
                except Exception as e:
                    logger.error(f"Failed to send message to user {user.user_id}: {e}")
                    failed += 1

        result_message = f"""
✅ <b>Рассылка по городам завершена!</b>

🏙️ Города: {", ".join(target_cities)}
📧 Отправлено: {sent}
❌ Ошибок: {failed}
        """

        await update.message.reply_text(result_message, parse_mode="HTML")
        context.user_data['waiting_for_city_broadcast'] = False
        context.user_data['city_broadcast_cities'] = None
        return

    if update.effective_user.username not in ADMIN_USERNAMES:
        return

    if not context.user_data.get('waiting_for_broadcast'):
        return

    if update.message.text and update.message.text == '/cancel':
        context.user_data['waiting_for_broadcast'] = False
        await update.message.reply_text("❌ Рассылка отменена")
        return

    # Получаем всех пользователей с включенными уведомлениями
    user_repo = context.bot_data.get('user_repository')
    all_users = user_repo.get_all()

    users_with_notifications = [u for u in all_users if u.notifications_enabled]

    if not users_with_notifications:
        await update.message.reply_text("❌ Нет пользователей с включенными уведомлениями")
        context.user_data['waiting_for_broadcast'] = False
        return

    # Отправляем рассылку
    sent = 0
    failed = 0

    for user in users_with_notifications:
        try:
            await context.bot.copy_message(
                chat_id=user.user_id,
                from_chat_id=update.message.chat_id,
                message_id=update.message.message_id
            )
            sent += 1
        except Exception as e:
            logger.error(f"Failed to send message to user {user.user_id}: {e}")
            failed += 1

    result_message = f"""
✅ <b>Рассылка завершена!</b>

📧 Отправлено: {sent}
❌ Ошибок: {failed}
    """

    await update.message.reply_text(result_message, parse_mode="HTML")
    context.user_data['waiting_for_broadcast'] = False


def setup_handlers(application: Application, user_repo: UserRepository, sub_service: SubscriptionService,
                   bitrix_service=None, amocrm_service=None):
    """Регистрация обработчиков"""
    application.add_handler(
        CommandHandler("start", lambda u, c: start_handler(
            u, c, user_repo, sub_service, bitrix_service, amocrm_service
        ))
    )
    application.add_handler(
        CommandHandler("help", help_handler)
    )
    application.add_handler(
        CommandHandler("admin", lambda u, c: admin_handler(u, c, user_repo))
    )

    application.add_handler(
        CommandHandler("update_links", update_links_handler)
    )

    application.add_handler(
        CommandHandler("import_ru_cities", import_ru_cities_handler)
    )

    application.add_handler(
        CommandHandler("generate_ru_cities_csv", generate_ru_cities_csv_handler)
    )
    application.add_handler(
        CommandHandler("setcityadmin", lambda u, c: set_city_admin_handler(u, c))
    )
    application.add_handler(
        CommandHandler("setcitylink", lambda u, c: set_city_admin_link_handler(u, c))
    )
    application.add_handler(
        CommandHandler("cityinfo", lambda u, c: city_info_handler(u, c))
    )
    application.add_handler(
        CommandHandler("roll_winner", lambda u, c: roll_winner(u, c))
    )
    application.add_handler(
        CommandHandler("broadcast", lambda u, c: city_broadcast_handler(u, c))
    )
    # Обработчик рассылки
    application.add_handler(
        MessageHandler(filters.ALL, broadcast_message_handler)
    )

    application.add_handler(
        CallbackQueryHandler(lambda u, c: button_handler(
            u, c, user_repo, sub_service, bitrix_service, amocrm_service
        ))
    )


def main():
    """Основная функция запуска бота"""

    os.makedirs("data", exist_ok=True)
    os.makedirs("files", exist_ok=True)

    Config.validate()
    logger.info("✅ Конфигурация валидна")

    user_repo = UserRepository(Config.DATABASE_PATH)
    sub_service = SubscriptionService(Config.CHANNEL_ID)

    bitrix_service = None
    amocrm_service = None

    if Config.BITRIX_ENABLED:
        bitrix_service = BitrixService(Config.BITRIX_WEBHOOK)
        logger.info("✅ Bitrix24 сервис инициализирован")

    if Config.AMOCRM_ENABLED:
        amocrm_service = AmoCRMService(Config.AMOCRM_API_URL, Config.AMOCRM_API_TOKEN)
        logger.info("✅ AmoCRM сервис инициализирован")

    application = Application.builder().token(Config.BOT_TOKEN).post_init(post_init).build()

    application.add_error_handler(error_handler)

    application.bot_data['user_repository'] = user_repo
    application.bot_data['subscription_service'] = sub_service
    application.bot_data['bitrix_service'] = bitrix_service
    application.bot_data['amocrm_service'] = amocrm_service
    application.bot_data['channel_username'] = Config.CHANNEL_USERNAME
    application.bot_data['channel_id'] = Config.CHANNEL_ID

    setup_handlers(application, user_repo, sub_service, bitrix_service, amocrm_service)
    logger.info("🚀 Бот запущен...")
    application.run_polling(allowed_updates=None)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        logger.info("⛔ Бот остановлен пользователем")
    except Exception as e:
        logger.error(f"❌ Критическая ошибка: {e}", exc_info=True)
