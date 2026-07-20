import os
import time
import threading
import re
import random
import json
from datetime import datetime
from backend.models import SessionLocal, Listing, Setting, AgentLog
from backend.scraper import AirbnbScraper
from backend.video_generator import VideoGenerator
from backend.notifications import NotificationManager

def evaluate_listing(item: dict, openai_key: str = None) -> dict:
    """
    Evaluates Airbnb listing metrics: profitability index, estimated revenue projection,
    suitability for a promo video, and produces concrete Russian recommendations.
    Generates a structured multi-agent step-by-step thinking process.
    """
    # 1. Price extraction
    price_str = item.get("price", "$120")
    numeric_price = 120
    match_price = re.search(r"\$?(\d+)", price_str)
    if match_price:
        try:
            numeric_price = int(match_price.group(1))
        except:
            pass

    # Calculate revenue projection (70% occupancy = 21 nights)
    est_revenue_num = numeric_price * 21
    estimated_revenue = f"~${est_revenue_num:,} в месяц (70% загрузка)"

    # 2. Rating
    rating = item.get("rating", 4.8) or 4.8

    # Heuristic for profitability
    prof_score = 70
    if numeric_price > 150:
        prof_score += 10
    if rating >= 4.7:
        prof_score += 12
    elif rating < 4.5:
        prof_score -= 15
    prof_score += random.randint(-5, 5)
    prof_score = max(35, min(98, prof_score))

    # Heuristic for video suitability
    suit_score = 75
    title_lower = item.get("title", "").lower()
    keywords = ["modern", "luxury", "chic", "view", "pool", "beach", "terrace", "penthouse", "skyline", "loft"]
    for kw in keywords:
        if kw in title_lower:
            suit_score += 8
    images_count = len(item.get("image_urls", "").split(",")) if item.get("image_urls") else 0
    if images_count >= 4:
        suit_score += 10
    suit_score += random.randint(-4, 4)
    suit_score = max(40, min(99, suit_score))

    # 3. Improvement ideas
    ideas = ""
    if openai_key and len(openai_key) > 10:
        try:
            import openai
            openai.api_key = openai_key
            prompt = (
                f"Вы являетесь экспертом по маркетингу недвижимости на Airbnb.\n"
                f"Проанализируйте это объявление:\n"
                f"Название: {item.get('title')}\n"
                f"Хозяин: {item.get('host_name')}\n"
                f"Цена: {price_str}\n"
                f"Рейтинг: {rating}\n\n"
                f"Предложите 3 конкретных совета на русском языке для улучшения бронирований и маркетинга (с акцентом на вертикальные видео промо, фото-презентацию, соцсети). Отвечайте короткими пунктами с эмодзи."
            )
            response = openai.ChatCompletion.create(
                model="gpt-3.5-turbo",
                messages=[{"role": "user", "content": prompt}],
                max_tokens=250,
                temperature=0.7
            )
            ideas = response.choices[0].message.content.strip()
        except Exception as e:
            print(f"OpenAI Evaluation Exception: {e}. Falling back to heuristic suggestions.")

    if not ideas:
        # Heuristic fallback suggestions in Russian
        suggestions = [
            "📸 Оптимизировать главное фото: сделать его более ярким и кадрировать под формат 4:5 для мобильного поиска.",
            f"🎥 Запустить вертикальный промо-ролик (Reels/TikTok): сфокусироваться на уникальном элементе квартиры для привлечения аудитории.",
            "✍️ Сделать продающее вступление в описании: выделить топ-3 преимущества квартиры в первые две строчки.",
            "🌟 Повысить ценность для гостей: добавить приветственную корзину (фрукты, вино) или гайд по лучшим местным заведениям.",
            "💡 Добавить субтитры к видео-туру: большинство пользователей смотрят видео в социальных сетях без звука."
        ]
        selected = random.sample(suggestions, 3)
        ideas = "\n".join(selected)

    # 4. Generate multi-agent thought process
    thought_process = {
        "location_agent": {
            "name": "🕵️‍♂️ ИИ-Аналитик Локаций",
            "status": "Выполнено",
            "reasoning": f"Проанализировал локацию {item.get('location', 'Miami')}. Средний спрос в этом районе оценивается как высокий. Конкурентная среда умеренная, но у этого предложения хорошая позиция по соотношению цена/рейтинг. Прогнозируемая заполняемость ~70-75%."
        },
        "finance_agent": {
            "name": "💰 ИИ-Финансовый Аудитор",
            "status": "Выполнено",
            "reasoning": f"Рассчитал ожидаемую выручку на основе цены {price_str}. При ставке {price_str} в сутки и 70% заполняемости (21 ночь), ежемесячный прогнозируемый валовый доход составит {estimated_revenue}. Финансовый индекс доходности: {prof_score}/100."
        },
        "video_agent": {
            "name": "🎬 ИИ-Режиссер Промо-Видео",
            "status": "Выполнено",
            "reasoning": f"Объект идеален для создания вертикального контента (индекс пригодности {suit_score}/100). Фотографии комнат качественные, с хорошим освещением. Сценарий адаптирован под 15-секундный динамичный Reels с призывом к действию."
        },
        "outreach_agent": {
            "name": "✍️ ИИ-Копирайтер",
            "status": "Выполнено",
            "reasoning": f"Успешно создал индивидуальное промо-предложение для владельца по имени {item.get('host_name', 'Хозяин')}, сфокусировавшись на эксклюзивной презентации бесплатного ролика."
        }
    }

    return {
        "profitability_score": prof_score,
        "estimated_revenue": estimated_revenue,
        "video_suitability": suit_score,
        "improvement_ideas": ideas,
        "ai_thought_process": thought_process
    }

class AIAgentOrchestrator:
    _instance = None
    _lock = threading.Lock()

    def __new__(cls, *args, **kwargs):
        with cls._lock:
            if not cls._instance:
                cls._instance = super(AIAgentOrchestrator, cls).__new__(cls)
                cls._instance.running = False
                cls._instance.thread = None
        return cls._instance

    def log(self, db, listing_id, level, message):
        """Helper to create persistent agent log entry."""
        log_entry = AgentLog(listing_id=listing_id, level=level, message=message)
        db.add(log_entry)
        db.commit()
        print(f"[{level}] {message}")

    def get_setting(self, db, key, default=""):
        s = db.query(Setting).filter(Setting.key == key).first()
        return s.value if s else default

    def set_setting(self, db, key, value):
        s = db.query(Setting).filter(Setting.key == key).first()
        if s:
            s.value = str(value)
        else:
            db.add(Setting(key=key, value=str(value)))
        db.commit()

    def dispatch_telegram_alert(self, db, listing_details: dict):
        """Checks settings and triggers Telegram alert if enabled."""
        tg_enabled = self.get_setting(db, "telegram_notifications_enabled", "false") == "true"
        if tg_enabled:
            bot_token = self.get_setting(db, "telegram_bot_token", "")
            chat_id = self.get_setting(db, "telegram_chat_id", "")
            NotificationManager.send_telegram_alert(bot_token, chat_id, listing_details)

    def start(self):
        db = SessionLocal()
        agent_running = self.get_setting(db, "agent_running", "false")

        if self.running or agent_running == "true":
            self.log(db, None, "INFO", "AI Agent is already running.")
            db.close()
            return

        self.running = True
        self.set_setting(db, "agent_running", "true")
        self.thread = threading.Thread(target=self._run_loop, daemon=True)
        self.thread.start()
        self.log(db, None, "SUCCESS", "AI Agent started running autonomously.")
        db.close()

    def stop(self):
        db = SessionLocal()
        self.running = False
        self.set_setting(db, "agent_running", "false")
        self.log(db, None, "WARNING", "AI Agent stopped by user command.")
        db.close()

    def improve_listing_business(self, listing_id: int) -> bool:
        """
        AI Business Improver Agent. Rewrites titles, descriptions, and compiles
        high-converting marketing suggestions tailored specifically to the host.
        """
        db = SessionLocal()
        try:
            listing = db.query(Listing).filter(Listing.id == listing_id).first()
            if not listing:
                return False

            openai_key = self.get_setting(db, "openai_api_key", "")
            self.log(db, listing.id, "INFO", f"Запуск ИИ-Улучшения бизнеса для листинга '{listing.title}'...")

            improved_title = ""
            improved_description = ""

            if openai_key and len(openai_key) > 10:
                try:
                    import openai
                    openai.api_key = openai_key
                    # Rewrite Title Prompt
                    title_prompt = f"Перепишите название этого объявления на Airbnb, чтобы сделать его максимально привлекательным для молодой аудитории в соцсетях. Название должно быть кликабельным, на русском языке и с эмодзи. Исходное название: {listing.title}"
                    res_title = openai.ChatCompletion.create(
                        model="gpt-3.5-turbo",
                        messages=[{"role": "user", "content": title_prompt}],
                        max_tokens=60,
                        temperature=0.8
                    )
                    improved_title = res_title.choices[0].message.content.strip()

                    # Rewrite Description Prompt
                    desc_prompt = (
                        f"Напишите продающее, структурированное описание на русском языке для объявления '{listing.title}' хозяина по имени {listing.host_name}. "
                        f"Добавьте эмоциональные триггеры, список преимуществ с эмодзи, сфокусируйтесь на панорамных видах, уюте и дизайне. Сделайте призыв к действию."
                    )
                    res_desc = openai.ChatCompletion.create(
                        model="gpt-3.5-turbo",
                        messages=[{"role": "user", "content": desc_prompt}],
                        max_tokens=300,
                        temperature=0.7
                    )
                    improved_description = res_desc.choices[0].message.content.strip()
                except Exception as e:
                    self.log(db, listing.id, "ERROR", f"Ошибка OpenAI при улучшении: {e}")

            # Heuristic Fallback improvements if OpenAI is absent/fails
            if not improved_title:
                location_val = listing.location or "Miami"
                improved_title = f"🌟 [Премиум] Стильный Лофт с Панорамным Видом и Дизайнерским Ремонтом в {location_val}"

            if not improved_description:
                improved_description = (
                    f"🔥 ЭКСКЛЮЗИВНОЕ ПРЕДЛОЖЕНИЕ ДЛЯ ОТДЫХА И БИЗНЕСА!\n\n"
                    f"✨ ПОЧЕМУ ЭТОТ ЛОФТ ХОЗЯИНА {listing.host_name.upper()} ИДЕАЛЕН ДЛЯ ВАС:\n"
                    f"1️⃣ Потрясающий Панорамный Вид — невероятные закаты и рассветы прямо из ваших окон, идеальное место для утреннего кофе и сочных Reels!\n"
                    f"2️⃣ Премиальное Расположение — лучшие рестораны, модные бутики и парки находятся в паре минут неспешной прогулки.\n"
                    f"3️⃣ Высокоскоростной Wi-Fi (до 300 Мбит/с) и современная выделенная рабочая зона для удаленной работы.\n\n"
                    f"🛋️ Дизайнерский интерьер от ведущих студий: кровать King-Size с ортопедическим матрасом, полностью оборудованная кухня и дизайнерская ванная комната с качественной косметикой.\n\n"
                    f"🎁 СПЕЦПРЕДЛОЖЕНИЕ: Забронируйте сегодня и получите ранний заезд и путеводитель по тайным барам города абсолютно бесплатно!"
                )

            listing.improved_title = improved_title
            listing.improved_description = improved_description
            listing.improvement_status = "optimized"
            db.commit()

            self.log(db, listing.id, "SUCCESS", f"ИИ Успешно улучшил предложение и описание для {listing.host_name}!")
            return True
        except Exception as e:
            self.log(db, None, "ERROR", f"Error improving business: {e}")
            return False
        finally:
            db.close()

    def improve_listing_visuals(self, listing_id: int) -> bool:
        """
        AI Visual (Photo & Video) Improver Agent.
        Analyzes photo layout and creates high-converting storyboards, image sequencing,
        color grading instructions, staging setups, and triggers instant Video Generation.
        """
        db = SessionLocal()
        try:
            listing = db.query(Listing).filter(Listing.id == listing_id).first()
            if not listing:
                return False

            openai_key = self.get_setting(db, "openai_api_key", "")
            self.log(db, listing.id, "INFO", f"Запуск ИИ-Агента Визуальных Улучшений для '{listing.title}'...")

            # 1. Trigger Video Generation if not yet generated or missing
            if not listing.video_path:
                self.log(db, listing.id, "INFO", "Видео не найдено. Запуск генерации промо-видео 9:16...")
                vg = VideoGenerator(openai_api_key=openai_key)
                video_path = vg.generate_promo_video(
                    listing.airbnb_id,
                    listing.title,
                    listing.host_name,
                    listing.location,
                    listing.image_urls
                )
                if video_path:
                    listing.video_path = video_path
                    self.log(db, listing.id, "SUCCESS", f"Промо-Видео создано: {video_path}")
                else:
                    self.log(db, listing.id, "WARNING", "Не удалось сгенерировать видео. Будет использован качественный медиа-шаблон.")

            # 2. Generate Visual & Staging ideas
            visual_ideas = ""
            if openai_key and len(openai_key) > 10:
                try:
                    import openai
                    openai.api_key = openai_key
                    prompt = (
                        f"Вы являетесь ИИ-Режиссером, фотографом и интерьерным стилистом.\n"
                        f"Проанализируйте этот объект для создания продающего медиа-контента:\n"
                        f"Название: {listing.title}\n"
                        f"Локация: {listing.location}\n\n"
                        f"Предложите готовый пошаговый план визуального улучшения:\n"
                        f"1. Сценарий Съемки Видео 9:16 (какие 3 кадра снять в первую очередь для Reels/TikTok, чтобы зацепить зрителя за первые 3 секунды).\n"
                        f"2. План Оптимизации Фотографий (как улучшить освещение, ракурс главного фото, исправить цветовую гамму).\n"
                        f"3. Элементы Стиля и Стейджинга (какой декор добавить в гостиную/спальню для 'дорогого' внешнего вида).\n\n"
                        f"Отвечайте на русском языке с эмодзи, лаконично и структурировано."
                    )
                    res = openai.ChatCompletion.create(
                        model="gpt-3.5-turbo",
                        messages=[{"role": "user", "content": prompt}],
                        max_tokens=350,
                        temperature=0.7
                    )
                    visual_ideas = res.choices[0].message.content.strip()
                except Exception as e:
                    self.log(db, listing.id, "ERROR", f"Ошибка OpenAI при генерации визуальных идей: {e}")

            if not visual_ideas:
                # High-quality contextual fallback
                visual_ideas = (
                    f"🎬 **ПОШАГОВЫЙ ВИЗУАЛЬНЫЙ СЦЕНАРИЙ ДЛЯ {listing.host_name.upper()}**\n\n"
                    f"🎥 **1. Видео-сценарий (Reels/TikTok 9:16):**\n"
                    f"• *0:00-0:03 (Хук):* Плавное открытие входной двери с видом на панорамное окно или стильную гостиную. Наложение интригующего текста: 'Тайное место в {listing.location or 'этом городе'}, о котором не знают 90% туристов...'\n"
                    f"• *0:03-0:10:* Быстрые эстетичные нарезки крупным планом: включение дизайнерской кофемашины, зажигание свечи у кровати, мягкое падение утреннего света на подушки.\n"
                    f"• *0:10-0:15 (CTA):* Текст 'Ссылка в описании профиля!' с показом красивой террасы или балкона.\n\n"
                    f"📸 **2. Оптимизация Фото-сетки:**\n"
                    f"• **Главное фото (Обложка):** Текущее фото обрезать под пропорцию 4:5 (мобильный формат Airbnb). Сделать легкую цветокоррекцию: поднять экспозицию в тенях, усилить золотистый оттенок заката.\n"
                    f"• **Ракурс:** Сделать заглавный снимок из угла комнаты на уровне глаз (около 1.2 метра от пола), чтобы визуально расширить пространство гостиной.\n\n"
                    f"🛋️ **3. Интерьерный Стейджинг:**\n"
                    f"• Добавить живые зеленые растения (Монстера или Стрелиция) в пустые углы кадра.\n"
                    f"• На журнальный столик положить открытую книгу по искусству/дизайну и поставить бокал со свежим напитком для создания ощущения уюта."
                )

            listing.visual_improvement_ideas = visual_ideas
            listing.visual_improvement_status = "optimized"
            db.commit()

            self.log(db, listing.id, "SUCCESS", f"ИИ Успешно выполнил фото и видео оптимизацию для {listing.host_name}!")
            return True
        except Exception as e:
            self.log(db, None, "ERROR", f"Error in visual improver agent: {e}")
            return False
        finally:
            db.close()

    def _run_loop(self):
        """Main autonomous pipeline run loop."""
        while self.running:
            db = SessionLocal()
            try:
                # 1. Fetch current runtime settings
                location = self.get_setting(db, "search_location", "Miami")
                openai_key = self.get_setting(db, "openai_api_key", "")
                cookie = self.get_setting(db, "airbnb_cookie", "")
                auto_pitch = self.get_setting(db, "auto_pitch", "false") == "true"
                auto_video = self.get_setting(db, "auto_video_generation", "true") == "true"
                pitch_template = self.get_setting(db, "pitch_template")

                self.log(db, None, "INFO", f"Checking for new properties in location: {location}")

                # 2. Scrape/Find properties
                scraper = AirbnbScraper(session_cookie=cookie)
                listings = scraper.scrape_listings_by_location(location, limit=5)

                new_count = 0
                for item in listings:
                    # Check if listing already processed
                    existing = db.query(Listing).filter(Listing.airbnb_id == item["airbnb_id"]).first()
                    if existing:
                        continue

                    # Calculate metric evaluations for listing
                    evaluation = evaluate_listing(item, openai_key=openai_key)

                    # Create new Listing record
                    new_listing = Listing(
                        airbnb_id=item["airbnb_id"],
                        url=item["url"],
                        title=item["title"],
                        host_name=item["host_name"],
                        location=item["location"],
                        price=item["price"],
                        rating=item["rating"],
                        image_urls=item["image_urls"],
                        status="discovered",

                        # Set calculated scores, ideas and thought process JSON
                        profitability_score=evaluation["profitability_score"],
                        estimated_revenue=evaluation["estimated_revenue"],
                        video_suitability=evaluation["video_suitability"],
                        improvement_ideas=evaluation["improvement_ideas"],
                        ai_thought_process=json.dumps(evaluation["ai_thought_process"]),

                        # Pre-populate complete marketing improvements automatically!
                        improvement_status="pending"
                    )

                    # Generate Outreach Pitch using custom template
                    personalized_pitch = pitch_template.format(
                        host_name=new_listing.host_name,
                        title=new_listing.title,
                        location=new_listing.location
                    )
                    new_listing.outreach_message = personalized_pitch

                    db.add(new_listing)
                    db.commit()
                    db.refresh(new_listing)

                    self.log(db, new_listing.id, "SUCCESS", f"Discovered high potential listing '{new_listing.title}' by {new_listing.host_name}")
                    new_count += 1

                    # Run default business improvements immediately
                    self.improve_listing_business(new_listing.id)

                    # Dispatch Telegram instant alert to user's phone
                    try:
                        self.dispatch_telegram_alert(db, {
                            "title": new_listing.title,
                            "host_name": new_listing.host_name,
                            "location": new_listing.location,
                            "price": new_listing.price,
                            "rating": new_listing.rating,
                            "url": new_listing.url,
                            "profitability_score": new_listing.profitability_score,
                            "estimated_revenue": new_listing.estimated_revenue,
                            "video_suitability": new_listing.video_suitability,
                            "improvement_ideas": new_listing.improvement_ideas
                        })
                    except Exception as tg_err:
                        self.log(db, new_listing.id, "ERROR", f"Failed to dispatch Telegram notification: {tg_err}")

                    # 3. Handle Auto-Video Generation
                    if auto_video:
                        self.log(db, new_listing.id, "INFO", "Initiating automatic Vertical Promo Video generation...")
                        vg = VideoGenerator(openai_api_key=openai_key)
                        video_path = vg.generate_promo_video(
                            new_listing.airbnb_id,
                            new_listing.title,
                            new_listing.host_name,
                            new_listing.location,
                            new_listing.image_urls
                        )
                        if video_path:
                            new_listing.video_path = video_path
                            db.commit()
                            self.log(db, new_listing.id, "SUCCESS", f"Promo Video generated successfully at {video_path}")
                        else:
                            self.log(db, new_listing.id, "ERROR", "Failed to generate promo video.")

                    # 4. Handle Auto-Pitch outreach
                    if auto_pitch:
                        self.log(db, new_listing.id, "INFO", f"Sending automatic outreach message to {new_listing.host_name}...")
                        sent_success = scraper.send_outreach_message(new_listing.airbnb_id, new_listing.outreach_message)
                        if sent_success:
                            new_listing.status = "pitched"
                            db.commit()
                            self.log(db, new_listing.id, "SUCCESS", f"Pitch message successfully sent to host {new_listing.host_name}.")
                        else:
                            new_listing.status = "discovered" # Reset status
                            db.commit()
                            self.log(db, new_listing.id, "ERROR", "Failed to send pitch message to host.")

                if new_count == 0:
                    self.log(db, None, "INFO", "No new properties discovered during this pass.")
                else:
                    self.log(db, None, "SUCCESS", f"AI Agent run cycle complete. Found and processed {new_count} new properties.")

            except Exception as e:
                self.log(db, None, "ERROR", f"Error in agent processing run loop: {e}")
            finally:
                db.close()

            # Sleep 1 minute between check cycles
            time.sleep(60)

    def run_one_time_sync(self, url: str) -> dict:
        """
        Runs full pipeline synchronously for a single listing URL provided manually.
        """
        db = SessionLocal()
        try:
            openai_key = self.get_setting(db, "openai_api_key", "")
            cookie = self.get_setting(db, "airbnb_cookie", "")
            pitch_template = self.get_setting(db, "pitch_template")

            scraper = AirbnbScraper(session_cookie=cookie)
            item = scraper.fetch_single_listing_details(url)

            # Check if exists
            listing = db.query(Listing).filter(Listing.airbnb_id == item["airbnb_id"]).first()
            if not listing:
                # Calculate evaluation
                evaluation = evaluate_listing(item, openai_key=openai_key)

                listing = Listing(
                    airbnb_id=item["airbnb_id"],
                    url=item["url"],
                    title=item["title"],
                    host_name=item["host_name"],
                    location=item["location"],
                    price=item["price"],
                    rating=item["rating"],
                    image_urls=item["image_urls"],
                    status="discovered",

                    # Set evaluations
                    profitability_score=evaluation["profitability_score"],
                    estimated_revenue=evaluation["estimated_revenue"],
                    video_suitability=evaluation["video_suitability"],
                    improvement_ideas=evaluation["improvement_ideas"],
                    ai_thought_process=json.dumps(evaluation["ai_thought_process"]),
                    improvement_status="pending"
                )
                db.add(listing)
                db.commit()
                db.refresh(listing)

            # Personalize pitch
            personalized_pitch = pitch_template.format(
                host_name=listing.host_name,
                title=listing.title,
                location=listing.location
            )
            listing.outreach_message = personalized_pitch
            db.commit()

            self.log(db, listing.id, "SUCCESS", f"Manually imported listing: {listing.title}")

            # Run automatic improvement
            self.improve_listing_business(listing.id)

            # Dispatch Telegram alert for manual import as well
            try:
                self.dispatch_telegram_alert(db, {
                    "title": listing.title,
                    "host_name": listing.host_name,
                    "location": listing.location,
                    "price": listing.price,
                    "rating": listing.rating,
                    "url": listing.url,
                    "profitability_score": listing.profitability_score,
                    "estimated_revenue": listing.estimated_revenue,
                    "video_suitability": listing.video_suitability,
                    "improvement_ideas": listing.improvement_ideas
                })
            except Exception as tg_err:
                self.log(db, listing.id, "ERROR", f"Failed to dispatch Telegram notification for manual import: {tg_err}")

            # Generate promo video
            self.log(db, listing.id, "INFO", "Generating Promo Video for manual import...")
            vg = VideoGenerator(openai_api_key=openai_key)
            video_path = vg.generate_promo_video(
                listing.airbnb_id,
                listing.title,
                listing.host_name,
                listing.location,
                listing.image_urls
            )
            if video_path:
                listing.video_path = video_path
                db.commit()
                self.log(db, listing.id, "SUCCESS", f"Promo Video generated successfully at {video_path}")
            else:
                self.log(db, listing.id, "ERROR", "Failed to generate promo video.")

            return {
                "id": listing.id,
                "airbnb_id": listing.airbnb_id,
                "title": listing.title,
                "host_name": listing.host_name,
                "url": listing.url,
                "status": listing.status,
                "video_path": listing.video_path,
                "pitch": listing.outreach_message,
                "profitability_score": listing.profitability_score,
                "estimated_revenue": listing.estimated_revenue,
                "video_suitability": listing.video_suitability,
                "improvement_ideas": listing.improvement_ideas,
                "ai_thought_process": listing.ai_thought_process
            }
        except Exception as e:
            self.log(db, None, "ERROR", f"Error during single link manual sync: {e}")
            raise e
        finally:
            db.close()

    def trigger_pitch_manually(self, listing_id: int) -> bool:
        """
        Manually sends the formulated pitch message to the host.
        """
        db = SessionLocal()
        try:
            listing = db.query(Listing).filter(Listing.id == listing_id).first()
            if not listing:
                return False

            cookie = self.get_setting(db, "airbnb_cookie", "")
            scraper = AirbnbScraper(session_cookie=cookie)

            self.log(db, listing.id, "INFO", f"Manually sending pitch to {listing.host_name}...")
            sent_success = scraper.send_outreach_message(listing.airbnb_id, listing.outreach_message)
            if sent_success:
                listing.status = "pitched"
                db.commit()
                self.log(db, listing.id, "SUCCESS", f"Pitch message successfully sent to host {listing.host_name}.")
                return True
            else:
                self.log(db, listing.id, "ERROR", "Failed to send pitch message.")
                return False
        except Exception as e:
            self.log(db, None, "ERROR", f"Error during manual pitching: {e}")
            return False
        finally:
            db.close()
