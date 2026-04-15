import time
import sys
from playwright.sync_api import sync_playwright

def run_test():
    with sync_playwright() as p:
        print("Connecting to local Chrome at port 9222...")
        try:
            browser = p.chromium.connect_over_cdp("http://localhost:9222")
        except Exception as e:
            print(f"Failed to connect to Chrome: {e}\nIs Chrome running with --remote-debugging-port=9222 ?")
            return

        context = browser.contexts[0]
        
        # Try to find an open Flow page, otherwise create one
        page = None
        for p_test in context.pages:
            if "labs.google/fx/tools/flow" in p_test.url:
                page = p_test
                break
                
        if not page:
            print("Opening new tab to Flow...")
            page = context.new_page()
            page.goto("https://labs.google/fx/tools/flow", timeout=60000)
            page.wait_for_load_state("networkidle")
        else:
            print("Found existing Flow tab. Bringing to front.")
            page.bring_to_front()
            
        print("Waiting for page to initialize...")
        time.sleep(3)

        print("\n--- STEP 1: OPEN SETTINGS POPOVER ---")
        # Look for the chip at the bottom that opens settings.
        # It usually contains text like "Nano Banana", "Veo", "Video", or "16_9"
        chip_locators = [
            page.locator("button", has_text="Nano Banana"),
            page.locator("button", has_text="Veo"),
            page.locator("button", has_text="Video"),
            page.locator("button", has_text="Image")
        ]
        
        opened_settings = False
        for loc in chip_locators:
            # try to click the one that is nearest to the bottom right
            for i in range(loc.count()):
                btn = loc.nth(i)
                if btn.is_visible():
                    box = btn.bounding_box()
                    if box and box['y'] > 500: # It's in the bottom half of the screen
                        btn.click()
                        print(f"Clicked settings chip: '{btn.text_content()}'")
                        opened_settings = True
                        break
            if opened_settings:
                break
                
        time.sleep(1)

        print("\n--- STEP 2: SWITCH TO VIDEO MODE ---")
        video_tab = page.locator("button.flow_tab_slider_trigger", has_text="Video").first
        if not video_tab.is_visible():
            video_tab = page.locator("button", has_text="Video").first
            
        if video_tab.is_visible() and opened_settings:
            video_tab.click()
            print("Clicked 'Video' tab in settings.")
        else:
            print("Could not find Video tab or settings didn't open.")
        time.sleep(1)

        print("\n--- STEP 3: SET ASPECT RATIO 16:9 ---")
        ratio_btn = page.locator("button.flow_tab_slider_trigger", has_text="16:9").first
        if not ratio_btn.is_visible():
            ratio_btn = page.locator("button", has_text="16:9").first

        if ratio_btn.is_visible() and opened_settings:
            ratio_btn.click()
            print("Clicked '16:9' aspect ratio.")
        else:
            print("Could not find 16:9 button.")
        time.sleep(1)

        print("\n--- STEP 4: CLOSE SETTINGS ---")
        if opened_settings:
            page.mouse.click(10, 10) # click outside
            print("Closed settings popover.")
            time.sleep(1)

        print("\n--- STEP 5: ENTER PROMPT ---")
        prompt_div = page.locator('div[contenteditable="true"]').first
        if not prompt_div.is_visible():
            prompt_div = page.locator("textarea").first
            
        if prompt_div.is_visible():
            prompt_text = "Cinematic shot of a neon cyberpunk coffee shop in the rain. High fidelity, 4k."
            prompt_div.fill(prompt_text)
            print(f"Found prompt input. Entered: '{prompt_text}'")
        else:
            print("Could not find prompt input!")
        time.sleep(1)

        print("\n--- STEP 6: CLICK CREATE / GENERATE ---")
        # Find button with text "Create" or "Generate"
        create_btn = page.locator("button", has_text="Create").first
        if not create_btn.is_visible():
            create_btn = page.locator("button", has_text="Generate").first

        if create_btn.is_visible():
            create_btn.click()
            print("Clicked Create button! Generation should now start.")
        else:
            print("Could not find Create button!")
            
        print("\n--- SUCCESS: Automated workflow completed. Switch to your Chrome window to watch it generate! ---")
        time.sleep(2)

if __name__ == "__main__":
    run_test()
