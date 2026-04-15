import time
from playwright.sync_api import sync_playwright

def generate_now():
    print("The page is already set up with Start/End frames in Video mode!")
    print("Just need to type motion prompt and click Create...")
    
    with sync_playwright() as p:
        browser = p.chromium.connect_over_cdp("http://localhost:9222")
        page = browser.contexts[0].pages[0]
        page.bring_to_front()
        time.sleep(2)
        
        # The prompt box says "What do you want to create?"
        # It's a contenteditable div at the bottom
        prompt_box = page.locator('div[contenteditable="true"]').first
        if prompt_box.is_visible():
            prompt_box.click()
            time.sleep(0.5)
            prompt_box.fill("Camera slowly descends through the glowing ancient stepwell, neon cyan water reflecting on the stone walls")
            time.sleep(1)
            print("Prompt entered!")
        else:
            print("Could not find prompt box!")
            return
        
        page.screenshot(path="/Users/madiwal/AI flow automation/steps/step_6_prompt_entered.png")
        
        # Click the arrow (Create) button — it's the circular arrow button at bottom right
        # From the screenshot, it's at approximately x=975, y=738
        print("Clicking Create arrow button...")
        page.mouse.click(975, 738)
        time.sleep(3)
        
        page.screenshot(path="/Users/madiwal/AI flow automation/steps/step_7_after_create.png")
        print("Create clicked! Check your browser — video should be generating now!")
        
        # Wait and take another screenshot to verify generation started
        time.sleep(10)
        page.screenshot(path="/Users/madiwal/AI flow automation/steps/step_8_generating.png")
        print("Final screenshot taken.")

if __name__ == "__main__":
    generate_now()
