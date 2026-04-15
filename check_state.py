import time
from playwright.sync_api import sync_playwright

def check():
    with sync_playwright() as p:
        browser = p.chromium.connect_over_cdp("http://localhost:9222")
        page = browser.contexts[0].pages[0]
        page.bring_to_front()
        time.sleep(2)
        page.screenshot(path="/Users/madiwal/AI flow automation/steps/current_state.png")
        print("Screenshot saved. URL:", page.url)
        
        # Check bottom chip
        chip = page.evaluate("""() => {
            let result = null;
            document.querySelectorAll('button').forEach(b => {
                let r = b.getBoundingClientRect();
                if (r.width > 50 && r.y > window.innerHeight * 0.8) {
                    let t = b.textContent;
                    if (t.includes('Nano') || t.includes('Veo') || t.includes('Video') || t.includes('Image') || t.includes('crop'))
                        result = t.trim().substring(0, 50);
                }
            });
            return result;
        }""")
        print("Bottom chip text:", chip)

if __name__ == "__main__":
    check()
