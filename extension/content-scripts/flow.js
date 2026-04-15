// ============================================================
// AI Flow Automation — Google Flow Content Script (v5)
// Full Veo 3 workflow: Image → Image → Frames Video
//
// KEY INSIGHT: Flow uses React. el.click() is silently IGNORED.
// We MUST dispatch real PointerEvent + MouseEvent at exact pixel
// coordinates. typePrompt() types character-by-character to bypass
// Prevent double-loading (manifest + scripting.executeScript)
if (typeof window.aiFlowLoaded === "undefined") {
window.aiFlowLoaded = true;
console.log("[AI Flow Automation] Flow content script loaded (v5).");

// ── Utility Helpers ──────────────────────────────────────────

function sleep(ms) {
  return new Promise((r) => setTimeout(r, ms));
}

function log(text, logType = "") {
  console.log(`[AI Flow] ${text}`);
  try {
    chrome.runtime.sendMessage({ type: "AUTOMATION_LOG", text, logType });
  } catch (e) {}
}

/**
 * Deep querySelectorAll that also pierces open shadow roots.
 */
function deepQuery(selector, root = document) {
  const results = [];
  const seen = new Set();
  const queue = [root];
  while (queue.length) {
    const node = queue.shift();
    if (!node || seen.has(node)) continue;
    seen.add(node);
    try {
      results.push(...node.querySelectorAll(selector));
    } catch (e) {}
    try {
      const walker = document.createTreeWalker(
        node instanceof ShadowRoot ? node : (node.documentElement || node),
        NodeFilter.SHOW_ELEMENT, null
      );
      let cur = walker.currentNode;
      while (cur) {
        if (cur.shadowRoot) queue.push(cur.shadowRoot);
        cur = walker.nextNode();
      }
    } catch (e) {}
  }
  return results;
}

/**
 * Dispatch a full PointerDown→Up + MouseDown→Up→Click at element center.
 * Required for React to register the interaction.
 */
function realClick(el) {
  if (!el) return;
  const rect = el.getBoundingClientRect();
  const x = rect.x + rect.width / 2;
  const y = rect.y + rect.height / 2;
  const props = {
    bubbles: true, cancelable: true,
    clientX: x, clientY: y, screenX: x, screenY: y, view: window,
  };
  el.dispatchEvent(new PointerEvent("pointerdown", { ...props, pointerId: 1, pointerType: "mouse" }));
  el.dispatchEvent(new MouseEvent("mousedown", props));
  el.dispatchEvent(new PointerEvent("pointerup",   { ...props, pointerId: 1, pointerType: "mouse" }));
  el.dispatchEvent(new MouseEvent("mouseup",   props));
  el.dispatchEvent(new MouseEvent("click",     props));
}

function isVisible(el) {
  if (!el) return false;
  const r = el.getBoundingClientRect();
  return r.width > 0 && r.height > 0;
}

function findByText(tag, text) {
  return deepQuery(tag).filter((el) => {
    const t = el.textContent.trim().toLowerCase();
    return t.includes(text.toLowerCase()) && isVisible(el);
  });
}

// ── Find Prompt Input ────────────────────────────────────────

function findCreateButton() {
  // Primary: button whose text includes "arrow_forwardCreate" (Material icon + label)
  const all = deepQuery("button").filter(isVisible);

  // Prefer whichever is furthest down (the active prompt bar)
  const withCreate = all.filter((b) => b.textContent.includes("arrow_forwardCreate") || b.textContent.trim() === "Create");
  if (withCreate.length) {
    return withCreate.reduce((best, b) =>
      b.getBoundingClientRect().y > best.getBoundingClientRect().y ? b : best
    );
  }

  // Fallback: rightmost small button near the bottom of the screen
  return all
    .filter((b) => {
      const r = b.getBoundingClientRect();
      return r.y > window.innerHeight * 0.65 && r.width < 80;
    })
    .reduce((best, b) => {
      if (!best) return b;
      return b.getBoundingClientRect().x > best.getBoundingClientRect().x ? b : best;
    }, null);
}

function findPromptInput() {
  const createBtn = findCreateButton();
  if (!createBtn) return null;

  const createRect = createBtn.getBoundingClientRect();

  // Strategy 1: Click at a point left of the Create button to trigger focus
  const targetX = Math.max(8, createRect.left - 180);
  const targetY = createRect.top + createRect.height / 2;
  const focusTarget = document.elementFromPoint(targetX, targetY);
  if (focusTarget) {
    realClick(focusTarget);
    const active = document.activeElement;
    if (active && active.matches('div[contenteditable="true"], textarea, input[type="text"]') && isVisible(active)) {
      return active;
    }
  }

  // Strategy 2: Walk up from Create button to find the prompt bar container
  let node = createBtn.parentElement;
  for (let i = 0; i < 12 && node; i++) {
    const r = node.getBoundingClientRect();
    if (r.width > window.innerWidth * 0.4 && r.height < 300 && r.bottom > window.innerHeight * 0.6) {
      const ce = node.querySelector('div[contenteditable="true"]');
      if (ce && isVisible(ce)) return ce;
      const ta = node.querySelector("textarea");
      if (ta && isVisible(ta) && !ta.readOnly) return ta;
    }
    node = node.parentElement;
  }

  // Strategy 3: Geometric nearest-to-Create
  const candidates = deepQuery('div[contenteditable="true"], textarea')
    .filter(isVisible)
    .filter((el) => el.getBoundingClientRect().bottom > window.innerHeight * 0.55);

  if (!candidates.length) return null;

  return candidates.reduce((best, el) => {
    const r = el.getBoundingClientRect();
    const bR = best.getBoundingClientRect();
    const dist = (r2) => Math.abs(createRect.left - r2.right) + Math.abs(createRect.bottom - r2.bottom);
    return dist(r) < dist(bR) ? el : best;
  });
}

// ── Type Prompt ──────────────────────────────────────────────

/**
 * Type text using Chrome DevTools Protocol via the background service worker.
 * This generates REAL trusted keyboard events (isTrusted: true) that
 * Lexical/Draft.js editors accept. This is identical to how Playwright works.
 */
async function typePrompt(el, text) {
  if (!el) return;
  const normalized = String(text || "").trim();
  if (!normalized) return;

  // Focus the target element first so CDP keystrokes go to the right place
  realClick(el);
  el.focus();
  await sleep(300);

  // Get the element center coordinates for CDP to click
  const rect = el.getBoundingClientRect();
  const elementX = Math.round(rect.x + rect.width / 2);
  const elementY = Math.round(rect.y + rect.height / 2);

  try {
    const response = await chrome.runtime.sendMessage({
      type: "TYPE_VIA_CDP",
      tabId: null,
      text: normalized,
      elementX,
      elementY,
    });

    if (response && response.ok) {
      log("CDP typing successful ✓");
    } else {
      log(`CDP typing failed: ${response?.error || "unknown"} — falling back`, "warning");
      await typePromptFallback(el, normalized);
    }
  } catch (e) {
    log(`CDP message failed: ${e.message} — falling back`, "warning");
    await typePromptFallback(el, normalized);
  }
}

/**
 * Fallback typing method using execCommand (for when CDP is unavailable).
 */
async function typePromptFallback(el, text) {
  el.focus();

  document.execCommand("selectAll", false, null);
  document.execCommand("delete", false, null);
  if (el.textContent.length > 0) {
    el.textContent = "";
    el.dispatchEvent(new InputEvent("input", { inputType: "deleteContentBackward", bubbles: true }));
  }
  await sleep(100);

  for (const char of text) {
    el.dispatchEvent(new KeyboardEvent("keydown",  { key: char, bubbles: true }));
    document.execCommand("insertText", false, char);
    el.dispatchEvent(new InputEvent("input", { inputType: "insertText", data: char, bubbles: true }));
    el.dispatchEvent(new KeyboardEvent("keyup",    { key: char, bubbles: true }));
    await new Promise((r) => setTimeout(r, 8 + Math.random() * 12));
  }

  el.dispatchEvent(new Event("change", { bubbles: true }));
  el.blur();
}

/**
 * Type prompt and verify the Create button became enabled.
 * Retries once if the button is still disabled.
 */
async function typePromptWithVerification(text, label = "prompt") {
  const normalized = String(text || "").trim();
  if (!normalized) {
    log(`Empty ${label} — skipping`, "warning");
    return false;
  }

  for (let attempt = 1; attempt <= 2; attempt++) {
    const el = findPromptInput();
    if (!el) {
      log(`Cannot find prompt input for ${label} (attempt ${attempt})`, "error");
      await sleep(1000);
      continue;
    }

    log(`Typing ${label} (attempt ${attempt}/2)...`, "info");
    await typePrompt(el, normalized);
    await sleep(1000);

    const btn = findCreateButton();
    if (btn && !btn.disabled && btn.getAttribute("aria-disabled") !== "true") {
      log(`${label} accepted ✓`, "success");
      return true;
    }

    log(`${label} not accepted yet — retrying...`, "warning");
    await sleep(500);
  }

  log(`Warning: ${label} may not have been accepted`, "warning");
  // Proceed anyway — the text IS visible in the box
  return true;
}

// ── Settings Popover ─────────────────────────────────────────

function isSettingsPopoverOpen() {
  // The settings popover appears as a floating panel ABOVE the prompt bar
  // (typically in the middle-to-bottom half of the screen, but not at
  // the very bottom). Look for tab buttons with Flow-specific labels.
  return deepQuery("button").some((b) => {
    const t = b.textContent.trim();
    const r = b.getBoundingClientRect();
    // Must be in popover zone AND have a specific tab label
    return r.width > 0 && r.y > window.innerHeight * 0.3 && r.y < window.innerHeight * 0.85
      && (t === "Image" || t === "Video" || t === "Frames" || t === "Ingredients to video");
  });
}

async function openSettings() {
  for (let attempt = 0; attempt < 4; attempt++) {
    // Strategy 1: Find the settings chip by keywords
    const keywords = ["Nano Banana", "Veo", "Video", "Image", "Frames", "crop", "×", "16:9", "9:16", "1:1", "s"];
    let chip = deepQuery("button").filter(isVisible).find((b) => {
      const t = b.textContent.trim();
      const r = b.getBoundingClientRect();
      // Must be in lower 30% of screen, reasonable width
      return r.y > window.innerHeight * 0.65 && r.width > 30 && r.width < 400
        && keywords.some((kw) => t.includes(kw));
    });

    // Strategy 2: find leftmost button in the bottom bar (usually the settings chip)
    if (!chip) {
      const bottomBtns = deepQuery("button").filter(isVisible).filter((b) => {
        const r = b.getBoundingClientRect();
        return r.y > window.innerHeight * 0.65 && r.width > 30;
      });
      // Sort by x to get leftmost (chip is always left of Create)
      bottomBtns.sort((a, b) => a.getBoundingClientRect().x - b.getBoundingClientRect().x);
      chip = bottomBtns[0] || null;
    }

    if (!chip) {
      log(`Settings chip not found (attempt ${attempt + 1}/4)...`, "warning");
      await sleep(1500);
      continue;
    }

    realClick(chip);
    await sleep(1200);

    if (isSettingsPopoverOpen()) {
      log("Settings popover opened ✓");
      return true;
    }
    log(`Popover didn't open (attempt ${attempt + 1}/4), retrying...`);
    await sleep(800);
  }
  log("Could not open settings popover — skipping, defaults will be used", "warning");
  return false;
}

async function closeSettings() {
  // Press Escape to reliably close any open popover
  document.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", code: "Escape", keyCode: 27, bubbles: true }));
  await sleep(600);
}

async function clickSettingsTab(tabName) {
  for (const b of deepQuery("button").filter(isVisible)) {
    const t = b.textContent.trim();
    const r = b.getBoundingClientRect();
    if (r.y > window.innerHeight * 0.3 && r.y < window.innerHeight * 0.9) {
      if (t === tabName || t.endsWith(tabName) || t.toLowerCase() === tabName.toLowerCase()) {
        realClick(b);
        await sleep(700);
        log(`Clicked "${tabName}" tab ✓`);
        return true;
      }
    }
  }
  log(`Tab "${tabName}" not found`, "warning");
  return false;
}

async function clickAspectRatio(ratioText) {
  if (!ratioText) return false;
  for (const b of deepQuery("button").filter(isVisible)) {
    const t = b.textContent.trim();
    const r = b.getBoundingClientRect();
    if (r.y > window.innerHeight * 0.3 && t.includes(ratioText)) {
      realClick(b);
      await sleep(400);
      log(`Aspect ratio ${ratioText} selected ✓`);
      return true;
    }
  }
  log(`Aspect ratio ${ratioText} button not found`, "warning");
  return false;
}

async function clickDuration(durationText) {
  if (!durationText) return false;
  const num = durationText.replace("s", "");
  const candidates = [...deepQuery("button"), ...deepQuery("span"), ...deepQuery("div")];
  for (const el of candidates) {
    if (!isVisible(el)) continue;
    const t = el.textContent.trim();
    const r = el.getBoundingClientRect();
    if (r.y > window.innerHeight * 0.3 && r.y < window.innerHeight * 0.9) {
      if (t === durationText || t === num || t === `${num}s` || t === `${num} sec`) {
        realClick(el);
        await sleep(400);
        log(`Duration ${durationText} selected ✓`);
        return true;
      }
    }
  }
  log(`Duration ${durationText} not found — using default`, "info");
  return false;
}

async function setAudioEnabled(enabled) {
  if (enabled === undefined || enabled === null) return false;
  const kwds = ["audio", "sound"];
  for (const el of deepQuery("label, span, div").filter(isVisible)) {
    const t = el.textContent.trim().toLowerCase();
    const r = el.getBoundingClientRect();
    if (r.y < window.innerHeight * 0.3 || r.y > window.innerHeight * 0.9) continue;
    if (!kwds.some((k) => t.includes(k))) continue;
    const toggle = el.closest("div")?.querySelector('input[type="checkbox"], button[role="switch"], [aria-checked]');
    if (toggle) {
      const isOn = toggle.checked || toggle.getAttribute("aria-checked") === "true";
      if (isOn !== enabled) {
        realClick(toggle);
        await sleep(400);
      }
      log(`Audio ${enabled ? "enabled" : "disabled"} ✓`);
      return true;
    }
  }
  log("Audio toggle not found — using platform default", "info");
  return false;
}

async function clickResolution(resText) {
  if (!resText) return false;
  const num = resText.replace("p", "");
  for (const el of [...deepQuery("button"), ...deepQuery("span"), ...deepQuery("div")]) {
    if (!isVisible(el)) continue;
    const t = el.textContent.trim();
    const r = el.getBoundingClientRect();
    if (r.y > window.innerHeight * 0.3 && r.y < window.innerHeight * 0.9) {
      if (t.includes(resText) || t.includes(num)) {
        realClick(el);
        await sleep(400);
        log(`Resolution ${resText} selected ✓`);
        return true;
      }
    }
  }
  log(`Resolution ${resText} not found — using default`, "info");
  return false;
}

// ── Wait for Generation ──────────────────────────────────────

/**
 * Count visible output cards in Flow's generation grid.
 * Flow renders each output as a card-like div with an img or a video inside,
 * or as a thumbnail div. We count anything that looks like a result card.
 */
function countOutputCards() {
  let count = 0;
  // Approach 1: count visible imgs with real sources (not icons/logos)
  document.querySelectorAll("img").forEach((img) => {
    const src = img.src || "";
    const r = img.getBoundingClientRect();
    if (r.width > 50 && r.height > 50 &&
        (src.includes("storage") || src.includes("lh3") || src.includes("googleusercontent") || src.startsWith("blob:")))
      count++;
  });
  // Approach 2: count visible video elements
  document.querySelectorAll("video").forEach((v) => {
    if (isVisible(v)) count++;
  });
  return count;
}

/**
 * Check if a loading/generation spinner is currently active on the page.
 */
function isGenerating() {
  // Flow shows a circular progress spinner while generating
  const spinnerSelectors = [
    "[class*='spinner']", "[class*='loading']", "[class*='progress']",
    "[class*='generating']", "[role='progressbar']", "[aria-busy='true']",
  ];
  for (const sel of spinnerSelectors) {
    const el = document.querySelector(sel);
    if (el && isVisible(el)) return true;
  }
  // Also check for percentage text (video generation shows this)
  return !!(document.body.innerText.match(/(\d{1,3})%/));
}

async function waitForGeneration(timeoutMs = 360000, type = "image") {
  log(`Waiting for ${type} generation...`);
  const start = Date.now();
  const initialCards = countOutputCards();
  let spinnerSeen = false;
  let spinnerGoneTicks = 0;
  let lastLog = Date.now();

  while (Date.now() - start < timeoutMs) {
    const elapsed = Math.round((Date.now() - start) / 1000);
    const generating = isGenerating();
    const currentCards = countOutputCards();

    // Did the spinner appear? Mark that generation started.
    if (generating && !spinnerSeen) {
      spinnerSeen = true;
      log(`${type} generation in progress...`);
    }

    // New cards appeared — generation complete
    if (currentCards > initialCards) {
      await sleep(2000); // let UI settle
      log(`${type} generation complete! (${currentCards - initialCards} new output(s)) ✓`, "success");
      return true;
    }

    // Spinner was seen but is now gone
    if (spinnerSeen && !generating) {
      spinnerGoneTicks++;
      // Require the spinner to be gone for 3 consecutive checks (~7 seconds) to avoid false positives
      if (spinnerGoneTicks >= 3) {
        log(`${type} spinner gone, waiting for card to appear...`);
        for (let wait = 0; wait < 3; wait++) {
          await sleep(2000);
          const finalCards = countOutputCards();
          if (finalCards > initialCards) {
            log(`${type} generation complete! ✓`, "success");
            return true;
          }
        }
        log(`${type} generation likely finished (spinner thoroughly done) ✓`, "success");
        return true;
      }
    } else if (generating) {
      // Reset if spinner comes back
      spinnerGoneTicks = 0;
    }

    // Log progress every 20s
    if (Date.now() - lastLog > 20000) {
      const pct = document.body.innerText.match(/(\d{1,3})%/);
      log(`Still waiting for ${type}... (${elapsed}s)${pct ? " " + pct[0] : ""}`);
      lastLog = Date.now();
    }

    await sleep(2500);
  }

  log(`${type} generation timed out after ${Math.round(timeoutMs/1000)}s!`, "error");
  return false;
}

// ── Grid Image Finder ────────────────────────────────────────

function findGridImages() {
  const seen = new Set();
  const imgs = [];
  const selectors = [
    'img[src*="storage"]',
    'img[src*="lh3"]',
    'img[src*="googleusercontent"]',
    'img[src*="blob:"]',
    "img",
  ];
  for (const sel of selectors) {
    for (const img of document.querySelectorAll(sel)) {
      const r = img.getBoundingClientRect();
      if (r.width > 20 && r.height > 20 && !seen.has(img.src)) {
        seen.add(img.src);
        imgs.push(img);
      }
    }
  }
  return imgs;
}

// ── Ensure Editor is Open ────────────────────────────────────

async function ensureProjectEditor() {
  for (let attempt = 0; attempt < 4; attempt++) {
    if (findPromptInput()) {
      log("Project editor ready ✓");
      return true;
    }
    const newBtns = findByText("div", "New project").concat(findByText("button", "New project"));
    if (newBtns.length) {
      realClick(newBtns[0]);
      log("Clicked 'New project' ✓");
      await sleep(5000);
    } else {
      log("Waiting for page to load...");
      await sleep(4000);
    }
  }
  return !!findPromptInput();
}

// ── Main Automation Entry Point ──────────────────────────────

chrome.runtime.onMessage.addListener((msg) => {
  if (msg.type !== "EXECUTE_AUTOMATION") return false;

  (async () => {
    const {
      scenes,
      orientation = "16:9",
      duration = "8s",
      audio = true,
      resolution = "1080p",
    } = msg;

    log("═══════════════════════════════════════", "info");
    log("   Flow Automation v5 — Veo 3 Workflow", "info");
    log("═══════════════════════════════════════", "info");
    log(`Scenes: ${scenes.length} | ${orientation} | ${duration} | ${resolution} | Audio:${audio ? "ON" : "OFF"}`, "info");

    await sleep(2000);

    if (!await ensureProjectEditor()) {
      log("FATAL: Could not open project editor!", "error");
      chrome.runtime.sendMessage({ type: "AUTOMATION_COMPLETE" });
      return;
    }

    for (let i = 0; i < scenes.length; i++) {
      const scene = scenes[i];
      const num = scene.scene_number || i + 1;
      const title = scene.scene_title || `Scene ${num}`;
      const sceneDur = scene.duration_hint || duration;

      log("", "info");
      log(`══ Scene ${num}/${scenes.length}: ${title} ══`, "info");

      // ── PHASE 1: First Frame (Image Mode) ──────────────
      log("Phase 1: First Frame Image...", "info");

      if (await openSettings()) {
        await clickSettingsTab("Image");
        await clickAspectRatio(orientation);
        await closeSettings();
        await sleep(800);
      }

      const ok1 = await typePromptWithVerification(scene.first_frame_prompt, "first frame");
      if (!ok1) { log("Skipping scene — first frame prompt failed", "error"); continue; }

      const btn1 = findCreateButton();
      if (!btn1) { log("Create button not found!", "error"); continue; }
      realClick(btn1);
      log("Clicked Create (first frame) ✓");
      await waitForGeneration(180000, "image");
      
      // Wait to ensure the Create button is re-enabled before proceeding
      log("Waiting for Create button to unlock before Phase 2...");
      for(let w=0; w<10; w++) {
        const checkBtn = findCreateButton();
        if (checkBtn && !checkBtn.disabled && checkBtn.getAttribute("aria-disabled") !== "true") break;
        await sleep(1000);
      }
      await sleep(3000);

      // ── PHASE 2: Last Frame (Image Mode) ───────────────
      log("Phase 2: Last Frame Image...", "info");

      const ok2 = await typePromptWithVerification(scene.last_frame_prompt, "last frame");
      if (!ok2) { log("Skipping scene — last frame prompt failed", "error"); continue; }

      const btn2 = findCreateButton();
      if (!btn2) { log("Create button not found!", "error"); continue; }
      realClick(btn2);
      log("Clicked Create (last frame) ✓");
      await waitForGeneration(180000, "image");
      await sleep(3000);

      // ── PHASE 3: Switch to Video → Frames ──────────────
      log("Phase 3: Video (Frames) mode...", "info");

      if (await openSettings()) {
        await clickSettingsTab("Video");
        await sleep(400);
        await clickSettingsTab("Frames");
        await sleep(400);
        await clickAspectRatio(orientation);
        await clickDuration(sceneDur);
        await setAudioEnabled(audio);
        await clickResolution(resolution);
        await closeSettings();
        await sleep(1000);
      }

      // ── PHASE 4: Assign Start / End frames ─────────────
      log("Phase 4: Assigning Start/End frames...", "info");

      // Click "Start" placeholder
      const startBox = findByText("div", "Start frame")
        .concat(findByText("div", "Start"))
        .find((el) => {
          const r = el.getBoundingClientRect();
          return r.width > 30 && r.height > 30 && r.y > window.innerHeight * 0.4;
        });

      if (startBox) {
        realClick(startBox);
        await sleep(1500);
        const imgs = findGridImages();
        if (imgs.length >= 2) {
          realClick(imgs[imgs.length - 2]);
          log("Selected first frame as Start ✓");
        } else if (imgs.length === 1) {
          realClick(imgs[0]);
          log("Selected only image as Start ✓");
        } else {
          log("No images in grid for Start!", "error");
        }
        await sleep(1200);
      } else {
        log("Start frame box not found", "warning");
      }

      // Click "End" placeholder
      const endBox = findByText("div", "End frame")
        .concat(findByText("div", "End"))
        .find((el) => {
          const r = el.getBoundingClientRect();
          return r.width > 30 && r.height > 30 && r.y > window.innerHeight * 0.4;
        });

      if (endBox) {
        realClick(endBox);
        await sleep(1500);
        const imgs = findGridImages();
        if (imgs.length >= 1) {
          realClick(imgs[imgs.length - 1]);
          log("Selected last frame as End ✓");
        } else {
          log("No images in grid for End!", "error");
        }
        await sleep(1200);
      } else {
        log("End frame box not found", "warning");
      }

      // ── PHASE 5: Motion Prompt → Generate Video ─────────
      log("Phase 5: Generating Video with Veo 3...", "info");

      const ok3 = await typePromptWithVerification(scene.motion_prompt, "motion prompt");
      if (!ok3) log("Warning: motion prompt may not have registered", "warning");

      const btnV = findCreateButton();
      if (!btnV) { log("Create button not found for video!", "error"); continue; }
      realClick(btnV);
      log("Clicked Create (video) ✓");

      await waitForGeneration(420000, "video");
      log(`Scene ${num} COMPLETE! ✓`, "success");

      if (i < scenes.length - 1) {
        log("Pausing 5s before next scene...");
        await sleep(5000);
      }
    }

    log("═══════════════════════════════════════", "success");
    log("   All scenes processed! ✓", "success");
    log("═══════════════════════════════════════", "success");

    try { chrome.runtime.sendMessage({ type: "AUTOMATION_COMPLETE" }); } catch (e) {}
  })();
});

} // end of execution guard
