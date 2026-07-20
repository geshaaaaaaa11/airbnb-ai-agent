import requests
import urllib.parse

class NotificationManager:
    @staticmethod
    def send_telegram_alert(bot_token: str, chat_id: str, listing_details: dict) -> bool:
        """
        Dispatches a beautiful, high-value HTML notification message to the user's Telegram.
        """
        if not bot_token or not chat_id:
            print("[Telegram Alert] Missing bot_token or chat_id. Skipping Telegram dispatch.")
            return False

        title = listing_details.get("title", "Unknown Title")
        host_name = listing_details.get("host_name", "Владелец")
        location = listing_details.get("location", "Unknown Location")
        price = listing_details.get("price", "$0")
        rating = listing_details.get("rating", "N/A")
        url = listing_details.get("url", "#")
        profitability = listing_details.get("profitability_score", 0)
        revenue = listing_details.get("estimated_revenue", "N/A")
        suitability = listing_details.get("video_suitability", 0)
        ideas = listing_details.get("improvement_ideas", "Нет идей")

        # Format message in beautiful HTML
        message = (
            f"<b>🔥 НАЙДЕНО НОВОЕ ПРЕДЛОЖЕНИЕ!</b>\n\n"
            f"🏠 <b>Объявление:</b> <a href='{url}'>{title}</a>\n"
            f"📍 <b>Локация:</b> {location}\n"
            f"👤 <b>Хозяин:</b> {host_name}\n"
            f"💵 <b>Цена:</b> {price}\n"
            f"⭐ <b>Рейтинг:</b> {rating}\n\n"
            f"📊 <b>АНАЛИТИКА И ОЦЕНКА:</b>\n"
            f"📈 <b>Индекс доходности:</b> <code>{profitability}/100</code>\n"
            f"💰 <b>Ожидаемый доход:</b> {revenue}\n"
            f"🎬 <b>Пригодность для Промо:</b> <code>{suitability}/100</code>\n\n"
            f"💡 <b>РЕКОМЕНДАЦИИ ПО УЛУЧШЕНИЮ:</b>\n"
            f"<i>{ideas}</i>\n\n"
            f"🤖 <i>Ваш персональный ИИ Агент готов сделать промо-видео и отправить предложение!</i>"
        )

        api_url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
        payload = {
            "chat_id": chat_id,
            "text": message,
            "parse_mode": "HTML",
            "disable_web_page_preview": False
        }

        try:
            response = requests.post(api_url, json=payload, timeout=10)
            if response.status_code == 200:
                print(f"[Telegram Alert] Notification successfully dispatched to chat {chat_id}")
                return True
            else:
                print(f"[Telegram Alert] Failed to dispatch. Telegram API response: {response.text}")
                return False
        except Exception as e:
            print(f"[Telegram Alert] Network error while dispatching to Telegram: {e}")
            return False
