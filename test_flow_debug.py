import time
from playwright.sync_api import sync_playwright

run_js = """
() => {
    const results = [];
    document.querySelectorAll('*').forEach(el => {
        if (el.textContent.includes("16:9")) {
            let r = el.getBoundingClientRect();
            if (r.width > 0) {
                results.push({
                    tag: el.tagName,
                    text: el.textContent.trim(),
                    w: r.width,
                    h: r.height,
                    x: r.x,
                    y: r.y
                });
            }
        }
    });
    return results;
}
"""

def direct_test():
    with sync_playwright() as p:
        try:
            browser = p.chromium.connect_over_cdp("http://localhost:9222")
            page = browser.contexts[0].pages[0]
            print(page.evaluate(run_js))
        except Exception as e:
            print("Failed:", e)

if __name__ == "__main__":
    direct_test()
