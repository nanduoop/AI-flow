import time
from playwright.sync_api import sync_playwright

def generate_video():
    print("Initiating FLAWLESS Video Generation...")
    with sync_playwright() as p:
        browser = p.chromium.connect_over_cdp("http://localhost:9222")
        page = browser.contexts[0].pages[0]
        
        if "labs.google" not in page.url:
            page.goto("https://labs.google/fx/tools/flow", timeout=60000)
        page.bring_to_front()
        time.sleep(3)
        
        print("Switching to Video Mode...")
        script = """
        async () => {
            const sleep = ms => new Promise(r => setTimeout(r, ms));
            // Open Settings
            let chips = [];
            document.querySelectorAll('button').forEach(b => {
                if (b.textContent.includes('Nano') || b.textContent.includes('Veo') || b.textContent.includes('Video') || b.textContent.includes('Image')) {
                    let r = b.getBoundingClientRect();
                    if (r.width > 0 && r.top > window.innerHeight * 0.5) chips.push(b);
                }
            });
            if(chips.length) {
                chips[chips.length-1].click();
                await sleep(1000);
            }
            
            // Click Video tab
            document.querySelectorAll('button').forEach(b => {
                if (b.textContent.trim().toLowerCase() === 'videocamvideo' || b.textContent.includes('videocamVideo')) {
                    b.click();
                }
            });
            await sleep(1000);
            
            // Close settings
            document.body.click();
        }
        """
        page.evaluate(script)
        time.sleep(3)
        
        prompt = "A breathtaking cinematic drone shot flying down into a massive, ancient stepwell glowing with intense neon cyan lighting. Ultra realistic, cinematic lighting, 4k."
        print("Entering prompt...")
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
        page.evaluate("""() => {
            let create = Array.from(document.querySelectorAll('button')).find(b => b.textContent.includes('arrow_forwardCreate') || b.textContent.includes('Create'));
            if(create) create.click();
        }""")
        
        print("Waiting 10s for loading indicator to appear...")
        time.sleep(10)
        
        print("Taking a screenshot to verify!")
        page.screenshot(path="flow_verifying_video.png")
        print("Done. Screenshot saved.")

if __name__ == "__main__":
    generate_video()
