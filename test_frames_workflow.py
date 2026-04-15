import time
from playwright.sync_api import sync_playwright

run_js = """
async () => {
    const sleep = (ms) => new Promise(r => setTimeout(r, ms));
    const findByText = (tag, text) => {
        const results = [];
        document.querySelectorAll(tag).forEach(el => {
            let r = el.getBoundingClientRect();
            if (el.textContent.trim().toLowerCase().includes(text.toLowerCase()) && r.width > 0) results.push(el);
        });
        return results;
    };
    
    // 1. OPEN SETTINGS
    const chips = findByText("button", "Veo").concat(findByText("button", "Nano Banana")).concat(findByText("button", "Video")).concat(findByText("button", "Image"));
    for (let c of chips) {
        if (c.getBoundingClientRect().bottom > window.innerHeight * 0.5) {
            c.click(); break;
        }
    }
    await sleep(800);
    
    // 2. CLICK 'Video' TAB
    let videoBtn = findByText("button", "Video")[0];
    if (videoBtn) videoBtn.click();
    await sleep(800);
    
    // 3. CLICK 'Frames' SUB-TAB
    let framesBtn = findByText("button", "Frames")[0];
    if (framesBtn) framesBtn.click();
    await sleep(800);
    
    // 4. CLOSE SETTINGS
    document.body.click();
    await sleep(800);
    
    // 5. CLICK 'Start' FRAME BUTTON
    let startBtn = findByText("div", "Start")[0];
    if (startBtn) startBtn.click();
    await sleep(800);
    
    // RETURN WHAT THE DOM LOOKS LIKE NOW
    const interactive = [];
    document.querySelectorAll("button, textarea, input, div[contenteditable='true'], div[role='button']").forEach(el => {
        let r = el.getBoundingClientRect();
        if (r.width > 0 && r.height > 0) {
            interactive.push({
                tag: el.tagName,
                text: el.textContent.substring(0, 30).trim(),
                aria: el.getAttribute("aria-label"),
                placeholder: el.getAttribute("placeholder")
            });
        }
    });
    return interactive;
}
"""

def direct_test():
    with sync_playwright() as p:
        try:
            print("Connecting to Chrome...")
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
                
            print("Evaluating frames workflow...")
            result = page.evaluate(run_js)
            
            # Save dump
            import json
            with open("frames_ui_dump.json", "w") as f:
                json.dump(result, f, indent=2)
            print("Saved interactive elements to frames_ui_dump.json")
            
        except Exception as e:
            print("Failed:", e)

if __name__ == "__main__":
    direct_test()
