import os
from enum import Enum


class UserStatus(Enum):
    """Статусы пользователя в канале"""
    CREATOR = "creator"
    ADMINISTRATOR = "administrator"
    MEMBER = "member"
    RESTRICTED = "restricted"
    LEFT = "left"
    KICKED = "kicked"


class CallbackQuery(Enum):
    """Callback данные для кнопок"""
    CHECK_SUBSCRIPTION = "check_subscription"
    GET_MATERIALS = "get_materials"
    TOGGLE_NOTIFICATIONS = "toggle_notifications"
    ADMIN_SEND_BROADCAST = "admin_send_broadcast"
    REGISTER_CONFERENCE = "register_conference"


class MessageText:
    """Текстовые сообщения"""

    # Для неподписанных
    WELCOME_NOT_SUBSCRIBED = (
        "🎉 <b>Добро пожаловать, {name}!</b>\n\n"
        "📢 <b>Подпишись на канал организатора:</b>\n"
        "<a href='{link}'>Нажми здесь для подписки</a>\n\n"
        "Хочешь материалы с прошлой конференции — подпишись на канал организатора."
    )

    # Для подписанных
    WELCOME_SUBSCRIBED = (
        "🎉 <b>Добро пожаловать, {name}!</b>\n\n"
        "Я бот — официальный поставщик информации о клубе и твоих возможностей. "
        "Материалы, фотографии, контакты.\n\n"
        "Хочешь материалы с прошлой конференции — залетай в группу с материалами."
    )

    # Кнопки
    CHECK_SUBSCRIPTION = "🕹 Забрать материалы"
    GET_MATERIALS = "🕹 Забрать материалы"
    REGISTER_CONFERENCE = "🕹 Зарегистрироваться на новую конфу"
    TOGGLE_NOTIFICATIONS_ON = "🔔 Включить уведомления"
    TOGGLE_NOTIFICATIONS_OFF = "🔕 Отключить уведомления"
    SEND_BROADCAST = "🕹 Сделать рассылку"

    # Сообщения о действиях
    SUBSCRIBED_SUCCESS = "✅ Спасибо за подписку! Теперь ты можешь получить материалы."
    NOT_SUBSCRIBED = "❌ Ты еще не подписан на канал"
    NOTIFICATIONS_ENABLED = "🔔 Уведомления включены!"
    NOTIFICATIONS_DISABLED = "🔕 Уведомления отключены!"
    ACCESS_DENIED = "❌ Доступ запрещен"


# Администраторы и внешние ссылки задаются в .env.
ADMIN_USERNAMES = [
    username.strip().lstrip("@")
    for username in os.getenv("ADMIN_USERNAMES", "").split(",")
    if username.strip()
]
ADMIN_LINKS = {
    "materials": os.getenv("MATERIALS_LINK", ""),
    "conference": os.getenv("CONFERENCE_LINK", ""),
    "channel": os.getenv("CHANNEL_LINK", ""),
}
