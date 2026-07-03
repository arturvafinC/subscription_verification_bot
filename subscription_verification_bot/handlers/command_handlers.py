from telegram import Update
from telegram.ext import ContextTypes
from database.models import User
from utils.constants import MessageText, ADMIN_USERNAMES
import logging
from database.locations import location_db
from services.link_update_service import LinkUpdateService
from services.ru_cities_import_service import RuCitiesImportService
from services.ru_cities_csv_generator_service import RuCitiesCsvGeneratorService
from config import Config
import os
import sqlite3
import datetime
logger = logging.getLogger(__name__)


async def start_handler(
        update: Update,
        context: ContextTypes.DEFAULT_TYPE,
        user_repository,
        subscription_service,
        bitrix_service=None,
        amocrm_service=None
) -> None:
    if not context.application.bot_data.get('locations_db_initialized', False):
        await location_db.init_db()
        context.application.bot_data['locations_db_initialized'] = True

    if update.message is None:
        return
    current_year = datetime.datetime.now().year

    # Получить последнюю цифру года
    current_date = datetime.datetime.now()
    current_month = current_date.month
    location = None
    location_code = None
    if context.args:
        code = context.args[0]

        if code[-1] == 's':
            location_code = code[0:-3]
            event_code = code.split('-')[-1]
            givaaway = True
        else:
            givaaway = False
            location_code = code

        location = await location_db.decode(location_code)
        if len(location) == 11 and str(int(location['month'])) == str(current_month) and str(location['year']) == str(current_year):
            context.user_data.update(location)
        else:
            await update.message.reply_text("❌ запросите правильную ссылку у администратора")
            logger.warning(
                "Invalid start link: location_len=%s, link_month=%s, link_year=%s, current_month=%s, current_year=%s",
                len(location),
                str(int(location['month'])) if isinstance(location, dict) and location.get('month') else None,
                location.get('year') if isinstance(location, dict) else None,
                current_month,
                current_year,
            )
            return
    else:
        await update.message.reply_text("👋 Привет! Используйте специальную ссылку для регистрации")
        return

    """Обработчик команды /start с новой логикой"""
    user_data = update.effective_user

    # Сохраняем пользователя в БД
    location_region = (
        f"{location['city']}, {location['country']}" if isinstance(location, dict) else ""
    )
    country = location.get('country') if isinstance(location, dict) else None
    city = location.get('city') if isinstance(location, dict) else None
    country_code = location.get('country_code') if isinstance(location, dict) else None
    city_code = location.get('city_code') if isinstance(location, dict) else None
    ru_region_code = location.get('ru_region_code') if isinstance(location, dict) else None
    phone_city_code = location.get('phone_city_code') if isinstance(location, dict) else None
    phone_country_code = location.get('phone_country_code') if isinstance(location, dict) else None
    user = User(
        user_id=user_data.id,
        first_name=user_data.first_name,
        region=location_region,
        location_code=location_code,
        country=country,
        city=city,
        country_code=country_code,
        city_code=city_code,
        ru_region_code=ru_region_code,
        phone_city_code=phone_city_code,
        phone_country_code=phone_country_code,
        last_name=user_data.last_name,
        username=user_data.username,
        language_code=user_data.language_code,
        is_bot=user_data.is_bot,
        is_premium=getattr(user_data, 'is_premium', None)
    )

    # Если пользователя уже в БД, сохраняем его параметры
    existing_user = user_repository.get_by_id(user_data.id)
    if existing_user:
        user.notifications_enabled = existing_user.notifications_enabled
        user.bitrix_id = existing_user.bitrix_id
        user.amocrm_id = existing_user.amocrm_id

    # Проверяем подписку
    admin_link = context.user_data.get('admin_link')
    is_subscribed = await subscription_service.check_subscription(
        user_data.id,
        context,
        admin_link=admin_link
    )
    user.is_subscribed = is_subscribed

    # Сохраняем в БД
    user_repository.save(user)
    logger.info(f"User: {user}")

    # Интеграция с CRM
    crm_data = {
        'user_id': user.user_id,
        'first_name': user.first_name,
        'last_name': user.last_name,
        'username': user.username,
        'is_subscribed': user.is_subscribed,
        'notifications_enabled': user.notifications_enabled
    }

    # Добавляем в Bitrix24
    if bitrix_service and not existing_user:
        bitrix_result = await bitrix_service.add_contact(crm_data)
        if bitrix_result:
            user.bitrix_id = str(bitrix_result['contact_id'])

    # Добавляем в AmoCRM
    if amocrm_service and not existing_user:
        amocrm_result = await amocrm_service.add_contact(crm_data)
        if amocrm_result:
            user.amocrm_id = str(amocrm_result['contact_id'])

    user_repository.save(user)

    # Проверяем, является ли пользователь админом
    is_admin = user.username in ADMIN_USERNAMES if user.username else False

    # Формируем сообщение в зависимости от подписки
    if is_subscribed:
        welcome_message = MessageText.WELCOME_SUBSCRIBED.format(name=user.first_name)
        keyboard = subscription_service.create_keyboard_subscribed(is_admin=is_admin)
    else:
        from utils.constants import ADMIN_LINKS
        subscribe_link = admin_link if admin_link else ADMIN_LINKS["channel"]
        welcome_message = MessageText.WELCOME_NOT_SUBSCRIBED.format(name=user.first_name, link=subscribe_link)
        keyboard = subscription_service.create_keyboard_not_subscribed()

    # Отправляем сообщение
    await update.message.reply_text(
        welcome_message,
        reply_markup=keyboard,
        parse_mode="HTML",
        disable_web_page_preview=True
    )
    if givaaway:
        with sqlite3.connect(Config.DATABASE_PATH) as conn:
            cursor = conn.cursor()
            user_id = user_data.id
            # Проверяем, есть ли уже регистрация
            cursor.execute("SELECT checkin_number FROM event_participants WHERE user_id = ? AND event_payload = ?",
                           (user_id, event_code))
            existing = cursor.fetchone()

            if existing:
                my_number = existing[0]
                await update.message.reply_text(f"Вы уже зарегистрированы! Ваш номер: #{my_number}")
                return

            # Получаем последний номер для ЭТОГО ивента
            cursor.execute("SELECT MAX(checkin_number) FROM event_participants WHERE event_payload = ?", (event_code,))
            max_num = cursor.fetchone()[0]
            new_number = 1 if max_num is None else max_num + 1

            # Записываем
            try:
                cursor.execute(
                    "INSERT INTO event_participants (user_id, event_payload, checkin_number) VALUES (?, ?, ?)",
                    (user_id, event_code, new_number))
                conn.commit()

                await update.message.reply_text(f"✅ Регистрация успешна!\nВаш номер для розыгрыша: #{new_number}")

            except sqlite3.IntegrityError:
                await update.message.reply_text("Ошибка регистрации.")


async def help_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Обработчик команды /help"""
    user = update.effective_user
    is_admin = user.username in ADMIN_USERNAMES if user.username else False

    if is_admin:
        help_text = """
🤖 <b>Справка для администратора</b>

<b>Основные команды:</b>
/start - Перезапуск бота
/help - Эта справка
/admin - Панель администратора (статистика, управление пользователями)

<b>Управление городами и ссылками:</b>
/update_links &lt;год&gt; &lt;месяц&gt;
ℹ️ <i>Обновление ссылок для городов РФ.</i>
Пример: <code>/update_links 2025 12</code>

/import_ru_cities [путь]
ℹ️ <i>Импорт городов из CSV файла.</i>
По умолчанию: <code>./files/ru_cities.csv</code>

/generate_ru_cities_csv [путь]
ℹ️ <i>Генерация CSV файла с городами.</i>
По умолчанию: <code>./files/ru_cities.csv</code>

/setcityadmin &lt;город&gt; &lt;код_региона&gt; &lt;username&gt;
ℹ️ <i>Назначение администратора для конкретного города.</i>
Пример: <code>/setcityadmin Москва 77 admin_user</code>

/cityinfo &lt;город&gt;
ℹ️ <i>Информация о городе (регион, ссылки, админ).</i>
Пример: <code>/cityinfo Москва</code>

<b>Розыгрыши и рассылки:</b>
/roll_winner &lt;код_ивента&gt;
ℹ️ <i>Выбор случайного победителя среди участников ивента.</i>

/broadcast
ℹ️ <i>Рассылка сообщения пользователям городов, где вы являетесь администратором.</i>
        """
    else:
        help_text = """
🤖 <b>Справка по боту</b>

/start - Начать работу
/help - Эта справка

📌 Используйте кнопки меню для управления подпиской и получения материалов.
        """

    await update.message.reply_text(help_text, parse_mode="HTML")


async def admin_handler(
        update: Update,
        context: ContextTypes.DEFAULT_TYPE,
        user_repository
) -> None:
    """Обработчик команды /admin"""

    if update.effective_user.username not in ADMIN_USERNAMES:
        await update.message.reply_text(MessageText.ACCESS_DENIED)
        return

    # Получаем всех пользователей
    all_users = user_repository.get_all()

    if not all_users:
        await update.message.reply_text("📊 Пока нет пользователей")
        return

    total_users = len(all_users)
    subscribed = sum(1 for u in all_users if u.is_subscribed)
    notifications_enabled = sum(1 for u in all_users if u.notifications_enabled)

    # Статистика
    stats_text = f"""
📊 <b>Статистика</b>

👥 Всего пользователей: <b>{total_users}</b>
✅ Подписано: <b>{subscribed}</b>
❌ Не подписано: <b>{total_users - subscribed}</b>
🔔 Уведомления включены: <b>{notifications_enabled}</b>

<b>Список пользователей:</b>
    """

    await update.message.reply_text(stats_text, parse_mode="HTML")

    # Отправляем список пользователей
    from telegram import InlineKeyboardButton, InlineKeyboardMarkup

    for user in all_users:
        status = "✅" if user.notifications_enabled else "❌"
        button_text = f"{status} {user.first_name}"

        keyboard = [[
            InlineKeyboardButton(
                button_text,
                callback_data=f"admin_toggle:{user.user_id}"
            )
        ]]

        user_info = f"<code>{user.user_id}</code> - {user.first_name} (@{user.username or 'N/A'})"
        if user.is_subscribed:
            user_info += " ✓ Подписан"
        else:
            user_info += " ✗ Не подписан"

        await update.message.reply_text(
            user_info,
            reply_markup=InlineKeyboardMarkup(keyboard),
            parse_mode="HTML"
        )


async def update_links_handler(
        update: Update,
        context: ContextTypes.DEFAULT_TYPE,
) -> None:
    if update.message is None:
        return

    if update.effective_user.username not in ADMIN_USERNAMES:
        await update.message.reply_text(MessageText.ACCESS_DENIED)
        return

    year = None
    month = None
    if context.args:
        if len(context.args) != 2:
            await update.message.reply_text("Использование: /update_links <year> <month>")
            return
        try:
            year = int(context.args[0])
            month = int(context.args[1])
        except ValueError:
            await update.message.reply_text("Год и месяц должны быть числами. Пример: /update_links 2025 12")
            return

    try:
        service = LinkUpdateService(bot_username=Config.BOT_USERNAME, country_code="01")
        updated = await service.update_ru_city_links(year=year, month=month)
        await update.message.reply_text(f"✅ Ссылки обновлены: {updated}")
    except Exception as e:
        logger.error(f"Failed to update links: {e}", exc_info=True)
        await update.message.reply_text(f"❌ Ошибка обновления ссылок: {e}")


async def import_ru_cities_handler(
        update: Update,
        context: ContextTypes.DEFAULT_TYPE,
) -> None:
    if update.message is None:
        return

    if update.effective_user.username not in ADMIN_USERNAMES:
        await update.message.reply_text(MessageText.ACCESS_DENIED)
        return

    csv_path = "./files/ru_cities.csv"
    if context.args:
        if len(context.args) != 1:
            await update.message.reply_text("Использование: /import_ru_cities <path_to_csv>")
            return
        csv_path = context.args[0]

    if not os.path.exists(csv_path):
        await update.message.reply_text(f"❌ CSV не найден: {csv_path}")
        return

    try:
        service = RuCitiesImportService()
        inserted = await service.import_from_csv(csv_path)
        await update.message.reply_text(
            f"✅ Импорт завершён. Добавлено строк: {inserted}\n"
            f"📦 locations.db: {location_db.db_path}"
        )
    except Exception as e:
        logger.error(f"Failed to import ru_cities: {e}", exc_info=True)
        await update.message.reply_text(f"❌ Ошибка импорта: {e}")


async def generate_ru_cities_csv_handler(
        update: Update,
        context: ContextTypes.DEFAULT_TYPE,
) -> None:
    if update.message is None:
        return

    if update.effective_user.username not in ADMIN_USERNAMES:
        await update.message.reply_text(MessageText.ACCESS_DENIED)
        return

    output_path = "./files/ru_cities.csv"
    if context.args:
        if len(context.args) != 1:
            await update.message.reply_text("Использование: /generate_ru_cities_csv <output_csv_path>")
            return
        output_path = context.args[0]

    try:
        generator = RuCitiesCsvGeneratorService()
        result = generator.generate_csv(output_path)
        await update.message.reply_text(
            "✅ CSV сгенерирован\n"
            f"📄 Файл: {result['output_csv_path']}\n"
            f"🏙️ Всего городов: {result['total_cities']}\n"
            f"✅ Записано: {result['written']}\n"
            f"⚠️ Без кода: {result['missing']}"
        )
    except Exception as e:
        logger.error(f"Failed to generate ru_cities csv: {e}", exc_info=True)
        await update.message.reply_text(f"❌ Ошибка генерации CSV: {e}")

async def set_city_admin_handler(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:
    if update.message is None:
        return

    if update.effective_user.username not in ADMIN_USERNAMES:
        await update.message.reply_text(MessageText.ACCESS_DENIED)
        return

    if not context.args or len(context.args) < 3:
        await update.message.reply_text(
            "Использование: /setcityadmin <город> <код_региона> <username_админа>\n\n"
            "Пример: /setcityadmin Москва 77 admin_user"
        )
        return

    city_name = context.args[0]
    region_code = context.args[1]
    admin_username = context.args[2].lstrip('@')

    success = await location_db.set_city_admin(city_name, region_code, admin_username)
    if success:
        await update.message.reply_text(
            f"✅ Администратор {admin_username} успешно назначен для города {city_name} (регион {region_code})"
        )
    else:
        await update.message.reply_text(
            "❌ Не удалось назначить администратора. Проверьте правильность введенных данных."
        )

async def set_city_admin_link_handler(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:
    if update.message is None:
        return

    if update.effective_user.username not in ADMIN_USERNAMES:
        await update.message.reply_text(MessageText.ACCESS_DENIED)
        return

    if not context.args or len(context.args) < 3:
        await update.message.reply_text(
            "Использование: /setcitylink <город> <код_региона> <ссылка_на_канал>\n\n"
            "Пример: /setcitylink Москва 77 https://t.me/moscow_channel"
        )
        return

    city_name = context.args[0]
    region_code = context.args[1]
    admin_link = context.args[2]

    success = await location_db.set_city_admin_link(city_name, region_code, admin_link)
    if success:
        await update.message.reply_text(
            f"✅ Ссылка на канал {admin_link} успешно установлена для города {city_name} (регион {region_code})"
        )
    else:
        await update.message.reply_text(
            "❌ Не удалось установить ссылку. Проверьте правильность введенных данных."
        )


async def city_info_handler(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:
    if update.message is None:
        return

    if not context.args:
        await update.message.reply_text(
            "Использование: /cityinfo <название_города>\n\n"
            "Пример: /cityinfo Москва"
        )
        return

    city_name = ' '.join(context.args)

    city_info = await location_db.get_city_info(city_name)
    if not city_info:
        await update.message.reply_text(
            "❌ Город не найден. Проверьте правильность названия."
        )
        return

    # Format the message
    message = (
        f"🏙️ <b>Город:</b> {city_info['name']}\n"
        f"📍 <b>Регион:</b> {city_info['region_name']} ({city_info['region_code']})\n"
        f"📞 <b>Телефонный код:</b> +{city_info['phone_country_code']} {city_info['phone_city_code']}\n"
        f"🔗 <b>Ссылка:</b> {city_info['start_link'] or 'Не сгенерирована'}\n"
        f"👤 <b>Администратор:</b> {city_info['admin'] or 'Не назначен'}\n"
        f"📢 <b>Канал:</b> {city_info['admin_link'] or 'Не назначен'}"
    )

    await update.message.reply_text(
        message,
        parse_mode='HTML',
        disable_web_page_preview=True
    )


import random


async def roll_winner(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text("Укажите код ивента: /roll <код>")
        return

    target_event = context.args[0]

    with sqlite3.connect(Config.DATABASE_PATH) as conn:
        cursor = conn.cursor()

        # Выбираем всех участников ЭТОГО ивента, кто еще не выигрывал
        query = '''
            SELECT p.user_id, p.checkin_number, u.first_name, u.username 
            FROM event_participants p
            JOIN users u ON p.user_id = u.user_id
            WHERE p.event_payload = ? AND p.is_winner = 0
        '''
        cursor.execute(query, (target_event,))
        participants = cursor.fetchall()

    if not participants:
        await update.message.reply_text("Нет участников или все уже выиграли!")
        return

    # Эффект ожидания
    msg = await update.message.reply_text(f"🎲 Ищем победителя среди {len(participants)} участников...")
    # await asyncio.sleep(2)

    # Выбор победителя
    winner = random.choice(participants)
    w_user_id, w_number, w_name, w_username = winner

    # Отмечаем в базе, что он выиграл (чтобы не выиграл дважды)
    with sqlite3.connect(Config.DATABASE_PATH) as conn:
        conn.execute("UPDATE event_participants SET is_winner = 1 WHERE user_id = ? AND event_payload = ?",
                     (w_user_id, target_event))

    # Красивый вывод
    text = (
        f"🏆 **ПОБЕДИТЕЛЬ НАЙДЕН!**\n\n"
        f"Номер: **#{w_number}**\n"
        f"Участник: {w_name} (@{w_username if w_username else 'нет юзернейма'})"
    )
    await msg.edit_text(text, parse_mode="Markdown")


async def city_broadcast_handler(
        update: Update,
        context: ContextTypes.DEFAULT_TYPE,
) -> None:
    if update.message is None:
        return

    user = update.effective_user
    username = user.username

    if not username:
        await update.message.reply_text("❌ У вас должен быть username для использования этой функции")
        return

    admin_cities = await location_db.get_admin_cities(username)

    if not admin_cities:
        return

    context.user_data['waiting_for_city_broadcast'] = True
    context.user_data['city_broadcast_cities'] = admin_cities

    cities_str = ", ".join(admin_cities)
    await update.message.reply_text(
        f"📢 <b>Рассылка по городам:</b> {cities_str}\n\n"
        "Отправьте сообщение, которое хотите разослать всем пользователям из этих городов.\n"
        "(/cancel для отмены)",
        parse_mode="HTML"
    )
