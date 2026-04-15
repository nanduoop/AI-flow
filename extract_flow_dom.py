import time
from playwright.sync_api import sync_playwright
import json

def extract_dom():
    with sync_playwright() as p:
        print("Connecting to your Chrome instance...")
        try:
            browser = p.chromium.connect_over_cdp("http://localhost:9222")
            
            # Find the Flow tab
            flow_page = None
            for context in browser.contexts:
                for page in context.pages:
                    if "labs.google" in page.url or "flow" in page.url:
                        flow_page = page
                        break
                if flow_page:
                    break
                    
            if not flow_page:
                print("Could not find a Google Flow tab open. Are you sure you are on labs.google/fx/tools/flow?")
                return
                
            print(f"Found Flow tab: {flow_page.url}")
            
            # Extract basic interactive elements
            print("Extracting buttons and inputs...")
            
            # Use JS to map out all buttons, textareas, and setting chips visible
            script = """
            () => {
                const results = { buttons: [], inputs: [], svgs: [] };
                
                document.querySelectorAll('button, div[role="button"], span, div').forEach(el => {
                    const text = el.textContent.trim();
                    const aria = el.getAttribute("aria-label");
                    const rect = el.getBoundingClientRect();
                    
                    // Only care about visible small elements that look like interactive chips
                    if (rect.width > 0 && rect.height > 0 && rect.width < 300) {
                        if ((text && text.length < 30) || aria) {
                            // Only get ones near the bottom or center
                            if (rect.bottom > window.innerHeight * 0.5) {
                                results.buttons.push({
                                    tag: el.tagName,
                                    text: text,
                                    aria: aria,
                                    class: el.className,
                                    x: rect.x, y: rect.y, width: rect.width, height: rect.height
                                });
                            }
                        }
                    }
                });
                
                document.querySelectorAll('textarea, input[type="text"], [contenteditable="true"]').forEach(el => {
                    const rect = el.getBoundingClientRect();
                    results.inputs.push({
                        tag: el.tagName,
                        placeholder: el.getAttribute("placeholder") || "none",
                        contentEditable: el.getAttribute("contenteditable"),
                        class: el.className,
                        x: rect.x, y: rect.y
                    });
                });
                
                return results;
            }
            """
            
            data = flow_page.evaluate(script)
            
            # Save to file
            with open("flow_dom_dump.json", "w") as f:
                json.dump(data, f, indent=2)
                
            print("Successfully extracted DOM to flow_dom_dump.json")
            
        except Exception as e:
            print(f"Error connecting to Chrome: {e}")
            print("Please make sure Chrome is running with --remote-debugging-port=9222")

if __name__ == "__main__":
    extract_dom()
