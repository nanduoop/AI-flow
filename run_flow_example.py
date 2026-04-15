import time
from playwright.sync_api import sync_playwright

def find_clickable(page, tag, text, exact=False):
    # Finds the deepest element containing text that is visible and has area
    script = """
    (criteria) => {
        let best = null;
        document.querySelectorAll(criteria.tag).forEach(el => {
            let matches = false;
            if (criteria.exact) {
                matches = el.textContent.trim() === criteria.text;
            } else {
                matches = el.textContent.trim().toLowerCase().includes(criteria.text.toLowerCase());
            }
            if (matches) {
                let r = el.getBoundingClientRect();
                if (r.width > 0 && r.height > 0) {
                    if (!best || el.contains(best) === false) best = el;
                }
            }
        });
        return best;
    }
    """
    return page.evaluate_handle(script, {"tag": tag, "text": text, "exact": exact})

def run_example_generation():
    print("==============================================")
    print("Initiating full 'Frames to Video' generation on Google Flow...")
    print("==============================================")
    
    with sync_playwright() as p:
        try:
            browser = p.chromium.connect_over_cdp("http://localhost:9222")
            context = browser.contexts[0]
            
            # Find Flow or open it
            page = None
            for p_test in context.pages:
                if "labs.google/fx/tools/flow" in p_test.url:
                    page = p_test
                    break
            if not page:
                page = context.new_page()
                page.goto("https://labs.google/fx/tools/flow", timeout=60000)
            
            page.bring_to_front()
            time.sleep(3)
            
            print("STEP 1: Switching to Video -> Frames Mode")
            # Click settings chip
            for chip_text in ["Nano Banana", "Veo", "Video", "Image"]:
                chip = find_clickable(page, "button", chip_text)
                is_valid = page.evaluate("(el) => el ? el.getBoundingClientRect().width > 0 : false", chip)
                if is_valid:
                    page.evaluate("(el) => el.click()", chip)
                    time.sleep(1)
                    break
            
            # Click Video tab, then Frames
            video_btn = find_clickable(page, "button", "Video", exact=True)
            page.evaluate("(el) => { if(el) el.click() }", video_btn)
            time.sleep(1)
            
            frames_btn = find_clickable(page, "button", "Frames")
            page.evaluate("(el) => { if(el) el.click() }", frames_btn)
            time.sleep(1)
            
            # Close settings
            page.mouse.click(10, 10)
            time.sleep(1)
            
            print("STEP 2: Generating First Frame...")
            start_btn = find_clickable(page, "div", "Start", exact=True)
            page.evaluate("(el) => { if(el) el.click() }", start_btn)
            time.sleep(1)
            
            # Enter prompt
            prompt_input = page.locator('div[contenteditable="true"]').first
            prompt_input.fill("A neon cyberpunk city street in the rain with glowing signs. Cinematic pan.")
            time.sleep(1)
            
            # Click generate
            create_btn = find_clickable(page, "button", "Create")
            page.evaluate("(el) => { if(el) el.click() }", create_btn)
            print("Waiting for First Frame to generate (this will take 15-30s)...")
            time.sleep(35)
            
            # Click accept/save if needed? Usually Google Flow auto-accepts or you just move to the next.
            # Assuming we can just click "End" now.
            print("STEP 3: Generating Last Frame...")
            end_btn = find_clickable(page, "div", "End", exact=True)
            page.evaluate("(el) => { if(el) el.click() }", end_btn)
            time.sleep(1)
            
            prompt_input.fill("A neon cyberpunk city street at dawn, rain has stopped, sun shining through smoke.")
            time.sleep(1)
            
            create_btn = find_clickable(page, "button", "Create")
            page.evaluate("(el) => { if(el) el.click() }", create_btn)
            print("Waiting for Last Frame to generate...")
            time.sleep(35)
            
            print("STEP 4: Generating Motion (Video)...")
            # Now we set the motion prompt. We might need to click back on the main prompt area.
            prompt_input.fill("Camera smoothly pans up from the street, revealing the massive skyscrapers piercing the clouds.")
            time.sleep(1)
            
            create_btn = find_clickable(page, "button", "Create")
            page.evaluate("(el) => { if(el) el.click() }", create_btn)
            print("Requested final video! Wait for it to finish on your screen.")
            
        except Exception as e:
            print("Error connecting or driving browser:", e)

if __name__ == "__main__":
    run_example_generation()
