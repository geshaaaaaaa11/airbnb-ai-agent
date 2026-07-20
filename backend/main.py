import os
import json
from typing import Optional, Dict, List
from fastapi import FastAPI, HTTPException, Depends, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from backend.models import SessionLocal, Setting, Listing, AgentLog, init_db
from backend.agent import AIAgentOrchestrator
from backend.video_generator import VideoGenerator

# Initialize DB tables and default records
init_db()

app = FastAPI(title="Airbnb Video Promo Agent API", version="1.0.0")

# Enable CORS for frontend flexibility
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Request Models
class SettingUpdate(BaseModel):
    key: str
    value: str

class ImportUrlRequest(BaseModel):
    url: str

class ManualPitchRequest(BaseModel):
    listing_id: int

class ManualImproveRequest(BaseModel):
    listing_id: int

class ChatRequest(BaseModel):
    message: str

# DB session dependency
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

@app.on_event("startup")
def startup_event():
    """Automatically resume the agent on startup if it was saved as running."""
    db = SessionLocal()
    try:
        running_setting = db.query(Setting).filter(Setting.key == "agent_running").first()
        if running_setting and running_setting.value == "true":
            orchestrator = AIAgentOrchestrator()
            orchestrator.start()
            print("[Startup] AI Agent resumed automatically.")
    except Exception as e:
        print(f"[Startup] Error resuming AI Agent: {e}")
    finally:
        db.close()

# Endpoints

@app.get("/api/settings")
def get_settings(db: Session = Depends(get_db)):
    settings = db.query(Setting).all()
    return {s.key: s.value for s in settings}

@app.post("/api/settings")
def update_setting(payload: SettingUpdate, db: Session = Depends(get_db)):
    setting = db.query(Setting).filter(Setting.key == payload.key).first()
    if setting:
        setting.value = payload.value
    else:
        setting = Setting(key=payload.key, value=payload.value)
        db.add(setting)
    db.commit()
    return {"status": "success", "key": payload.key, "value": payload.value}

@app.get("/api/listings")
def get_listings(db: Session = Depends(get_db)):
    listings = db.query(Listing).order_by(Listing.created_at.desc()).all()
    result = []
    for l in listings:
        parsed_thought = {}
        if l.ai_thought_process:
            try:
                parsed_thought = json.loads(l.ai_thought_process)
            except Exception as e:
                print(f"Error parsing thought process: {e}")

        result.append({
            "id": l.id,
            "airbnb_id": l.airbnb_id,
            "url": l.url,
            "title": l.title,
            "host_name": l.host_name,
            "location": l.location,
            "price": l.price,
            "rating": l.rating,
            "status": l.status,
            "video_path": l.video_path,
            "outreach_message": l.outreach_message,
            "image_urls": l.image_urls.split(",") if l.image_urls else [],
            "profitability_score": l.profitability_score or 0.0,
            "estimated_revenue": l.estimated_revenue or "",
            "video_suitability": l.video_suitability or 0.0,
            "improvement_ideas": l.improvement_ideas or "",
            "ai_thought_process": parsed_thought,
            "improved_title": l.improved_title or "",
            "improved_description": l.improved_description or "",
            "improvement_status": l.improvement_status or "pending",
            "created_at": l.created_at
        })
    return result

@app.get("/api/logs")
def get_logs(db: Session = Depends(get_db)):
    logs = db.query(AgentLog).order_by(AgentLog.timestamp.desc()).limit(100).all()
    return [
        {
            "id": log.id,
            "listing_id": log.listing_id,
            "level": log.level,
            "message": log.message,
            "timestamp": log.timestamp
        }
        for log in logs
    ]

@app.post("/api/agent/start")
def start_agent():
    orchestrator = AIAgentOrchestrator()
    orchestrator.start()
    return {"status": "success", "message": "Agent started successfully"}

@app.post("/api/agent/stop")
def stop_agent():
    orchestrator = AIAgentOrchestrator()
    orchestrator.stop()
    return {"status": "success", "message": "Agent stopped successfully"}

@app.get("/api/agent/status")
def get_agent_status(db: Session = Depends(get_db)):
    orchestrator = AIAgentOrchestrator()
    db_running = db.query(Setting).filter(Setting.key == "agent_running").first()
    is_running = (db_running.value == "true") if db_running else False
    return {"running": is_running or orchestrator.running}

@app.post("/api/listings/import")
def import_listing_manually(payload: ImportUrlRequest, background_tasks: BackgroundTasks):
    """
    Imports and fully processes (scrapes details, generates script, TTS, composite video)
    an Airbnb listing from its URL asynchronously to prevent timeout.
    """
    orchestrator = AIAgentOrchestrator()
    background_tasks.add_task(orchestrator.run_one_time_sync, payload.url)
    return {"status": "success", "message": "Listing import and video generation started in the background."}

@app.post("/api/listings/pitch")
def pitch_manually(payload: ManualPitchRequest):
    orchestrator = AIAgentOrchestrator()
    success = orchestrator.trigger_pitch_manually(payload.listing_id)
    if success:
        return {"status": "success", "message": "Message successfully pitched to host."}
    else:
        raise HTTPException(status_code=500, detail="Failed to send pitch to host.")

@app.post("/api/listings/improve")
def improve_manually(payload: ManualImproveRequest):
    orchestrator = AIAgentOrchestrator()
    success = orchestrator.improve_listing_business(payload.listing_id)
    if success:
        return {"status": "success", "message": "Listing successfully optimized by AI."}
    else:
        raise HTTPException(status_code=500, detail="Failed to run AI Optimization.")

@app.post("/api/listings/visual-improve")
def visual_improve_manually(payload: ManualImproveRequest):
    orchestrator = AIAgentOrchestrator()
    success = orchestrator.improve_listing_visuals(payload.listing_id)
    if success:
        return {"status": "success", "message": "Visual layout and photo setup successfully optimized."}
    else:
        raise HTTPException(status_code=500, detail="Failed to run Visual AI Optimization.")

@app.post("/api/chat")
def chat_with_agent(payload: ChatRequest, db: Session = Depends(get_db)):
    """
    An advanced interactive Co-founder AI Chatbot.
    Acts as a smart business partner, drawing real live figures from the SQLite database.
    """
    user_msg = payload.message.lower()

    # Check if OpenAI Key is configured to use true LLM intelligence if present
    openai_setting = db.query(Setting).filter(Setting.key == "openai_api_key").first()
    openai_key = openai_setting.value if openai_setting else ""

    if openai_key and len(openai_key) > 10:
        try:
            import openai
            openai.api_key = openai_key

            # Fetch contextual data from DB to feed the prompt
            listings_count = db.query(Listing).count()
            pitched_count = db.query(Listing).filter(Listing.status == "pitched").count()
            recent_listings = db.query(Listing).order_by(Listing.created_at.desc()).limit(3).all()

            context_summary = f"Всего листингов в базе: {listings_count}. Отправлено предложений: {pitched_count}.\n"
            if recent_listings:
                context_summary += "Последние найденные объекты:\n"
                for rl in recent_listings:
                    context_summary += f"- {rl.title} (Хозяин: {rl.host_name}, Цена: {rl.price}, Рейтинг: {rl.rating})\n"

            system_prompt = (
                f"Вы — Сооснователь бизнеса и высокоинтеллектуальный ИИ-партнер пользователя. "
                f"Вы помогаете пользователю находить прибыльную аренду на Airbnb, улучшать профили владельцев, "
                f"писать персонализированные сценарии Reels и привлекать клиентов. "
                f"Отвечайте на русском языке, профессионально, с конкретными цифрами и бизнес-советами, используя смайлики.\n\n"
                f"ТЕКУЩИЙ КОНТЕКСТ БАЗЫ ДАННЫХ:\n{context_summary}"
            )

            response = openai.ChatCompletion.create(
                model="gpt-3.5-turbo",
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": payload.message}
                ],
                max_tokens=400,
                temperature=0.7
            )
            return {"response": response.choices[0].message.content.strip()}
        except Exception as e:
            print(f"Chat completion error: {e}. Falling back to Smart Context Engine.")

    # --- SMART CONTEXT ENGINE (FALLBACK) ---
    listings = db.query(Listing).all()
    count = len(listings)
    pitched = len([l for l in listings if l.status == "pitched"])

    # 1. Welcome intent
    if any(x in user_msg for x in ["привет", "здравствуй", "hi", "hello"]):
        return {
            "response": "Приветствую! Я твой ИИ Сооснователь и бизнес-партнер. 🤝 Я глубоко анализирую базу Airbnb и помогаю превратить листинги в настоящий доходный бизнес! Чем могу помочь? Давай обсудим финансовый отчет, как оптимизировать профиль конкретного продавца или для чего нам нужен ключ OpenAI!"
        }

    # 2. Profit / Revenue intent
    elif any(x in user_msg for x in ["доход", "выручка", "прибыль", "деньги", "финанс"]):
        if count == 0:
            return {
                "response": "📊 **Финансовый Отчет:** В данный момент база пуста. Запустите автоматическое сканирование на Главном экране, чтобы я мог рассчитать ваш финансовый прогноз!"
            }

        total_projected_rev = 0
        details = []
        for l in listings:
            # Extract numeric value
            match = re.search(r"\$?(\d+)", l.price or "")
            daily_price = int(match.group(1)) if match else 120
            monthly_est = daily_price * 21 # 70% occupancy
            total_projected_rev += monthly_est
            details.append(f"• **{l.title[:30]}...** (Хозяин: {l.host_name}) -> Прогноз выручки: ~${monthly_est:,}/мес.")

        details_str = "\n".join(details[:5])
        return {
            "response": (
                f"📊 **ФИНАНСОВЫЙ ОТЧЕТ ИИ-ПАРТНЕРА:**\n\n"
                f"💼 В нашей базе находится **{count} объектов**.\n"
                f"📈 Общий прогнозируемый оборот проанализированных квартир составляет **${total_projected_rev:,} в месяц** (при консервативной загрузке 70%).\n\n"
                f"**Детализация по объектам:**\n{details_str}\n\n"
                f"🎯 **Бизнес-Стратегия:** Наша цель — предложить этим хозяевам увеличить их бронирования на 30% с помощью сочных вертикальных Reels промо-роликов. Отправьте им коммерческие предложения в один клик!"
            )
        }

    # 3. AI Key explanation intent
    elif any(x in user_msg for x in ["open ai", "openai", "ключ", "key", "зачем", "что такое"]):
        return {
            "response": (
                f"🔑 **ЧТО ТАКОЕ OPENAI API KEY И ЗАЧЕМ ОН НУЖЕН?**\n\n"
                f"Этот ключ — персональный доступ к серверам искусственного интеллекта от компании **OpenAI** (разработчика ChatGPT).\n\n"
                f"🌟 **Что он дает нашему приложению:**\n"
                f"1. **100% Уникальный Копирайтинг:** Бот будет писать абсолютно разные, цепляющие сценарии, озвучки и уникальные питчи для каждого хозяина индивидуально, без повторений.\n"
                f"2. **Умный Чат-Собеседник:** Я смогу полноценно вести с вами глубокий диалог на любую тему и помогать выстраивать стратегию продаж.\n"
                f"3. **Детальный разбор объявлений:** Генерация точечных улучшений на основе реального текста листинга.\n\n"
                f"📌 **Где его взять:**\n"
                f"Перейдите на официальный сайт [platform.openai.com](https://platform.openai.com/), зарегистрируйтесь, пополните баланс на $5 и создайте секретный API-ключ в разделе 'API Keys'. Вставьте его во вкладке **«Настройки»**.\n\n"
                f"💡 *Примечание: Если ключа нет — приложение полностью работоспособно! Оно автоматически использует наши продвинутые локальные эвристические алгоритмы на русском языке.*"
            )
        }

    # 4. Improvement explanation intent
    elif any(x in user_msg for x in ["улучш", "оптимиз", "измени", "сделать"]):
        return {
            "response": (
                f"⚡ **КАК РАБОТАЕТ ИИ-АГЕНТ УЛУЧШЕНИЙ (AI IMPROVER):**\n\n"
                f"Я разработал модуль автоматического улучшения бизнеса продавцов. Для каждого найденного объявления ИИ мгновенно делает:\n"
                f"1. **Кликабельный Заголовок:** Переписывает скучное название квартиры на цепляющий, оптимизированный под тренды заголовок.\n"
                f"2. **Продающее Описание:** Структурирует описание, разбивает его на выгоды с эмодзи, выделяет панорамные виды, рабочую зону и добавляет маркетинговые призывы к действию.\n"
                f"3. **Практические Маркетинг-Советы:** Выдает три индивидуальных совета по съемке Reels, подбору обложки и увеличению продаж.\n\n"
                f"👉 Просто нажмите кнопку **«⚡ Запустить ИИ-Улучшение»** в карточке любого объявления, чтобы мгновенно увидеть результат!"
            )
        }

    # 5. Client/Host intent
    elif any(x in user_msg for x in ["клиент", "владел", "хозяин", "продав"]):
        if count == 0:
            return {
                "response": "👤 В нашей базе еще нет найденных хозяев. Запустите ИИ-Агента, и я соберу базу контактов!"
            }
        hosts = [f"• **{l.host_name}** ({l.title[:20]}...) - Статус: _{l.status}_" for l in listings]
        hosts_str = "\n".join(hosts[:10])
        return {
            "response": (
                f"👤 **БАЗА ВЛАДЕЛЬЦЕВ AIRBNB ({count} чел.):**\n\n"
                f"Вот список хозяев, чьи листинги мы проанализировали:\n{hosts_str}\n\n"
                f"🚀 Отправьте питч тем, у кого статус 'discovered', чтобы ИИ отправил коммерческое предложение владельцу!"
            )
        }

    # 6. Default fallback
    else:
        return {
            "response": (
                "🤖 **Я ваш ИИ-Ассистент по развитию бизнеса.**\n\n"
                "Я умею анализировать Airbnb объявления и приносить вам реальную прибыль. Спросите меня о:\n"
                "💵 **'Выручка'** — чтобы посмотреть финансовые прогнозы и оборот нашего портфеля;\n"
                "🔑 **'OpenAI Key'** — чтобы узнать, как подключить супер-интеллект;\n"
                "⚡ **'Улучшения'** — чтобы узнать, как мы оптимизируем объявления продавцов;\n"
                "👤 **'База хозяев'** — чтобы посмотреть список потенциальных клиентов."
            )
        }

# Serve uploaded videos, images, and audio
app.mount("/uploads", StaticFiles(directory="uploads"), name="uploads")

# Serve Frontend HTML
@app.get("/")
def read_root():
    if os.path.exists("frontend/index.html"):
        with open("frontend/index.html", "r", encoding="utf-8") as f:
            return HTMLResponse(content=f.read(), status_code=200)
    return {"message": "Airbnb AI Agent REST API is online. Serve index.html."}

@app.get("/app", response_class=HTMLResponse)
def serve_app():
    if os.path.exists("frontend/index.html"):
        with open("frontend/index.html", "r", encoding="utf-8") as f:
            return f.read()
    return "<h3>Frontend index.html is still generating...</h3>"
