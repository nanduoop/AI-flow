import time
from playwright.sync_api import sync_playwright

def test_prompt_injection():
    print("Connecting to Chrome on port 9222...")
    with sync_playwright() as p:
        try:
            browser = p.chromium.connect_over_cdp("http://localhost:9222")
            page = browser.contexts[0].pages[0]
            print(f"Connected to page: {page.title()}")
            
            # Find the prompt input
            print("Focusing prompt box...")
            locator = page.locator('div[contenteditable="true"]').first
            locator.focus()
            
            # Select all and delete (safe clear)
            is_mac = "Mac" in page.evaluate("navigator.platform")
            page.keyboard.press("Meta+A" if is_mac else "Control+A")
            page.keyboard.press("Backspace")
            page.wait_for_timeout(100)
            
            test_string = "A cinematic shot of a glowing neon sign reading 'IT WORKS', anamorphic lens, highly detailed, photorealistic."
            print(f"Injecting text: '{test_string}'")
            
            # Inject using playwright's native insert_text which bypasses React's synthetic blocks perfectly
            page.keyboard.insert_text(test_string)
            
            # Space dance to trigger React framework state
            page.keyboard.press("Space")
            page.wait_for_timeout(50)
            page.keyboard.press("Backspace")
            page.wait_for_timeout(50)
            
            # Blur the active element
            page.evaluate("() => { if(document.activeElement) document.activeElement.blur() }")
            print("Checking if 'Prompt needed' is still visible...")
            
            time.sleep(1)
            
            # Verify if Create button is enabled
            create_btn = page.evaluate('''() => {
                const btn = Array.from(document.querySelectorAll('button')).find(b => b.textContent.includes("Create") || b.textContent.includes("arrow_forward"));
                if (!btn) return false;
                return !btn.disabled && btn.getAttribute("aria-disabled") !== "true";
            }''')
            
            if create_btn:
                print("[SUCCESS] The text was successfully registered and the Create Button is ENABLED!")
            else:
                print("[FAILED] The text is there, but the Create button is still disabled.")
            
            print("Done. Look at your Chrome window!")
            
        except Exception as e:
            print("Error connecting to Chrome. Make sure Chrome is running with --remote-debugging-port=9222")
            print(e)

if __name__ == "__main__":
    test_prompt_injection()
