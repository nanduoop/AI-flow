import time
from playwright.sync_api import sync_playwright

def find_clickable(page, criteria_tag, criteria_text):
    # Using JS to find the deepest clickable element that includes the text
    script = """
    (criteria) => {
        let best = null;
        document.querySelectorAll(criteria.tag).forEach(el => {
            if (el.textContent.trim().toLowerCase().includes(criteria.text.toLowerCase())) {
                let r = el.getBoundingClientRect();
                if (r.width > 0 && r.height > 0) {
                    if (!best || el.contains(best) === false) best = el;
                }
            }
        });
        return best;
    }
    """
    return page.evaluate_handle(script, {"tag": criteria_tag, "text": criteria_text})

def generate_full_workflow():
    print("\n==============================================")
    print("Initiating your EXACT workflow logic on Google Flow:")
    print("1. Generate First Image")
    print("2. Generate Last Image")
    print("3. Switch to Video -> Frames")
    print("4. Select Images into Start/End Frames")
    print("5. Generate Video")
    print("==============================================\n")
    
    with sync_playwright() as p:
        try:
            print("Connecting to your Chrome...")
            browser = p.chromium.connect_over_cdp("http://localhost:9222")
            page = browser.contexts[0].pages[0]
            
            if "labs.google/fx/tools/flow" not in page.url:
                page.goto("https://labs.google/fx/tools/flow", timeout=60000)
            
            page.bring_to_front()
            time.sleep(3)
            
            # --- PHASE 1: GENERATE FIRST IMAGE ---
            print("STEP 1: Expanding settings to ensure Image mode...")
            for t in ["Veo", "Nano Banana", "Video", "Image"]:
                chip = find_clickable(page, "button", t)
                if page.evaluate("(el) => el ? el.getBoundingClientRect().width > 0 : false", chip):
                    page.evaluate("(el) => el.click()", chip)
                    time.sleep(1)
                    break
                    
            image_tab = find_clickable(page, "button", "Image")
            page.evaluate("(el) => { if(el) el.click() }", image_tab)
            time.sleep(1)
            
            # Close settings
            page.mouse.click(10, 10)
            time.sleep(1)
            
            print("Typing First Frame Prompt...")
            prompt_input = page.locator('div[contenteditable="true"]').first
            prompt_input.fill("A stunning futuristic glowing stepwell. Cinematic lighting.")
            time.sleep(1)
            
            # Count images before generating
            initial_images = page.evaluate("() => document.querySelectorAll('img[src*=\"storage\"]').length")
            
            create_btn = find_clickable(page, "button", "Create")
            page.evaluate("(el) => el.click()", create_btn)
            print("Generating First Image... Waiting 15s...")
            time.sleep(15)
            
            # --- PHASE 2: GENERATE LAST IMAGE ---
            print("STEP 2: Typing Last Frame Prompt...")
            prompt_input.fill("The futuristic stepwell at the bottom, water glowing bright cyan, immense scale.")
            time.sleep(1)
            page.evaluate("(el) => el.click()", create_btn)
            print("Generating Last Image... Waiting 15s...")
            time.sleep(15)
            
            # --- PHASE 3: SWITCH TO VIDEO MODE ---
            print("STEP 3: Opening settings -> Video -> Frames...")
            for t in ["Veo", "Nano Banana", "Video", "Image"]:
                chip = find_clickable(page, "button", t)
                if page.evaluate("(el) => el ? el.getBoundingClientRect().width > 0 : false", chip):
                    page.evaluate("(el) => el.click()", chip)
                    break
            time.sleep(1)
            
            video_tab = find_clickable(page, "button", "Video")
            page.evaluate("(el) => el.click()", video_tab)
            time.sleep(1)
            
            frames_tab = find_clickable(page, "button", "Frames")
            page.evaluate("(el) => el.click()", frames_tab)
            time.sleep(1)
            
            page.mouse.click(10, 10)
            time.sleep(1)
            
            # --- PHASE 4: ASSIGN START/END FRAMES ---
            print("STEP 4: Selecting start/end frames from grid...")
            start_btn = find_clickable(page, "div", "Start")
            page.evaluate("(el) => el.click()", start_btn)
            time.sleep(1)
            
            # Usually, selecting from grid implies clicking the generated images.
            # Assuming the images are in the DOM inside a media tray or recent grid:
            print("Trying to click the second most recent image for Start...")
            click_img_script = """
            () => {
                let imgs = Array.from(document.querySelectorAll('img[src*="storage"], img[src*="data:"]'));
                if (imgs.length >= 2) {
                    imgs[imgs.length - 2].click();
                } else if (imgs.length === 1) {
                    imgs[0].click();
                }
            }
            """
            page.evaluate(click_img_script)
            time.sleep(1)
            
            end_btn = find_clickable(page, "div", "End")
            page.evaluate("(el) => el.click()", end_btn)
            time.sleep(1)
            
            print("Trying to click the most recent image for End...")
            page.evaluate("() => { let imgs = Array.from(document.querySelectorAll('img[src*=\"storage\"], img[src*=\"data:\"]')); if (imgs.length > 0) imgs[imgs.length - 1].click(); }")
            time.sleep(1)
            
            # --- PHASE 5: MOTION AND GENERATE ---
            print("STEP 5: Submitting Motion prompt and generating Video...")
            prompt_input.fill("Camera descends smoothly into the glowing water.")
            time.sleep(1)
            
            page.evaluate("(el) => el.click()", create_btn)
            print("SUCCESS! Final Veo generation requested.")

        except Exception as e:
            print("Error connecting or driving browser:", e)

if __name__ == "__main__":
    generate_full_workflow()
