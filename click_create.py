import time
from playwright.sync_api import sync_playwright

def click_create():
    with sync_playwright() as p:
        browser = p.chromium.connect_over_cdp("http://localhost:9222")
        page = browser.contexts[0].pages[0]
        page.bring_to_front()
        time.sleep(2)
        
        # From the screenshot, the arrow Create button is exactly at the right side
        # of the "Video x1" chip. Looking at earlier DOM dump:
        # arrow_forwardCreate button is at x=1219, y=918, width=32, height=32
        # So center is at x=1235, y=934
        
        # But first, let me get the exact coordinates right now
        coords = page.evaluate("""() => {
            let btns = Array.from(document.querySelectorAll('button'));
            let results = [];
            for (let b of btns) {
                let t = b.textContent.trim();
                let r = b.getBoundingClientRect();
                if (t.includes('Create') || t.includes('arrow_forward')) {
                    results.push({text: t.substring(0,30), x: r.x, y: r.y, w: r.width, h: r.height, cx: r.x + r.width/2, cy: r.y + r.height/2});
                }
            }
            return results;
        }""")
        print("Create buttons found:", coords)
        
        # Click the arrow_forwardCreate button using exact coordinates
        for btn in coords:
            if 'arrow_forward' in btn['text']:
                print(f"Clicking Create at ({btn['cx']}, {btn['cy']})")
                page.mouse.click(btn['cx'], btn['cy'])
                time.sleep(3)
                break
        
        page.screenshot(path="/Users/madiwal/AI flow automation/steps/step_9_clicked_create.png")
        print("Screenshot saved!")
        
        time.sleep(10)
        page.screenshot(path="/Users/madiwal/AI flow automation/steps/step_10_generating.png")
        print("Generation state screenshot saved!")

if __name__ == "__main__":
    click_create()
