import time
from playwright.sync_api import sync_playwright
import json

def explore():
    with sync_playwright() as p:
        try:
            print("Connecting to Chrome on port 9222...")
            browser = p.chromium.connect_over_cdp("http://localhost:9222")
            context = browser.contexts[0]
            
            page = None
            for p_test in context.pages:
                if "labs.google" in p_test.url:
                    page = p_test
                    break
            if not page:
                page = context.new_page()
                page.goto("https://labs.google/fx/tools/flow", timeout=60000)
            else:
                page.bring_to_front()
                time.sleep(2)
                
            print("Running JS to open Frames and click Start...")
            
            script = """
            async () => {
                const sleep = ms => new Promise(r => setTimeout(r, ms));
                
                // Switch to Video > Frames
                const chips = [];
                document.querySelectorAll('button').forEach(c => {
                    if (c.textContent.includes("Veo") || c.textContent.includes("Nano Banana") || c.textContent.includes("Video")) chips.push(c);
                });
                if (chips.length > 0) {
                    chips[chips.length-1].click();
                    await sleep(1000);
                    let videoBtn = Array.from(document.querySelectorAll('button')).find(b => b.textContent.includes("Video"));
                    if(videoBtn) videoBtn.click();
                    await sleep(500);
                    let framesBtn = Array.from(document.querySelectorAll('button')).find(b => b.textContent.includes("Frames"));
                    if(framesBtn) framesBtn.click();
                    await sleep(500);
                    document.body.click(); // close
                    await sleep(500);
                }
                
                // Click Start
                let startBtn = Array.from(document.querySelectorAll('div')).find(d => d.textContent.trim() === "Start");
                if (startBtn) startBtn.click();
                await sleep(1000);
                
                // Now look for images in recent or media
                // Just map all currently clickable elements that contain images or text
                const results = [];
                document.querySelectorAll('button, div[role="button"], img').forEach(el => {
                    const rect = el.getBoundingClientRect();
                    if (rect.width > 20 && rect.height > 20) {
                        results.push({
                            tag: el.tagName,
                            text: el.textContent.trim().substring(0, 30),
                            src: el.tagName === 'IMG' ? el.src.substring(0,50) : null,
                            class: el.className
                        });
                    }
                });
                return results;
            }
            """
            data = page.evaluate(script)
            with open("flow_selection_dump.json", "w") as f:
                json.dump(data, f, indent=2)
            print("Dumped selection state.")
            
        except Exception as e:
            print("Failed:", e)

if __name__ == "__main__":
    explore()
