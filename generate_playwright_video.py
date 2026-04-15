import time
from playwright.sync_api import sync_playwright

def do_real_click():
    print("Connecting via Playwright with TRUE OS-level click events...")
    with sync_playwright() as p:
        try:
            browser = p.chromium.connect_over_cdp("http://localhost:9222")
            page = browser.contexts[0].pages[0]
            
            if "labs.google" not in page.url:
                page.goto("https://labs.google/fx/tools/flow", timeout=60000)
            page.bring_to_front()
            time.sleep(3)
            
            print("1. Clicking Settings Chip")
            # Click the settings chip at the bottom
            settings_chip = page.locator('button', has_text="Nano Banana").first
            if not settings_chip.is_visible():
                settings_chip = page.locator('button', has_text="Veo").first
            if not settings_chip.is_visible():
                settings_chip = page.locator('button', has_text="Video").first
            if not settings_chip.is_visible():
                settings_chip = page.locator('button', has_text="Image").first
                
            if settings_chip.is_visible():
                settings_chip.click(force=True)
                time.sleep(2)
            else:
                print("Could not find the settings chip to open menu.")
            
            print("2. Clicking 'Video' tab in Settings")
            # We use exact text substring locator for "videocamVideo" or just "Video"
            video_btn = page.locator('button', has_text="videocamVideo").first
            if not video_btn.is_visible():
                video_btn = page.locator('button', has_text="Video").nth(1)
                
            if video_btn.is_visible():
                video_btn.click(force=True)
                time.sleep(2)
            else:
                print("Could not find Video button in settings!")
                
            print("3. Closing Settings Menu")
            page.mouse.click(10, 10)
            time.sleep(2)
            
            print("4. Entering Video Prompt")
            prompt = "A breathtaking cinematic drone shot flying down into a massive, ancient stepwell glowing with intense neon cyan lighting. Ultra realistic, cinematic lighting, Veo text to video."
            prompt_box = page.locator('div[contenteditable="true"]').first
            if prompt_box.is_visible():
                prompt_box.fill(prompt)
                time.sleep(2)
            
            print("5. Clicking the literal CREATE button")
            create_btn = page.locator('button', has_text="arrow_forwardCreate").first
            if not create_btn.is_visible():
                create_btn = page.locator('button', has_text="Create").first
                
            if create_btn.is_visible():
                create_btn.click(force=True)
                print("Clicked Generate!")
            else:
                print("Could not click generate.")
                
            time.sleep(5)
            page.screenshot(path="true_video_generation.png")
            print("Screenshot taken. Verify Video mode in image.")
                
        except Exception as e:
            print("Error:", e)

if __name__ == "__main__":
    do_real_click()
