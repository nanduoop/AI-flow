import time
from playwright.sync_api import sync_playwright

run_js = """
async () => {
    // ── Helper ──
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
    let opened = false;
    for (let c of chips) {
        if (c.getBoundingClientRect().bottom > window.innerHeight * 0.5) {
            c.click(); opened = true; break;
        }
    }
    await sleep(800);
    
    // 2. CLICK VIDEO
    let videoBtn = findByText("button", "Video")[0];
    if (videoBtn) videoBtn.click();
    await sleep(800);
    
    // 3. SET 16:9
    let tags = ["button", "div", "span"];
    let ratioSet = false;
    for (let t of tags) {
        let els = findByText(t, "16:9");
        let best = null;
        for (let el of els) {
            let r = el.getBoundingClientRect();
            if (r.width > 0 && r.height > 0) {
                if (!best || el.contains(best) === false) best = el;
            }
        }
        if (best) {
            best.click();
            ratioSet = true;
            break;
        }
    }
    await sleep(800);
    
    // 4. CLOSE SETTINGS
    document.body.click();
    await sleep(500);
    
    // 5. ENTER PROMPT
    let promptDiv = document.querySelector('div[contenteditable="true"]');
    if (promptDiv) {
        promptDiv.textContent = "";
        document.execCommand("insertText", false, "A neon cyberpunk city street in the rain. High fidelity cinematic pan. 4k resolution.");
        promptDiv.dispatchEvent(new Event("input", {bubbles: true}));
    }
    await sleep(800);
    
    // 6. CLICK CREATE
    let createBtn = findByText("button", "create")[0];
    if (!createBtn) {
        // Fallback: look for button at bottom right
        document.querySelectorAll("button").forEach(b => {
            let r = b.getBoundingClientRect();
            if (r.bottom > window.innerHeight * 0.8 && r.right > window.innerWidth * 0.5 && b.querySelector("svg") && b.textContent.length < 5) {
                createBtn = b;
            }
        });
    }
    if (createBtn) createBtn.click();
    
    return {
        openedSettings: opened,
        ratioSet: ratioSet,
        promptFound: !!promptDiv,
        createClicked: !!createBtn
    };
}
"""

def direct_test():
    with sync_playwright() as p:
        print("Connecting to your local Chrome via CDP...")
        try:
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
                
            print("Running JS injection on your Flow tab (same exact logic the extension uses)...")
            result = page.evaluate(run_js)
            print("Action Result:", result)
            
        except Exception as e:
            print("Failed:", e)

if __name__ == "__main__":
    direct_test()
