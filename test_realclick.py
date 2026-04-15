import time
from playwright.sync_api import sync_playwright

def test_real_click():
    """Test that the realClick() pattern from the extension actually works on Flow."""
    print("Testing realClick() dispatching pattern on Flow...")
    
    with sync_playwright() as p:
        browser = p.chromium.connect_over_cdp("http://localhost:9222")
        page = browser.contexts[0].pages[0]
        page.bring_to_front()
        time.sleep(2)
        
        # This is the EXACT same realClick implementation from the new flow.js
        test_script = """
        async () => {
            const sleep = ms => new Promise(r => setTimeout(r, ms));
            
            function realClick(el) {
                const rect = el.getBoundingClientRect();
                const x = rect.x + rect.width / 2;
                const y = rect.y + rect.height / 2;
                const commonProps = {
                    bubbles: true, cancelable: true,
                    clientX: x, clientY: y, screenX: x, screenY: y, view: window
                };
                el.dispatchEvent(new PointerEvent("pointerdown", { ...commonProps, pointerId: 1, pointerType: "mouse" }));
                el.dispatchEvent(new MouseEvent("mousedown", commonProps));
                el.dispatchEvent(new PointerEvent("pointerup", { ...commonProps, pointerId: 1, pointerType: "mouse" }));
                el.dispatchEvent(new MouseEvent("mouseup", commonProps));
                el.dispatchEvent(new MouseEvent("click", commonProps));
            }
            
            const results = {};
            
            // 1. Find and click settings chip
            let chip = null;
            document.querySelectorAll('button').forEach(b => {
                const t = b.textContent;
                const r = b.getBoundingClientRect();
                if (r.width > 50 && r.y > window.innerHeight * 0.8 && 
                    (t.includes('Nano') || t.includes('Veo') || t.includes('Video') || t.includes('crop'))) {
                    chip = b;
                }
            });
            
            if (chip) {
                results.chipText = chip.textContent.trim().substring(0, 40);
                realClick(chip);
                await sleep(1000);
                results.chipClicked = true;
            } else {
                results.chipClicked = false;
            }
            
            // 2. Find and click Video tab
            let videoClicked = false;
            document.querySelectorAll('button').forEach(b => {
                const t = b.textContent.trim();
                const r = b.getBoundingClientRect();
                if (r.y > window.innerHeight * 0.5 && r.y < window.innerHeight * 0.95 && t.endsWith('Video')) {
                    realClick(b);
                    videoClicked = true;
                }
            });
            results.videoTabClicked = videoClicked;
            await sleep(1000);
            
            // 3. Close settings
            const el300 = document.elementFromPoint(300, 300);
            if (el300) el300.dispatchEvent(new MouseEvent("click", {bubbles: true, clientX: 300, clientY: 300, view: window}));
            await sleep(1000);
            
            // 4. Read the chip text now to verify mode change
            let currentChip = null;
            document.querySelectorAll('button').forEach(b => {
                const r = b.getBoundingClientRect();
                if (r.width > 50 && r.y > window.innerHeight * 0.8 && 
                    (b.textContent.includes('Nano') || b.textContent.includes('Veo') || b.textContent.includes('Video') || b.textContent.includes('crop'))) {
                    currentChip = b.textContent.trim().substring(0, 40);
                }
            });
            results.chipAfterVideoSwitch = currentChip;
            
            return results;
        }
        """
        
        result = page.evaluate(test_script)
        print("Results:", result)
        
        if result.get('chipAfterVideoSwitch', '').startswith('Video'):
            print("\n✅ SUCCESS! realClick() works — mode switched to Video!")
        else:
            print(f"\n❌ Mode is still: {result.get('chipAfterVideoSwitch')}")
            print("realClick() may not be sufficient. Playwright mouse.click() may be needed.")

if __name__ == "__main__":
    test_real_click()
