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

@app.post("/api/chat")
def chat_with_agent(payload: ChatRequest, db: Session = Depends(get_db)):
    """
    An interactive chatbot interface allowing the user to converse with their AI agent.
    The agent answers questions about the active listings, statistics, logs, settings, or helps customize pitches.
    """
    user_msg = payload.message.lower()

    if "привет" in user_msg or "здравствуй" in user_msg or "hello" in user_msg:
        response = "Привет! Я твой персональный ИИ Агент. Чем я могу помочь тебе сегодня? Я могу найти новые апартаменты на Airbnb, сгенерировать вертикальные промо-ролики или отправить питч владельцам!"
    elif "статус" in user_msg or "работаешь" in user_msg:
        orchestrator = AIAgentOrchestrator()
        status = "активен и сканирует рынок" if orchestrator.running else "приостановлен"
        response = f"В данный момент мой статус: я {status}. Если хочешь, чтобы я начал автономную работу, нажми 'Запустить' на панели управления!"
    elif "сколько" in user_msg or "объявлен" in user_msg or "листинг" in user_msg:
        count = db.query(Listing).count()
        pitched = db.query(Listing).filter(Listing.status == "pitched").count()
        response = f"Сейчас в моей базе находится {count} найденных апартаментов. Из них {pitched} уже успешно получили наши персонализированные промо-предложения!"
    elif "логи" in user_msg or "ошибк" in user_msg:
        last_log = db.query(AgentLog).order_by(AgentLog.timestamp.desc()).first()
        if last_log:
            response = f"Последнее действие в логах [{last_log.level}]: '{last_log.message}' от {last_log.timestamp.strftime('%H:%M:%S')}."
        else:
            response = "Логи пока пусты. Запустите автоматический поиск, чтобы начать процесс!"
    elif "настройк" in user_msg:
        location = db.query(Setting).filter(Setting.key == "search_location").first()
        loc_val = location.value if location else "Не указан"
        response = f"Твои текущие настройки: Локация для поиска Airbnb = {loc_val}. Ты можешь легко изменить этот параметр во вкладке 'Настройки'!"
    else:
        response = "Интересный вопрос! Я постоянно анализирую рынок Airbnb и создаю потрясающие видео ролики на основе твоего шаблона. Скажи мне 'Запусти', чтобы начать автоматический поиск, или пришли мне ссылку на апартаменты во вкладке 'Импорт', и я мгновенно соберу промо-ролик!"

    return {"response": response}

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
