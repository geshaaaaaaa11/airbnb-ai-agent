import time
from playwright.sync_api import sync_playwright

def run_cuj(page):
    page.goto("http://localhost:8000/app")
    page.wait_for_timeout(2000)

    # Let's import a manual listing URL first
    print("Typing manual listing URL...")
    page.fill("#import-url-input", "https://www.airbnb.com/rooms/777888999")
    page.wait_for_timeout(1000)

    print("Clicking import button...")
    page.click("button:has-text('Импорт')")
    page.wait_for_timeout(3000)

    # Switch to Settings tab
    print("Switching to settings...")
    page.click("#nav-settings")
    page.wait_for_timeout(2000)

    # Switch to Chat tab and talk with Agent
    print("Switching to chat...")
    page.click("#nav-chat")
    page.wait_for_timeout(1000)
    page.fill("#chat-input", "привет")
    page.wait_for_timeout(1000)
    page.click("#tab-chat button:has(.fa-paper-plane)") # Click paper plane button inside chat tab
    page.wait_for_timeout(2000)

    # Switch back to Dashboard tab
    print("Switching to dashboard...")
    page.click("#nav-dashboard")
    page.wait_for_timeout(3000)

    # Take screenshot at the key moment
    page.screenshot(path="/home/jules/verification/screenshots/verification.png")
    page.wait_for_timeout(2000)  # Hold final state for the video

if __name__ == "__main__":
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(
            record_video_dir="/home/jules/verification/videos"
        )
        page = context.new_page()
        try:
            run_cuj(page)
        finally:
            context.close()  # MUST close context to save the video
            browser.close()
