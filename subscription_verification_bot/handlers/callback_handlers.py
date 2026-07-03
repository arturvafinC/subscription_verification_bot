from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes
from telegram.error import BadRequest

from config import Config
from utils.constants import MessageText, CallbackQuery, ADMIN_USERNAMES, ADMIN_LINKS
from database.locations import location_db
import logging

logger = logging.getLogger(__name__)


async def button_handler(
        update: Update,
        context: ContextTypes.DEFAULT_TYPE,
        user_repository,
        subscription_service,
        bitrix_service=None,
        amocrm_service=None
) -> None:
    """Основной обработчик callback кнопок"""
    query = update.callback_query
    user_id = query.from_user.id
    callback_data = query.data

    try:
        # Получаем пользователя
        user = user_repository.get_by_id(user_id)

        if not user:
            logger.warning(f"User {user_id} not found in DB, creating...")
            from database.models import User
            user = User(
                user_id=user_id,
                first_name=query.from_user.first_name,
                region="",
                location_code=None,
                country=None,
                city=None,
                country_code=None,
                city_code=None,
                ru_region_code=None,
                phone_city_code=None,
                phone_country_code=None,
                last_name=query.from_user.last_name,
                username=query.from_user.username,
                language_code=query.from_user.language_code,
                is_bot=query.from_user.is_bot,
                is_premium=getattr(query.from_user, 'is_premium', None)
            )
            user_repository.save(user)

        # Проверка подписки
        if callback_data == CallbackQuery.CHECK_SUBSCRIPTION.value:
            await check_subscription_handler(query, context, user, user_repository, subscription_service)

        # Получить материалы
        # elif callback_data == CallbackQuery.GET_MATERIALS.value:
        #     await get_materials_handler(query, update)

        # Переключить уведомления
        elif callback_data == CallbackQuery.TOGGLE_NOTIFICATIONS.value:
            await toggle_notifications_handler(query, user, user_repository, bitrix_service, amocrm_service)

        # Админ рассылка
        elif callback_data == CallbackQuery.ADMIN_SEND_BROADCAST.value:
            await admin_broadcast_handler(query, context, user_repository)

        # Админ переключение уведомлений
        elif callback_data.startswith("admin_toggle:"):
            await admin_toggle_notifications_handler(query, callback_data, user_repository)

    except Exception as e:
        logger.error(f"Error in button_handler: {e}", exc_info=True)
        await query.answer("❌ Произошла ошибка", show_alert=True)


async def check_subscription_handler(
        query,
        context: ContextTypes.DEFAULT_TYPE,
        user,
        user_repository,
        subscription_service
) -> None:
    """Проверка подписки и отправка материалов"""
    try:
        logger.info(f"🔍 Checking subscription for user {user.user_id}...")

        # Получаем admin_link, если есть
        admin_link = None
        if user.ru_region_code and user.phone_city_code:
            admin_link = await location_db.get_admin_link(user.ru_region_code, user.phone_city_code)

        is_subscribed = await subscription_service.check_subscription(
            user.user_id,
            context,
            admin_link=admin_link
        )

        # Сохраняем старый статус
        was_subscribed = user.is_subscribed

        # Обновляем статус в БД
        user.is_subscribed = is_subscribed
        user_repository.save(user)

        logger.info(f"Subscription result: was={was_subscribed}, now={is_subscribed}")

        # Проверяем админа
        is_admin = user.username in ADMIN_USERNAMES if user.username else False

        # Различные сценарии
        if is_subscribed:
            if was_subscribed:
                # Уже был подписан - просто подтверждаем и отправляем материалы
                logger.info(f"User {user.user_id} was already subscribed")
                await query.answer("✅ Ты подписан на канал!", show_alert=False)

                await send_materials(query, user, context, subscription_service)
            else:
                # Только что подписался - обновляем сообщение и отправляем материалы
                logger.info(f"User {user.user_id} just subscribed!")
                await query.answer(MessageText.SUBSCRIBED_SUCCESS, show_alert=True)

                new_message = MessageText.WELCOME_SUBSCRIBED.format(name=user.first_name)
                new_keyboard = subscription_service.create_keyboard_subscribed(is_admin=is_admin)

                try:
                    await query.edit_message_text(
                        new_message,
                        reply_markup=new_keyboard,
                        parse_mode="HTML"
                    )
                except BadRequest as e:
                    if "Message is not modified" in str(e):
                        logger.debug("Message not modified")
                    else:
                        logger.error(f"Error editing message: {e}")

                await send_materials(query, user, context, subscription_service)
        else:
            # Не подписан
            logger.info(f"User {user.user_id} is not subscribed")
            await query.answer(MessageText.NOT_SUBSCRIBED, show_alert=True)

    except Exception as e:
        logger.error(f"❌ Error in check_subscription_handler: {e}", exc_info=True)
        await query.answer("❌ Ошибка при проверке подписки. Попробуй еще раз.", show_alert=True)


from telegram import InlineKeyboardButton, InlineKeyboardMarkup


async def send_materials(query, user, context, subscription_service) -> None:
    """Отправить материалы подписанному пользователю"""
    try:

        user_id = user.user_id
        logger.info(f"📥 Sending materials to user {user_id}")

        materials_link = ADMIN_LINKS['materials']

        # Создаем кнопку которая откроет группу
        keyboard = [[
            InlineKeyboardButton(
                "📥 Открыть материалы",
                url=materials_link
            )
        ]]

        await query.from_user.send_message(
            "✅ <b>Спасибо за подписку!</b>\n\n"
            "Нажми кнопку ниже чтобы открыть группу с материалами конференции 👇",
            reply_markup=InlineKeyboardMarkup(keyboard),
            parse_mode="HTML"
        )

        logger.info(f"Materials sent to user {user_id}")

    except Exception as e:
        logger.error(f"Error sending materials to user {query.from_user.id}: {e}", exc_info=True)


async def open_materials_handler(query, context: ContextTypes.DEFAULT_TYPE, user, user_repository,
                                 subscription_service) -> None:
    """Открыть материалы и удалить сообщение (с проверкой подписки)"""
    try:
        user_id = user.user_id
        materials_link = ADMIN_LINKS['materials']

        # Получаем admin_link, если есть
        admin_link = None
        if user.ru_region_code and user.phone_city_code:
            admin_link = await location_db.get_admin_link(user.ru_region_code, user.phone_city_code)

        is_subscribed = await subscription_service.check_subscription(
            user_id,
            context,
            admin_link=admin_link
        )

        # Обновляем статус в БД
        user.is_subscribed = is_subscribed
        user_repository.save(user)

        if not is_subscribed:
            # Если не подписан - не открываем материалы
            await query.answer("❌ Ты должен быть подписан на канал чтобы получить материалы!", show_alert=True)
            logger.warning(f"User {user_id} tried to access materials but is not subscribed")
            return

        # Если подписан - удаляем сообщение
        try:
            await query.message.delete()
        except Exception as e:
            logger.warning(f"Could not delete message: {e}")

        # Отправляем сообщение с ссылкой которое откроет группу
        await query.from_user.send_message(
            f"<a href='{materials_link}'>Открытие группы с материалами...</a>",
            parse_mode="HTML",
            disable_web_page_preview=True
        )

        await query.answer("✅ Материалы открыты!", show_alert=False)
        logger.info(f"Materials opened for user {user_id}")

    except Exception as e:
        logger.error(f"Error in open_materials_handler: {e}", exc_info=True)
        await query.answer("❌ Ошибка при открытии материалов", show_alert=True)


    except Exception as e:
        logger.error(f"Error in get_materials_handler for user {query.from_user.id}: {e}", exc_info=True)
        await query.answer("❌ Ошибка при отправке ссылки. Попробуй еще раз.", show_alert=True)


async def toggle_notifications_handler(
        query,
        user,
        user_repository,
        bitrix_service=None,
        amocrm_service=None
) -> None:
    """Переключение уведомлений"""
    user.notifications_enabled = not user.notifications_enabled
    user_repository.save(user)

    # Обновляем в CRM
    crm_data = {
        'is_subscribed': user.is_subscribed,
        'notifications_enabled': user.notifications_enabled
    }

    if bitrix_service and user.bitrix_id:
        await bitrix_service.update_contact(int(user.bitrix_id), crm_data)

    if amocrm_service and user.amocrm_id:
        await amocrm_service.update_contact(int(user.amocrm_id), crm_data)

    if user.notifications_enabled:
        message = MessageText.NOTIFICATIONS_ENABLED
    else:
        message = MessageText.NOTIFICATIONS_DISABLED

    await query.answer(message, show_alert=True)
    logger.info(f"User {user.user_id} notifications: {user.notifications_enabled}")


async def admin_toggle_notifications_handler(
        query,
        callback_data: str,
        user_repository
) -> None:
    """Админ переключение уведомлений для пользователя"""

    if query.from_user.username not in ADMIN_USERNAMES:
        await query.answer(MessageText.ACCESS_DENIED, show_alert=True)
        return

    # Извлекаем user_id
    target_user_id = int(callback_data.split(":")[1])

    user = user_repository.get_by_id(target_user_id)
    if not user:
        await query.answer("❌ Пользователь не найден", show_alert=True)
        return

    # Переключаем статус
    user.notifications_enabled = not user.notifications_enabled
    user_repository.save(user)

    # Обновляем кнопку
    status = "✅" if user.notifications_enabled else "❌"
    button_text = f"{status} {user.first_name}"

    keyboard = [[
        InlineKeyboardButton(
            button_text,
            callback_data=f"admin_toggle:{user.user_id}"
        )
    ]]

    await query.edit_message_reply_markup(reply_markup=InlineKeyboardMarkup(keyboard))
    await query.answer(f"✅ Статус обновлен: {button_text}", show_alert=False)


async def admin_broadcast_handler(
        query,
        context: ContextTypes.DEFAULT_TYPE,
        user_repository
) -> None:
    """Обработчик рассылки (для админа)"""

    if query.from_user.username not in ADMIN_USERNAMES:
        await query.answer(MessageText.ACCESS_DENIED, show_alert=True)
        return

    # Переводим бота в режим ожидания сообщения для рассылки
    context.user_data['waiting_for_broadcast'] = True

    await query.answer("Отправь сообщение для рассылки", show_alert=True)
    await query.from_user.send_message(
        "📢 Напиши сообщение которое хочешь отправить всем подписанным пользователям:\n\n"
        "(Отправь /cancel чтобы отменить)",
        parse_mode="HTML"
    )
