import time
from playwright.sync_api import sync_playwright

def generate_video():
    print("Initiating a pure Video Generation on your screen...")
    with sync_playwright() as p:
        try:
            browser = p.chromium.connect_over_cdp("http://localhost:9222")
            page = browser.contexts[0].pages[0]
            
            if "labs.google" not in page.url:
                page.goto("https://labs.google/fx/tools/flow")
            page.bring_to_front()
            time.sleep(3)
            
            print("Switching to Video Mode...")
            page.evaluate("""() => {
                const chips = Array.from(document.querySelectorAll('button')).filter(b => b.textContent.includes('Nano') || b.textContent.includes('Veo') || b.textContent.includes('Video') || b.textContent.includes('Image'));
                if(chips.length) chips[chips.length-1].click();
            }""")
            time.sleep(1)
            
            page.evaluate("""() => {
                const vid = Array.from(document.querySelectorAll('button')).find(b => b.textContent.includes('Video') && !b.textContent.includes('Frames'));
                if(vid) vid.click();
            }""")
            time.sleep(1)
            
            page.evaluate("() => document.body.click()")
            time.sleep(2)
            
            print("Entering prompt...")
            prompt = "A breathtaking cinematic drone shot flying down into a massive, ancient stepwell glowing with intense neon cyan lighting. Water reflections, incredibly realistic, photorealistic."
            page.evaluate(f"""(prompt) => {{
                let div = document.querySelector('div[contenteditable="true"]');
                if(div) {{
                    div.textContent = "";
                    document.execCommand("insertText", false, prompt);
                    div.dispatchEvent(new Event("input", {{bubbles: true}}));
                }}
            }}""", prompt)
            time.sleep(2)
            
            print("Clicking Create...")
            clicked = page.evaluate("""() => {
                let create = Array.from(document.querySelectorAll('button')).find(b => b.textContent.includes('create') || b.textContent.includes('Create') || b.textContent.includes('Generate'));
                if (!create) {
                    document.querySelectorAll('button').forEach(b => {
                        let r = b.getBoundingClientRect();
                        if (r.bottom > window.innerHeight * 0.8 && r.right > window.innerWidth * 0.5 && b.textContent.length < 5) create = b;
                    });
                }
                if (create) {
                    create.click();
                    return true;
                }
                return false;
            }""")
            
            if clicked:
                print("Video Generation successfully requested! Wait ~3 minutes on your Chrome tab for the output.")
            else:
                print("Failed to find Create button.")
                
        except Exception as e:
            print("Error connecting to Chrome:", e)

if __name__ == "__main__":
    generate_video()
