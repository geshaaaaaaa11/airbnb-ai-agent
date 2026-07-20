import os
import time
import threading
from datetime import datetime
from backend.models import SessionLocal, Listing, Setting, AgentLog
from backend.scraper import AirbnbScraper
from backend.video_generator import VideoGenerator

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
                        status="discovered"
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
                listing = Listing(
                    airbnb_id=item["airbnb_id"],
                    url=item["url"],
                    title=item["title"],
                    host_name=item["host_name"],
                    location=item["location"],
                    price=item["price"],
                    rating=item["rating"],
                    image_urls=item["image_urls"],
                    status="discovered"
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
                "pitch": listing.outreach_message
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
