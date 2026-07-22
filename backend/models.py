import os
from datetime import datetime
from sqlalchemy import create_engine, Column, Integer, String, Text, Boolean, Float, DateTime, ForeignKey
from sqlalchemy.orm import declarative_base, sessionmaker, relationship

DATABASE_URL = "sqlite:///db/database.db"
os.makedirs("db", exist_ok=True)

engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

class Setting(Base):
    __tablename__ = "settings"

    id = Column(Integer, primary_key=True, index=True)
    key = Column(String, unique=True, index=True, nullable=False)
    value = Column(Text, nullable=True)

class Listing(Base):
    __tablename__ = "listings"

    id = Column(Integer, primary_key=True, index=True)
    airbnb_id = Column(String, unique=True, index=True, nullable=False)
    url = Column(String, nullable=False)
    title = Column(String, nullable=True)
    host_name = Column(String, nullable=True)
    location = Column(String, nullable=True)
    price = Column(String, nullable=True)
    rating = Column(Float, nullable=True)
    status = Column(String, default="discovered") # discovered, pitched, accepted, video_sent, rejected
    outreach_message = Column(Text, nullable=True)
    video_path = Column(String, nullable=True)
    image_urls = Column(Text, nullable=True) # JSON or comma-separated list of scraped image urls

    # Analytics & Evaluation Columns
    profitability_score = Column(Float, nullable=True, default=0.0)
    estimated_revenue = Column(String, nullable=True)
    video_suitability = Column(Float, nullable=True, default=0.0)
    improvement_ideas = Column(Text, nullable=True)

    # Built-In AI Agent Reasoning thought process stored as JSON Text
    ai_thought_process = Column(Text, nullable=True)

    # Business Automation Optimization Columns
    improved_title = Column(String, nullable=True)
    improved_description = Column(Text, nullable=True)
    improvement_status = Column(String, default="pending") # pending, optimized

    # Added index=True to speed up DESC order sorting on /api/listings
    created_at = Column(DateTime, default=datetime.utcnow, index=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    logs = relationship("AgentLog", back_populates="listing", cascade="all, delete-orphan")

class AgentLog(Base):
    __tablename__ = "agent_logs"

    id = Column(Integer, primary_key=True, index=True)
    listing_id = Column(Integer, ForeignKey("listings.id"), nullable=True)
    level = Column(String, default="INFO") # INFO, WARNING, ERROR, SUCCESS
    message = Column(Text, nullable=False)
    # Added index=True to speed up DESC sorting and limiting to 100 on /api/logs
    timestamp = Column(DateTime, default=datetime.utcnow, index=True)

    listing = relationship("Listing", back_populates="logs")

def init_db():
    Base.metadata.create_all(bind=engine)

    # Ensure indexes are explicitly created in the SQLite database to avoid table scans
    try:
        conn = engine.raw_connection()
        cursor = conn.cursor()
        cursor.execute("CREATE INDEX IF NOT EXISTS ix_listings_created_at ON listings(created_at)")
        cursor.execute("CREATE INDEX IF NOT EXISTS ix_agent_logs_timestamp ON agent_logs(timestamp)")
        conn.commit()
        cursor.close()
        conn.close()
    except Exception as e:
        print(f"Error creating database indexes: {e}")

    db = SessionLocal()

    # Initialize default settings if they don't exist
    default_settings = {
        "openai_api_key": "",
        "airbnb_cookie": "",
        "search_location": "Miami",
        "pitch_template": "Привет, {host_name}! Меня зовут ИИ Агент. У вас прекрасные апартаменты '{title}'. Я могу сделать для вас профессиональный вертикальный промо-ролик, который увеличит ваши бронирования на 30%. Хотите посмотреть пример, который я набросал для вашей квартиры?",
        "auto_pitch": "false",
        "auto_video_generation": "true",
        "agent_running": "false",
        "telegram_bot_token": "",
        "telegram_chat_id": "",
        "telegram_notifications_enabled": "false"
    }

    for k, v in default_settings.items():
        existing = db.query(Setting).filter(Setting.key == k).first()
        if not existing:
            db.add(Setting(key=k, value=v))
    db.commit()
    db.close()

if __name__ == "__main__":
    init_db()
    print("Database initialized successfully.")
