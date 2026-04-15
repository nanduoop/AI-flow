// ============================================================
// AI Flow Automation — Higgsfield Content Script
// Automates the Higgsfield (higgsfield.ai) video generation UI
// ============================================================

console.log("[AI Flow Automation] Higgsfield content script loaded.");

// ── Utility Helpers ──────────────────────────────────────────

function sleep(ms) {
  return new Promise((r) => setTimeout(r, ms));
}

function log(text, logType = "") {
  console.log(`[AI Flow - Higgsfield] ${text}`);
  try {
    chrome.runtime.sendMessage({ type: "AUTOMATION_LOG", text, logType });
  } catch (e) { }
}

async function waitForElement(selector, timeout = 15000, root = document) {
  const start = Date.now();
  while (Date.now() - start < timeout) {
    const el = root.querySelector(selector);
    if (el) return el;
    await sleep(500);
  }
  return null;
}

function findAllByText(tag, text, root = document) {
  const results = [];
  const els = root.querySelectorAll(tag);
  for (const el of els) {
    if (el.textContent.trim().toLowerCase().includes(text.toLowerCase())) {
      results.push(el);
    }
  }
  return results;
}

function findByText(tag, text, root = document) {
  const results = findAllByText(tag, text, root);
  return results.length > 0 ? results[0] : null;
}

function findByAriaLabel(text, root = document) {
  const all = root.querySelectorAll("[aria-label]");
  for (const el of all) {
    if (el.getAttribute("aria-label").toLowerCase().includes(text.toLowerCase())) {
      return el;
    }
  }
  return null;
}

function setNativeValue(el, value) {
  const proto = el.tagName === "TEXTAREA"
    ? window.HTMLTextAreaElement.prototype
    : window.HTMLInputElement.prototype;
  const setter = Object.getOwnPropertyDescriptor(proto, "value")?.set;
  if (setter) setter.call(el, value);
  else el.value = value;
  el.dispatchEvent(new Event("input", { bubbles: true, composed: true }));
  el.dispatchEvent(new Event("change", { bubbles: true, composed: true }));
  el.dispatchEvent(new KeyboardEvent("keyup", { bubbles: true }));
}

async function typeText(el, text) {
  el.focus();
  if (el.tagName === "TEXTAREA" || el.tagName === "INPUT") {
    setNativeValue(el, text);
    return;
  }
  el.textContent = "";
  document.execCommand("selectAll", false, null);
  document.execCommand("insertText", false, text);
  el.dispatchEvent(new Event("input", { bubbles: true, composed: true }));
}

function countGridAssets() {
  const videos = document.querySelectorAll("video");
  const images = document.querySelectorAll('img[src*="blob:"], img[src*="data:"], img[src*="storage"]');
  return videos.length + images.length;
}

// ── Higgsfield-Specific Automation ───────────────────────────

async function setAspectRatio(orientation) {
  log("Attempting to set aspect ratio...");

  const ratioMap = {
    "16:9": ["16:9", "widescreen", "landscape", "horizontal"],
    "9:16": ["9:16", "vertical", "portrait"],
    "1:1": ["1:1", "square"],
  };

  const searchTerms = ratioMap[orientation] || [orientation];

  for (const term of searchTerms) {
    let btn = findByText("button", term) || findByText("span", term) || findByText("div", term);
    if (btn && btn.offsetParent !== null) {
      btn.click();
      log(`Set aspect ratio to ${term}`, "success");
      await sleep(500);
      return true;
    }
  }

  const settingsBtn = findByAriaLabel("settings") || findByAriaLabel("aspect") || findByAriaLabel("ratio");
  if (settingsBtn) {
    settingsBtn.click();
    await sleep(1000);
    for (const term of searchTerms) {
      const option = findByText("button", term) || findByText("span", term);
      if (option) {
        option.click();
        log(`Set aspect ratio to ${term} via settings`, "success");
        await sleep(500);
        return true;
      }
    }
  }

  log("Could not find aspect ratio controls. Set manually if needed.", "error");
  return false;
}

async function findPromptInput() {
  const selectors = [
    'textarea[placeholder*="prompt" i]',
    'textarea[placeholder*="describe" i]',
    'textarea',
    '[contenteditable="true"][role="textbox"]',
    '[contenteditable="true"]',
    'input[type="text"][placeholder*="prompt" i]',
    'input[type="text"]',
  ];

  for (const sel of selectors) {
    const el = document.querySelector(sel);
    if (el && el.offsetParent !== null) return el;
  }

  return await waitForElement("textarea", 10000);
}

async function clickGenerate() {
  const buttonTexts = ["generate", "create", "submit", "go", "make", "run"];

  for (const text of buttonTexts) {
    const btns = findAllByText("button", text);
    for (const btn of btns) {
      if (btn.offsetParent !== null && !btn.disabled) {
        btn.click();
        log(`Clicked "${btn.textContent.trim()}" button`, "success");
        return true;
      }
    }
  }

  const sendBtn = findByAriaLabel("send") || findByAriaLabel("generate") || findByAriaLabel("submit");
  if (sendBtn && sendBtn.offsetParent !== null) {
    sendBtn.click();
    log("Clicked generate via aria-label", "success");
    return true;
  }

  log("Could not find Generate button.", "error");
  return false;
}

async function waitForGeneration(initialAssetCount, timeoutMs = 300000) {
  log("Waiting for generation (up to 5 min)...");
  const startTime = Date.now();
  let lastLog = Date.now();

  while (Date.now() - startTime < timeoutMs) {
    const currentCount = countGridAssets();
    if (currentCount > initialAssetCount) {
      log("New content detected!", "success");
      return true;
    }

    if (Date.now() - lastLog > 30000) {
      const elapsed = Math.round((Date.now() - startTime) / 1000);
      log(`Still waiting... (${elapsed}s elapsed)`);
      lastLog = Date.now();
    }

    await sleep(3000);
  }

  log("Generation timed out after 5 minutes.", "error");
  return false;
}

// ── Main Automation Entry Point ──────────────────────────────

chrome.runtime.onMessage.addListener((msg) => {
  if (msg.type !== "EXECUTE_AUTOMATION") return false;

  (async () => {
    const { scenes, orientation } = msg;

    log("═══ Higgsfield Automation Started ═══", "info");
    log(`Scenes: ${scenes.length} | Orientation: ${orientation}`, "info");

    await sleep(2000);

    await setAspectRatio(orientation);
    await sleep(1000);

    for (let i = 0; i < scenes.length; i++) {
      const scene = scenes[i];
      const sceneNum = scene.scene_number || i + 1;

      log(`\n── Scene ${sceneNum}: ${scene.scene_title || ""} ──`, "info");

      const assetsBefore = countGridAssets();

      log("Looking for prompt input...");
      const promptEl = await findPromptInput();

      if (!promptEl) {
        log("Could not find prompt input! Stopping.", "error");
        return;
      }

      const combinedPrompt = [
        scene.first_frame_prompt,
        `Camera movement and action: ${scene.motion_prompt}`,
        `The scene ends with: ${scene.last_frame_prompt}`,
      ].join(". ");

      await typeText(promptEl, combinedPrompt);
      log("Prompt entered ✓", "success");
      await sleep(1000);

      log("Clicking Generate...");
      const clicked = await clickGenerate();

      if (!clicked) {
        log("Skipping scene — no generate button found.", "error");
        continue;
      }

      await sleep(2000);
      const generated = await waitForGeneration(assetsBefore);

      if (generated) {
        log(`Scene ${sceneNum} completed! ✓`, "success");
      } else {
        log(`Scene ${sceneNum} may not have completed.`, "error");
      }

      if (i < scenes.length - 1) {
        log("Waiting 5s before next scene...");
        await sleep(5000);
      }
    }

    log("\n═══ All scenes processed! ═══", "success");
  })(); // <-- Closes the async IIFE
});
