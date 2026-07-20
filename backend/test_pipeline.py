import unittest
import os
import shutil
from backend.models import SessionLocal, Setting, Listing, AgentLog, init_db
from backend.scraper import AirbnbScraper
from backend.video_generator import VideoGenerator
from backend.agent import AIAgentOrchestrator

class TestAirbnbAgent(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        init_db()

    def test_scraper_fallback(self):
        """Verify that the scraper returns list of properties with fallbacks."""
        scraper = AirbnbScraper()
        listings = scraper.scrape_listings_by_location("Miami", limit=2)
        self.assertTrue(len(listings) > 0)
        self.assertEqual(listings[0]["location"], "Miami")
        self.assertTrue(len(listings[0]["image_urls"]) > 0)

    def test_video_generator_flow(self):
        """Verify that video compiles successfully with speech and image processing."""
        vg = VideoGenerator()
        test_img = "https://images.unsplash.com/photo-1502672260266-1c1ef2d93688?w=800"
        path = vg.generate_promo_video("test_listing", "Test Loft", "Maria", "Miami", test_img)
        self.assertTrue(os.path.exists(path))
        self.assertTrue(path.endswith(".mp4"))

    def test_orchestrator_sync_import(self):
        """Verify manual listing import synchronisation."""
        orchestrator = AIAgentOrchestrator()
        test_url = "https://www.airbnb.com/rooms/12345"
        result = orchestrator.run_one_time_sync(test_url)
        self.assertIsNotNone(result)
        self.assertTrue(len(result["host_name"]) > 0)
        self.assertTrue(os.path.exists(result["video_path"]))

if __name__ == "__main__":
    unittest.main()
