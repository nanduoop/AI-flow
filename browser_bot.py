import os
import re
import time
from playwright.sync_api import sync_playwright
from rich.console import Console

console = Console()


def _real_click_js(page, element_handle):
    """Dispatch a full pointer event sequence on a React element via JS."""
    page.evaluate("""(el) => {
        const rect = el.getBoundingClientRect();
        const x = rect.x + rect.width / 2;
        const y = rect.y + rect.height / 2;
        const props = { bubbles: true, cancelable: true, clientX: x, clientY: y, screenX: x, screenY: y, view: window };
        el.dispatchEvent(new PointerEvent("pointerdown", { ...props, pointerId: 1, pointerType: "mouse" }));
        el.dispatchEvent(new MouseEvent("mousedown", props));
        el.dispatchEvent(new PointerEvent("pointerup", { ...props, pointerId: 1, pointerType: "mouse" }));
        el.dispatchEvent(new MouseEvent("mouseup", props));
        el.dispatchEvent(new MouseEvent("click", props));
    }""", element_handle)


def _find_clickable(page, tag, text, exact=False):
    """Find the deepest visible element containing text via in-page JS."""
    script = """
    (criteria) => {
        let best = null;
        document.querySelectorAll(criteria.tag).forEach(el => {
            let matches = false;
            if (criteria.exact) {
                matches = el.textContent.trim() === criteria.text;
            } else {
                matches = el.textContent.trim().toLowerCase().includes(criteria.text.toLowerCase());
            }
            if (matches) {
                let r = el.getBoundingClientRect();
                if (r.width > 0 && r.height > 0) {
                    if (!best || el.contains(best) === false) best = el;
                }
            }
        });
        return best;
    }
    """
    return page.evaluate_handle(script, {"tag": tag, "text": text, "exact": exact})


def _type_prompt(page, text):
    """Type into the prompt input using Playwright's keyboard events.
    Handles both div[role="textbox"] and legacy contenteditable divs."""
    
    # Try to find the new role="textbox" element first
    locator = page.locator('div[role="textbox"]').first
    
    # Fallback to contenteditable if role="textbox" not found
    if page.evaluate("() => !document.querySelector('div[role=\"textbox\"]')"):
        locator = page.locator('div[contenteditable="true"]').first
    
    locator.click()
    locator.focus()
    
    # Select all and clear
    is_mac = "Mac" in page.evaluate("navigator.platform")
    page.keyboard.press("Meta+A" if is_mac else "Control+A")
    page.keyboard.press("Backspace")
    page.wait_for_timeout(100)
    
    # Insert the text using JavaScript for better compatibility with React
    page.evaluate(f"""(text) => {{
        const el = document.querySelector('div[role="textbox"]') || document.querySelector('div[contenteditable="true"]');
        if (el) {{
            el.textContent = text;
            el.dispatchEvent(new InputEvent('input', {{ inputType: 'insertText', data: text, bubbles: true }}));
            el.dispatchEvent(new Event('change', {{ bubbles: true }}));
        }}
    }}""", text)
    
    page.wait_for_timeout(100)


def _wait_for_generation(page, timeout_s=120, gen_type="image"):
    """Wait for generation to complete by watching for percentage indicators."""
    console.print(f"  Waiting for {gen_type} generation (up to {timeout_s}s)...")
    start = time.time()
    started = False

    while time.time() - start < timeout_s:
        body_text = page.evaluate("() => document.body.innerText")
        pct = re.search(r"(\d{1,3})%", body_text)
        
        if pct and not started:
            started = True
            console.print(f"  Generation started ({pct.group(0)})...")

        if started:
            pct_now = re.search(r"(\d{1,3})%", page.evaluate("() => document.body.innerText"))
            if not pct_now:
                time.sleep(3)
                console.print(f"  [green]{gen_type.title()} generation complete![/green]")
                return True
            elapsed = int(time.time() - start)
            if elapsed % 15 < 4:
                console.print(f"  Progress: {pct_now.group(0)} ({elapsed}s)...")

        time.sleep(3)

    console.print(f"  [yellow]{gen_type.title()} generation timed out ({timeout_s}s).[/yellow]")
    return False


class BrowserBot:
    """Playwright-based browser automation for Google Flow (Veo 3).
    
    Supports two connection modes:
    - CDP: Connect to an already-running Chrome with --remote-debugging-port=9222
    - Persistent: Launch Chrome with a user data directory to preserve login state
    """

    def __init__(self):
        self.cdp_url = os.getenv("CDP_URL", "http://localhost:9222")
        self.user_data_dir = os.getenv("CHROME_USER_DATA_DIR")
        self.executable_path = os.getenv("CHROME_EXECUTABLE_PATH")
        self.playwright = None
        self.browser = None
        self.page = None

    def start(self):
        console.print("[cyan]Starting browser session...[/cyan]")
        self.playwright = sync_playwright().start()
        
        try:
            if self.user_data_dir and self.executable_path:
                console.print(f"Launching persistent context from {self.user_data_dir}")
                self.browser = self.playwright.chromium.launch_persistent_context(
                    user_data_dir=self.user_data_dir,
                    executable_path=self.executable_path,
                    headless=False,
                    args=["--start-maximized"]
                )
            else:
                console.print(f"Connecting to Chrome over CDP at {self.cdp_url}")
                console.print("Make sure you started Chrome with: --remote-debugging-port=9222")
                self.browser = self.playwright.chromium.connect_over_cdp(self.cdp_url)

            # Use the first page or create a new one
            if len(self.browser.pages) > 0:
                self.page = self.browser.pages[0]
            else:
                self.page = self.browser.new_page()
                
        except Exception as e:
            console.print(f"[red]Failed to connect to browser: {e}[/red]")
            console.print("[yellow]Hint: Close all Chrome windows if using launch_persistent_context, "
                          "or ensure Chrome is running with remote debugging if using CDP.[/yellow]")
            exit(1)

    def navigate_to_flow(self):
        """Navigate to Google Flow and wait for the editor to load."""
        console.print("Navigating to Google Flow...")
        
        if "labs.google/fx/tools/flow" not in self.page.url:
            self.page.goto("https://labs.google/fx/tools/flow", timeout=60000)
        
        self.page.bring_to_front()
        time.sleep(5)
        
        # Check for prompt input to confirm editor is ready (look for div[role="textbox"])
        for attempt in range(3):
            has_editor = self.page.evaluate(
                '() => !!document.querySelector(\'div[role="textbox"]\')'
            )
            if has_editor:
                console.print("[green]Flow editor ready ✓[/green]")
                return True
            
            # Try clicking "New project"
            new_proj = _find_clickable(self.page, "div", "New project")
            is_valid = self.page.evaluate("(el) => el ? el.getBoundingClientRect().width > 0 : false", new_proj)
            if is_valid:
                _real_click_js(self.page, new_proj)
                console.print("Clicked 'New project'...")
                time.sleep(5)
            else:
                time.sleep(5)
        
        return False

    def _open_settings(self):
        """Open the settings popover chip."""
        for text in ["Veo", "Nano Banana", "Video", "Image"]:
            chip = _find_clickable(self.page, "button", text)
            is_valid = self.page.evaluate("(el) => el ? el.getBoundingClientRect().width > 0 : false", chip)
            if is_valid:
                _real_click_js(self.page, chip)
                time.sleep(1)
                return True
        return False

    def _click_tab(self, tab_name):
        """Click a settings tab (Image, Video, Frames)."""
        btn = _find_clickable(self.page, "button", tab_name)
        is_valid = self.page.evaluate("(el) => el ? el.getBoundingClientRect().width > 0 : false", btn)
        if is_valid:
            _real_click_js(self.page, btn)
            time.sleep(1)
            return True
        return False

    def _click_duration(self, duration_text):
        """Select duration (4s/6s/8s) in settings popover."""
        duration_num = duration_text.replace("s", "")
        for search_text in [duration_text, f"{duration_num}s", duration_num]:
            btn = _find_clickable(self.page, "button", search_text, exact=True)
            is_valid = self.page.evaluate("(el) => el ? el.getBoundingClientRect().width > 0 : false", btn)
            if is_valid:
                _real_click_js(self.page, btn)
                time.sleep(0.5)
                console.print(f"  Selected {duration_text} duration ✓")
                return True
        console.print(f"  [yellow]Could not find {duration_text} duration button[/yellow]")
        return False

    def _set_audio(self, enabled):
        """Toggle audio on/off in the settings popover."""
        result = self.page.evaluate("""(enabled) => {
            const labels = document.querySelectorAll('label, span, div');
            for (const label of labels) {
                const t = label.textContent.trim().toLowerCase();
                if (t.includes('audio') || t.includes('sound')) {
                    const toggle = label.closest('div')?.querySelector(
                        'input[type="checkbox"], button[role="switch"], [aria-checked]'
                    );
                    if (toggle) {
                        const isChecked = toggle.checked || toggle.getAttribute('aria-checked') === 'true';
                        if (isChecked !== enabled) {
                            toggle.click();
                            return 'toggled';
                        }
                        return 'already_set';
                    }
                }
            }
            return 'not_found';
        }""", enabled)
        
        if result == "toggled":
            console.print(f"  Audio {'enabled' if enabled else 'disabled'} ✓")
        elif result == "already_set":
            console.print(f"  Audio already {'enabled' if enabled else 'disabled'} ✓")
        else:
            console.print(f"  [yellow]Audio toggle not found — using platform default[/yellow]")
        time.sleep(0.5)

    def _click_resolution(self, resolution_text):
        """Select resolution (720p/1080p) in settings popover."""
        result = self.page.evaluate("""(resText) => {
            const rNum = resText.replace('p', '');
            const btns = document.querySelectorAll('button, span, div');
            for (const b of btns) {
                const t = b.textContent.trim();
                const r = b.getBoundingClientRect();
                if (r.width > 0 && r.y > window.innerHeight * 0.5) {
                    if (t.includes(resText) || t.includes(rNum)) {
                        b.click();
                        return true;
                    }
                }
            }
            return false;
        }""", resolution_text)
        
        if result:
            console.print(f"  Selected {resolution_text} resolution ✓")
        else:
            console.print(f"  [yellow]Could not find {resolution_text} — using default[/yellow]")
        time.sleep(0.5)

    def _close_settings(self):
        """Close settings popover by clicking empty space."""
        self.page.mouse.click(10, 10)
        time.sleep(1)

    def _click_create(self):
        """Find and click the Create button."""
        create_btn = _find_clickable(self.page, "button", "Create")
        is_valid = self.page.evaluate("(el) => el ? el.getBoundingClientRect().width > 0 : false", create_btn)
        if is_valid:
            _real_click_js(self.page, create_btn)
            return True
        return False

    def generate_video(self, scene, orientation="16:9", duration="8s",
                       audio=True, resolution="1080p"):
        """Execute the full Frames-to-Video workflow for one scene on Google Flow.
        
        Workflow:
        1. Switch to Image mode → generate first frame
        2. Generate last frame
        3. Switch to Video → Frames mode (with duration/audio/resolution)
        4. Assign Start/End frames from grid
        5. Enter motion prompt → generate video
        """
        scene_num = scene.get("scene_number", "?")
        scene_title = scene.get("scene_title", f"Scene {scene_num}")
        scene_duration = scene.get("duration_hint", duration)
        
        console.print(f"\n[bold cyan]══ Scene {scene_num}: {scene_title} ══[/bold cyan]")
        console.print(f"   Duration: {scene_duration} | Audio: {scene.get('audio_hint', 'default')}")

        # ── PHASE 1: First Frame (Image Mode) ────────────────
        console.print("[cyan]Phase 1: Generating First Frame Image...[/cyan]")
        
        self._open_settings()
        self._click_tab("Image")
        self._close_settings()
        
        _type_prompt(self.page, scene["first_frame_prompt"])
        console.print(f'  Prompt: "{scene["first_frame_prompt"][:80]}..."')
        time.sleep(1)
        
        if self._click_create():
            console.print("  Clicked Create ✓")
        else:
            console.print("  [red]Create button not found![/red]")
            return False
        
        _wait_for_generation(self.page, timeout_s=120, gen_type="image")
        time.sleep(3)

        # ── PHASE 2: Last Frame (Image Mode) ─────────────────
        console.print("[cyan]Phase 2: Generating Last Frame Image...[/cyan]")
        
        _type_prompt(self.page, scene["last_frame_prompt"])
        console.print(f'  Prompt: "{scene["last_frame_prompt"][:80]}..."')
        time.sleep(1)
        
        if self._click_create():
            console.print("  Clicked Create ✓")
        else:
            console.print("  [red]Create button not found![/red]")
            return False
        
        _wait_for_generation(self.page, timeout_s=120, gen_type="image")
        time.sleep(3)

        # ── PHASE 3: Switch to Video → Frames ────────────────
        console.print("[cyan]Phase 3: Switching to Video → Frames mode...[/cyan]")
        
        self._open_settings()
        self._click_tab("Video")
        time.sleep(0.5)
        self._click_tab("Frames")
        time.sleep(0.5)
        
        # Apply Veo 3 settings
        console.print("  Applying Veo 3 settings...")
        self._click_duration(scene_duration)
        self._set_audio(audio)
        self._click_resolution(resolution)
        self._close_settings()
        time.sleep(1)

        # ── PHASE 4: Assign Start/End Frames ─────────────────
        console.print("[cyan]Phase 4: Selecting Start/End frames...[/cyan]")
        
        # Click Start box
        start_btn = _find_clickable(self.page, "div", "Start")
        is_valid = self.page.evaluate("(el) => el ? el.getBoundingClientRect().width > 0 : false", start_btn)
        if is_valid:
            _real_click_js(self.page, start_btn)
            time.sleep(1)
            # Select second-to-last image (first frame)
            self.page.evaluate("""() => {
                const imgs = Array.from(document.querySelectorAll(
                    'img[src*="storage"], img[src*="lh3"], img[src*="googleusercontent"]'
                )).filter(i => { const r = i.getBoundingClientRect(); return r.width > 20 && r.height > 20; });
                if (imgs.length >= 2) imgs[imgs.length - 2].click();
                else if (imgs.length >= 1) imgs[0].click();
            }""")
            console.print("  Selected first frame as Start ✓")
            time.sleep(1)
        
        # Click End box
        end_btn = _find_clickable(self.page, "div", "End")
        is_valid = self.page.evaluate("(el) => el ? el.getBoundingClientRect().width > 0 : false", end_btn)
        if is_valid:
            _real_click_js(self.page, end_btn)
            time.sleep(1)
            # Select last image (last frame)
            self.page.evaluate("""() => {
                const imgs = Array.from(document.querySelectorAll(
                    'img[src*="storage"], img[src*="lh3"], img[src*="googleusercontent"]'
                )).filter(i => { const r = i.getBoundingClientRect(); return r.width > 20 && r.height > 20; });
                if (imgs.length > 0) imgs[imgs.length - 1].click();
            }""")
            console.print("  Selected last frame as End ✓")
            time.sleep(1)

        # ── PHASE 5: Motion Prompt → Generate Video ──────────
        console.print("[cyan]Phase 5: Generating Video with Veo 3...[/cyan]")
        
        _type_prompt(self.page, scene["motion_prompt"])
        console.print(f'  Motion: "{scene["motion_prompt"][:80]}..."')
        time.sleep(1)
        
        if self._click_create():
            console.print("  Clicked Create for video ✓")
        else:
            console.print("  [red]Create button not found![/red]")
            return False
        
        _wait_for_generation(self.page, timeout_s=360, gen_type="video")
        
        console.print(f"[bold green]Scene {scene_num} COMPLETE ✓✓✓[/bold green]")
        return True

    def close(self):
        console.print("Closing browser connection.")
        if self.playwright:
            self.playwright.stop()
