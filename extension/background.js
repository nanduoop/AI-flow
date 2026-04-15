// ============================================================
// AI Flow Automation — Background Service Worker
// Handles LLM API calls (Gemini / OpenRouter) and message routing
// ============================================================

// Open side panel when the extension icon is clicked
try {
  chrome.sidePanel.setPanelBehavior({ openPanelOnActionClick: true });
} catch (e) {
  console.warn("[AI Flow] sidePanel setup error:", e);
}

// Catch unhandled promise rejections to prevent service worker crash
self.addEventListener("unhandledrejection", (event) => {
  console.error("[AI Flow] Unhandled rejection:", event.reason);
  event.preventDefault();
});

// ── CDP Keyboard Input (Trusted Events) ─────────────────────
// Chrome's debugger API sends REAL keyboard events identical to Playwright.
// This is the ONLY way to generate isTrusted:true events from an extension,
// which is required for Lexical/Draft.js editors like Google Flow.

async function typeViaCDP(tabId, text, elementX, elementY) {
  const target = { tabId };

  await new Promise((resolve, reject) => {
    chrome.debugger.attach(target, "1.3", () => {
      if (chrome.runtime.lastError) reject(new Error(chrome.runtime.lastError.message));
      else resolve();
    });
  });

  try {
    await new Promise((r) => setTimeout(r, 300));

    // Click on the editor element to ensure focus after debugger attaches
    if (elementX && elementY) {
      await cdpSend(target, "Input.dispatchMouseEvent", {
        type: "mousePressed", x: elementX, y: elementY,
        button: "left", clickCount: 1,
      });
      await cdpSend(target, "Input.dispatchMouseEvent", {
        type: "mouseReleased", x: elementX, y: elementY,
        button: "left", clickCount: 1,
      });
      await new Promise((r) => setTimeout(r, 400));
    }

    // Select all (Cmd+A) and delete
    await cdpSend(target, "Input.dispatchKeyEvent", {
      type: "keyDown", key: "a", code: "KeyA",
      modifiers: 8, windowsVirtualKeyCode: 65,
    });
    await cdpSend(target, "Input.dispatchKeyEvent", {
      type: "keyUp", key: "a", code: "KeyA",
      windowsVirtualKeyCode: 65,
    });
    await new Promise((r) => setTimeout(r, 100));
    await cdpSend(target, "Input.dispatchKeyEvent", {
      type: "keyDown", key: "Backspace", code: "Backspace",
      windowsVirtualKeyCode: 8,
    });
    await cdpSend(target, "Input.dispatchKeyEvent", {
      type: "keyUp", key: "Backspace", code: "Backspace",
      windowsVirtualKeyCode: 8,
    });
    await new Promise((r) => setTimeout(r, 200));

    // Type each character individually using keyDown → char → keyUp
    // This generates proper beforeinput events that Lexical listens to
    for (let i = 0; i < text.length; i++) {
      const char = text[i];
      const keyCode = char.charCodeAt(0);

      await cdpSend(target, "Input.dispatchKeyEvent", {
        type: "keyDown",
        key: char,
        text: char,
        unmodifiedText: char,
        windowsVirtualKeyCode: keyCode,
        nativeVirtualKeyCode: keyCode,
      });
      await cdpSend(target, "Input.dispatchKeyEvent", {
        type: "char",
        key: char,
        text: char,
        unmodifiedText: char,
        windowsVirtualKeyCode: keyCode,
        nativeVirtualKeyCode: keyCode,
      });
      await cdpSend(target, "Input.dispatchKeyEvent", {
        type: "keyUp",
        key: char,
        text: char,
        unmodifiedText: char,
        windowsVirtualKeyCode: keyCode,
        nativeVirtualKeyCode: keyCode,
      });

      // Small realistic delay between keystrokes
      if (i % 5 === 0) {
        await new Promise((r) => setTimeout(r, 10));
      }
    }

    await new Promise((r) => setTimeout(r, 300));

  } finally {
    chrome.debugger.detach(target, () => {
      if (chrome.runtime.lastError) {
        console.warn("[AI Flow] debugger detach:", chrome.runtime.lastError.message);
      }
    });
  }
}

function cdpSend(target, method, params = {}) {
  return new Promise((resolve, reject) => {
    chrome.debugger.sendCommand(target, method, params, (result) => {
      if (chrome.runtime.lastError) {
        reject(new Error(chrome.runtime.lastError.message));
      } else {
        resolve(result);
      }
    });
  });
}

// ── LLM API Layer ───────────────────────────────────────────

async function getSettings() {
  const data = await chrome.storage.local.get([
    "apiProvider",
    "apiKey",
    "openrouterModel",
  ]);
  return {
    provider: data.apiProvider || "gemini",
    apiKey: data.apiKey || "",
    openrouterModel: data.openrouterModel || "google/gemini-2.0-flash-001",
  };
}

/**
 * Send a prompt to the chosen LLM provider and return the text response.
 * @param {string} systemPrompt
 * @param {string} userPrompt
 * @param {boolean} jsonMode  – request JSON output
 */
async function callLLM(systemPrompt, userPrompt, jsonMode = false) {
  const settings = await getSettings();

  if (!settings.apiKey) {
    throw new Error(
      "API key not configured. Open the extension settings and add your key."
    );
  }

  if (settings.provider === "gemini") {
    return callGemini(settings.apiKey, systemPrompt, userPrompt, jsonMode);
  } else {
    return callOpenRouter(
      settings.apiKey,
      settings.openrouterModel,
      systemPrompt,
      userPrompt,
      jsonMode
    );
  }
}

// ── Gemini ───────────────────────────────────────────────────

async function callGemini(apiKey, systemPrompt, userPrompt, jsonMode) {
  const url = `https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent?key=${apiKey}`;

  const body = {
    system_instruction: { parts: [{ text: systemPrompt }] },
    contents: [{ parts: [{ text: userPrompt }] }],
  };

  if (jsonMode) {
    body.generationConfig = { responseMimeType: "application/json" };
  }

  const res = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });

  if (!res.ok) {
    const err = await res.text();
    throw new Error(`Gemini API error (${res.status}): ${err}`);
  }

  const data = await res.json();
  return data.candidates?.[0]?.content?.parts?.[0]?.text || "";
}

// ── OpenRouter ───────────────────────────────────────────────

async function callOpenRouter(
  apiKey,
  model,
  systemPrompt,
  userPrompt,
  jsonMode
) {
  const url = "https://openrouter.ai/api/v1/chat/completions";

  const body = {
    model,
    max_tokens: 4096,
    messages: [
      { role: "system", content: systemPrompt },
      { role: "user", content: userPrompt },
    ],
  };

  if (jsonMode) {
    body.response_format = { type: "json_object" };
  }

  const res = await fetch(url, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${apiKey}`,
      "HTTP-Referer": "chrome-extension://ai-flow-automation",
      "X-Title": "AI Flow Automation",
    },
    body: JSON.stringify(body),
  });

  if (!res.ok) {
    const err = await res.text();
    throw new Error(`OpenRouter API error (${res.status}): ${err}`);
  }

  const data = await res.json();
  return data.choices?.[0]?.message?.content || "";
}

// ── Scene Generation ─────────────────────────────────────────

const SCENE_SYSTEM_PROMPT = `You are an expert AI video director and cinematographer working with Google Flow (Veo 3).
Your job is to break down a story into individual video scenes optimised for Veo 3 generation.

CRITICAL PROMPT RULES — read carefully:
1. Every prompt (first_frame_prompt, last_frame_prompt, motion_prompt) MUST be a SINGLE SENTENCE written like a cinematographer's shot note.
2. Each prompt MUST combine these elements in order: subject & action, camera movement, environment & lighting, style & grade.
3. Example of a perfect prompt: "A lone trail runner descends a ridge at golden hour, handheld medium telephoto with gentle parallax, dust motes suspended in warm rim light, naturalistic grade with shallow depth of field."
4. Do NOT write prose paragraphs. Do NOT use bullet points inside prompts. One sentence, densely packed with visual detail.
5. Keep dialogue (if any) to one short line — it must fit within the clip duration.
6. CRITICAL: NEVER use unescaped double quotes (") inside your prompt strings, as it will break the JSON parser. Please use single quotes (') instead if you need them.

For each scene you MUST produce:
- scene_number: integer
- scene_title: short descriptive title (3-6 words)
- first_frame_prompt: Single-sentence visual description of the OPENING frame (subject, camera, environment, style)
- last_frame_prompt: Single-sentence visual description of the CLOSING frame showing clear progression
- motion_prompt: Single-sentence describing camera movement and subject action connecting first to last frame
- duration_hint: clip duration — MUST be one of "4s", "6s", or "8s"
- audio_hint: brief direction for native audio generation (e.g. "rain ambience, distant thunder", "footsteps on gravel, wind", "silence", or a single line of dialogue in quotes)

Return ONLY a valid JSON array of scene objects. No markdown, no explanation.`;

function buildSceneUserPrompt(story, pacing, orientation, duration, audio) {
  return `VIDEO ORIENTATION: ${orientation}
DEFAULT CLIP DURATION: ${duration || "8s"}
AUDIO GENERATION: ${audio ? "ENABLED — include audio_hint for ambient sound, SFX, or short dialogue" : "DISABLED — set audio_hint to 'none' for all scenes"}

STORY:
${story}

PACING NOTES:
${pacing}

Generate the scenes now as a JSON array.`;
}

// ── Consistency Check ────────────────────────────────────────

const CONSISTENCY_SYSTEM_PROMPT = `You are a professional continuity editor for film and video.
Review the provided scenes for visual and narrative consistency.

Check for:
1. Visual continuity — do character appearances, lighting, and environments stay consistent?
2. Narrative flow — does the story progress logically?
3. Pacing — are duration hints appropriate?
4. Prompt quality — are the prompts detailed enough for AI video generation?

Respond with a JSON object:
{
  "status": "CONSISTENT" or "INCONSISTENT",
  "overall_notes": "brief summary",
  "scene_notes": [
    { "scene_number": 1, "status": "ok" | "warning" | "error", "note": "..." }
  ]
}`;

// ── Message Handling ─────────────────────────────────────────

chrome.runtime.onMessage.addListener((msg, sender, sendResponse) => {
  if (msg.type === "GENERATE_SCENES") {
    handleGenerateScenes(msg).then(sendResponse).catch((e) =>
      sendResponse({ error: e.message })
    );
    return true; // async response
  }

  if (msg.type === "CHECK_CONSISTENCY") {
    handleConsistencyCheck(msg).then(sendResponse).catch((e) =>
      sendResponse({ error: e.message })
    );
    return true;
  }

  if (msg.type === "AUTOMATE_PLATFORM") {
    handleAutomation(msg).then(sendResponse).catch((e) =>
      sendResponse({ error: e.message })
    );
    return true;
  }

  if (msg.type === "TYPE_VIA_CDP") {
    const tabId = msg.tabId || sender.tab?.id;
    if (!tabId) {
      sendResponse({ ok: false, error: "No tab ID available" });
      return true;
    }
    typeViaCDP(tabId, msg.text, msg.elementX, msg.elementY)
      .then(() => sendResponse({ ok: true }))
      .catch((e) => sendResponse({ ok: false, error: e.message }));
    return true;
  }

  // Forward automation logs from content script to side panel
  if (msg.type === "AUTOMATION_LOG" || msg.type === "AUTOMATION_COMPLETE") {
    // Re-broadcast to all extension pages (side panel will pick it up)
    chrome.runtime.sendMessage(msg).catch(() => {});
  }
});

async function handleGenerateScenes({ story, pacing, orientation, duration, audio }) {
  const userPrompt = buildSceneUserPrompt(story, pacing, orientation, duration, audio);
  const raw = await callLLM(SCENE_SYSTEM_PROMPT, userPrompt, true);
  try {
    const scenes = JSON.parse(raw);
    return { scenes };
  } catch {
    // Sometimes the models wrap JSON in markdown; try to extract it
    const match = raw.match(/\[[\s\S]*\]/);
    if (match) return { scenes: JSON.parse(match[0]) };
    throw new Error("Failed to parse scenes from LLM response:\n" + raw);
  }
}

async function handleConsistencyCheck({ scenes }) {
  const userPrompt = `SCENES TO REVIEW:\n${JSON.stringify(scenes, null, 2)}`;
  const raw = await callLLM(CONSISTENCY_SYSTEM_PROMPT, userPrompt, true);
  try {
    const result = JSON.parse(raw);
    return { result };
  } catch {
    const match = raw.match(/\{[\s\S]*\}/);
    if (match) return { result: JSON.parse(match[0]) };
    throw new Error("Failed to parse consistency check:\n" + raw);
  }
}

async function handleAutomation({ platform, scenes, orientation, duration, audio, resolution }) {
  // Find or open the platform tab, then send scenes to the content script
  const urls = {
    flow: "https://labs.google/fx/tools/flow",
    higgsfield: "https://higgsfield.ai",
  };

  const targetUrl = urls[platform];
  if (!targetUrl) throw new Error(`Unknown platform: ${platform}`);

  const contentScriptByPlatform = {
    flow: "content-scripts/flow.js",
    higgsfield: "content-scripts/higgsfield.js",
  };

  const getUrlPatterns = (baseUrl) => {
    // `chrome.tabs.query({ url })` does NOT treat `baseUrl/*` as matching `baseUrl`
    // so we include both forms.
    return [baseUrl, `${baseUrl}/*`];
  };

  const sendToTab = async (tabId, message) => {
    try {
      // In MV3, this returns a promise. It rejects if no receiving end exists.
      return await chrome.tabs.sendMessage(tabId, message);
    } catch (err) {
      const msg = String(err && (err.message || err));
      const isNoReceiver =
        msg.includes("Could not establish connection") ||
        msg.includes("Receiving end does not exist");
      if (!isNoReceiver) throw err;

      // Usually happens right after installing/updating the extension or if the
      // tab was opened before the extension loaded. Inject and retry once.
      const file = contentScriptByPlatform[platform];
      if (!file) throw err;

      await chrome.scripting.executeScript({
        target: { tabId },
        files: [file],
      });

      // Small settle time for SPA hydration.
      await new Promise((r) => setTimeout(r, 250));
      return await chrome.tabs.sendMessage(tabId, message);
    }
  };

  // Try to find an existing tab
  const tabs = await chrome.tabs.query({ url: getUrlPatterns(targetUrl) });
  let tab;

  if (tabs.length > 0) {
    tab = tabs[0];
    await chrome.tabs.update(tab.id, { active: true });
  } else {
    tab = await chrome.tabs.create({ url: targetUrl, active: true });
    // Wait for the page to load
    await new Promise((resolve) => {
      const listener = (tabId, info) => {
        if (tabId === tab.id && info.status === "complete") {
          chrome.tabs.onUpdated.removeListener(listener);
          resolve();
        }
      };
      chrome.tabs.onUpdated.addListener(listener);
    });
    // Extra settle time for SPA frameworks
    await new Promise((r) => setTimeout(r, 3000));
  }

  // Send scenes to the content script with all Veo 3 settings
  await sendToTab(tab.id, {
    type: "EXECUTE_AUTOMATION",
    scenes,
    orientation,
    platform,
    duration: duration || "8s",
    audio: audio !== false,
    resolution: resolution || "1080p",
  });

  return { status: "Automation started", tabId: tab.id };
}
