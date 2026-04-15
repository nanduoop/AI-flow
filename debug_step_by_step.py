import time
from playwright.sync_api import sync_playwright

def screenshot(page, name, step):
    path = f"/Users/madiwal/AI flow automation/steps/step_{step}_{name}.png"
    page.screenshot(path=path)
    print(f"  📸 Screenshot: step_{step}_{name}.png")

def run():
    with sync_playwright() as p:
        browser = p.chromium.connect_over_cdp("http://localhost:9222")
        page = browser.contexts[0].pages[0]
        if "labs.google" not in page.url:
            page.goto("https://labs.google/fx/tools/flow", timeout=60000)
        page.bring_to_front()
        time.sleep(3)
        
        # Step 0: Current state
        screenshot(page, "current_state", 0)
        
        # Step 1: Find and click the settings chip at bottom
        # The chip contains model info like "Nano Banana" or "Veo"
        print("Step 1: Clicking the settings chip at the bottom of the page...")
        # Find all buttons, get the one closest to bottom-right that contains model info
        chip_info = page.evaluate("""() => {
            let best = null;
            let bestY = 0;
            document.querySelectorAll('button').forEach(b => {
                let r = b.getBoundingClientRect();
                let t = b.textContent;
                if (r.width > 50 && r.y > window.innerHeight * 0.8 && 
                    (t.includes('Nano') || t.includes('Veo') || t.includes('Video') || t.includes('Image') || t.includes('crop'))) {
                    if (r.y > bestY) {
                        bestY = r.y;
                        best = {x: r.x + r.width/2, y: r.y + r.height/2, text: t.trim().substring(0, 40)};
                    }
                }
            });
            return best;
        }""")
        print(f"  Found chip: {chip_info}")
        if chip_info:
            page.mouse.click(chip_info['x'], chip_info['y'])
            time.sleep(2)
        screenshot(page, "after_chip_click", 1)
        
        # Step 2: Find the "Video" tab button and click it using real mouse coordinates
        print("Step 2: Looking for Video tab...")
        video_info = page.evaluate("""() => {
            let results = [];
            document.querySelectorAll('button').forEach(b => {
                let t = b.textContent.trim();
                let r = b.getBoundingClientRect();
                if (t.includes('Video') && r.width > 0 && r.width < 200) {
                    results.push({x: r.x + r.width/2, y: r.y + r.height/2, text: t, w: r.width, h: r.height});
                }
            });
            return results;
        }""")
        print(f"  Found Video buttons: {video_info}")
        
        # Click the Video tab - it should be the one inside the settings popover
        # Usually "videocamVideo" text, in the middle-bottom area
        for v in video_info:
            if 'videocam' in v['text'].lower() or v['text'] == 'videocamVideo':
                print(f"  Clicking Video tab at ({v['x']}, {v['y']})")
                page.mouse.click(v['x'], v['y'])
                time.sleep(2)
                break
        screenshot(page, "after_video_click", 2)
        
        # Step 3: Check what the settings popover shows now
        print("Step 3: Reading current state of settings popover...")
        popover_state = page.evaluate("""() => {
            let results = [];
            document.querySelectorAll('button, div').forEach(el => {
                let r = el.getBoundingClientRect();
                let t = el.textContent.trim();
                // Only elements in the center/bottom area (where settings is)
                if (r.width > 30 && r.width < 300 && r.y > 400 && r.height < 50 && t.length < 40 && t.length > 0) {
                    results.push({tag: el.tagName, text: t, x: Math.round(r.x), y: Math.round(r.y), w: Math.round(r.width), h: Math.round(r.height)});
                }
            });
            return results;
        }""")
        for item in popover_state:
            print(f"  [{item['tag']}] '{item['text']}' at ({item['x']},{item['y']}) {item['w']}x{item['h']}")
        
        # Step 4: Close settings popover  
        print("Step 4: Closing settings...")
        page.mouse.click(300, 300)
        time.sleep(2)
        screenshot(page, "after_close_settings", 4)
        
        # Step 5: Check what mode we're in — read the chip at the bottom again
        print("Step 5: Reading bottom chip to verify mode...")
        chip_now = page.evaluate("""() => {
            let chips = [];
            document.querySelectorAll('button').forEach(b => {
                let r = b.getBoundingClientRect();
                if (r.y > window.innerHeight * 0.8 && r.width > 50) {
                    chips.push({text: b.textContent.trim().substring(0, 50), x: Math.round(r.x), y: Math.round(r.y)});
                }
            });
            return chips;
        }""")
        print(f"  Bottom chips: {chip_now}")
        screenshot(page, "verify_mode", 5)
        
        print("\nDone! Check the /steps/ folder for screenshots of each step.")

if __name__ == "__main__":
    import os
    os.makedirs("/Users/madiwal/AI flow automation/steps", exist_ok=True)
    run()
