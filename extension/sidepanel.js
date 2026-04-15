// ============================================================
// AI Flow Automation — Side Panel Logic
// Wizard navigation, settings, scene management, automation
// ============================================================

// ── State ────────────────────────────────────────────────────

const state = {
  currentStep: 1,
  orientation: "16:9",
  duration: "8s",
  resolution: "1080p",
  audio: true,
  story: "",
  pacing: "",
  scenes: [],
  consistencyResult: null,
  platform: "flow",
};

// ── DOM Refs ─────────────────────────────────────────────────

const $ = (sel) => document.querySelector(sel);
const $$ = (sel) => document.querySelectorAll(sel);

// ── Step Navigation ──────────────────────────────────────────

function goToStep(step) {
  // Hide all steps
  $$(".step").forEach((s) => s.classList.remove("active"));
  $(`#step-${step}`).classList.add("active");

  // Update progress
  const pct = (step / 6) * 100;
  $("#progress-fill").style.width = `${pct}%`;

  // Update dots
  $$(".step-dot").forEach((dot) => {
    const dotStep = parseInt(dot.dataset.step);
    dot.classList.remove("active", "done");
    if (dotStep === step) dot.classList.add("active");
    else if (dotStep < step) dot.classList.add("done");
  });

  state.currentStep = step;

  // Trigger actions on entering specific steps
  if (step === 3 && state.scenes.length === 0) {
    generateScenes();
  }
  if (step === 4 && !state.consistencyResult) {
    runConsistencyCheck();
  }
}

// Forward / back button handlers
document.addEventListener("click", (e) => {
  const nextBtn = e.target.closest(".next-btn");
  if (nextBtn) {
    const nextStep = parseInt(nextBtn.dataset.next);

    // Validate before moving forward
    if (state.currentStep === 2) {
      state.story = $("#story-input").value.trim();
      state.pacing = $("#pacing-input").value.trim();
      if (!state.story) {
        alert("Please enter a story outline.");
        return;
      }
      // Reset scenes so they regenerate
      state.scenes = [];
      state.consistencyResult = null;
    }

    goToStep(nextStep);
    return;
  }

  const backBtn = e.target.closest(".back-btn");
  if (backBtn) {
    goToStep(parseInt(backBtn.dataset.prev));
  }
});

// ── Orientation Selection ────────────────────────────────────

$$(".orientation-card").forEach((card) => {
  card.addEventListener("click", () => {
    $$(".orientation-card").forEach((c) => c.classList.remove("selected"));
    card.classList.add("selected");
    state.orientation = card.dataset.value;
  });
});

// ── Duration Selection ───────────────────────────────────────

$$(".duration-card").forEach((card) => {
  card.addEventListener("click", () => {
    $$(".duration-card").forEach((c) => c.classList.remove("selected"));
    card.classList.add("selected");
    state.duration = card.dataset.duration;
  });
});

// ── Resolution Selection ─────────────────────────────────────

$$(".res-btn").forEach((btn) => {
  btn.addEventListener("click", () => {
    $$(".res-btn").forEach((b) => b.classList.remove("active"));
    btn.classList.add("active");
    state.resolution = btn.dataset.res;
  });
});

// ── Audio Toggle ─────────────────────────────────────────────

$("#audio-toggle").addEventListener("change", (e) => {
  state.audio = e.target.checked;
});

// ── Platform Selection ───────────────────────────────────────

$$(".platform-card").forEach((card) => {
  card.addEventListener("click", () => {
    $$(".platform-card").forEach((c) => c.classList.remove("selected"));
    card.classList.add("selected");
    state.platform = card.dataset.platform;
  });
});

// ── Settings Modal ───────────────────────────────────────────

let selectedProvider = "gemini";

$("#open-settings").addEventListener("click", async () => {
  // Load current settings
  const data = await chrome.storage.local.get([
    "apiProvider",
    "apiKey",
    "openrouterModel",
  ]);
  selectedProvider = data.apiProvider || "gemini";
  $("#api-key-input").value = data.apiKey || "";
  $("#model-input").value = data.openrouterModel || "google/gemini-2.0-flash-001";

  // Set active toggle
  $$(".toggle-btn").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.provider === selectedProvider);
  });

  // Show/hide model input
  if (selectedProvider === "openrouter") {
    $("#openrouter-model-group").classList.remove("hidden");
  } else {
    $("#openrouter-model-group").classList.add("hidden");
  }

  $("#settings-overlay").classList.remove("hidden");
});

$("#close-settings").addEventListener("click", () => {
  $("#settings-overlay").classList.add("hidden");
});

$$(".toggle-btn").forEach((btn) => {
  btn.addEventListener("click", () => {
    selectedProvider = btn.dataset.provider;
    $$(".toggle-btn").forEach((b) =>
      b.classList.toggle("active", b.dataset.provider === selectedProvider)
    );
    if (selectedProvider === "openrouter") {
      $("#openrouter-model-group").classList.remove("hidden");
    } else {
      $("#openrouter-model-group").classList.add("hidden");
    }
  });
});

$("#save-settings").addEventListener("click", async () => {
  const apiKey = $("#api-key-input").value.trim();
  const model = $("#model-input").value.trim();

  if (!apiKey) {
    alert("Please enter an API key.");
    return;
  }

  await chrome.storage.local.set({
    apiProvider: selectedProvider,
    apiKey: apiKey,
    openrouterModel: model || "google/gemini-2.0-flash-001",
  });

  $("#settings-overlay").classList.add("hidden");
});

// Close modal on overlay click
$("#settings-overlay").addEventListener("click", (e) => {
  if (e.target === e.currentTarget) {
    $("#settings-overlay").classList.add("hidden");
  }
});

// ── Scene Generation ─────────────────────────────────────────

async function generateScenes() {
  const container = $("#scenes-container");
  const loader = $("#loading-scenes");

  container.innerHTML = "";
  loader.classList.remove("hidden");
  $("#check-consistency-btn").disabled = true;

  try {
    const response = await chrome.runtime.sendMessage({
      type: "GENERATE_SCENES",
      story: state.story,
      pacing: state.pacing,
      orientation: state.orientation,
      duration: state.duration,
      audio: state.audio,
    });

    if (response.error) throw new Error(response.error);

    state.scenes = response.scenes;
    renderSceneCards();
  } catch (err) {
    container.innerHTML = `<div class="scene-card" style="color: var(--error);">
      <strong>Error generating scenes:</strong><br>${err.message}
    </div>`;
  } finally {
    loader.classList.add("hidden");
    $("#check-consistency-btn").disabled = false;
  }
}

function renderSceneCards() {
  const container = $("#scenes-container");
  container.innerHTML = "";

  state.scenes.forEach((scene, idx) => {
    const card = document.createElement("div");
    card.className = "scene-card";
    const audioHtml = scene.audio_hint && scene.audio_hint !== "none"
      ? `<span class="scene-audio-hint">🔊 ${scene.audio_hint}</span>`
      : '';
    card.innerHTML = `
      <div class="scene-header">
        <span class="scene-number">Scene ${scene.scene_number || idx + 1}</span>
        <div>
          <span class="scene-duration">${scene.duration_hint || state.duration}</span>
          ${audioHtml}
        </div>
      </div>
      <div class="scene-title">${scene.scene_title || ""}</div>

      <div class="scene-field">
        <div class="scene-field-label">First Frame</div>
        <textarea data-idx="${idx}" data-field="first_frame_prompt" rows="3">${scene.first_frame_prompt || ""}</textarea>
      </div>

      <div class="scene-field">
        <div class="scene-field-label">Motion</div>
        <textarea data-idx="${idx}" data-field="motion_prompt" rows="2">${scene.motion_prompt || ""}</textarea>
      </div>

      <div class="scene-field">
        <div class="scene-field-label">Last Frame</div>
        <textarea data-idx="${idx}" data-field="last_frame_prompt" rows="3">${scene.last_frame_prompt || ""}</textarea>
      </div>
    `;
    container.appendChild(card);
  });

  // Live edit binding
  container.querySelectorAll("textarea").forEach((ta) => {
    ta.addEventListener("input", () => {
      const idx = parseInt(ta.dataset.idx);
      const field = ta.dataset.field;
      state.scenes[idx][field] = ta.value;
    });
  });
}

// ── Consistency Check ────────────────────────────────────────

async function runConsistencyCheck() {
  const resultEl = $("#consistency-result");
  const loader = $("#loading-consistency");

  resultEl.innerHTML = "";
  loader.classList.remove("hidden");

  try {
    // Collect latest edits from step 3
    collectSceneEdits();

    const response = await chrome.runtime.sendMessage({
      type: "CHECK_CONSISTENCY",
      scenes: state.scenes,
    });

    if (response.error) throw new Error(response.error);

    state.consistencyResult = response.result;
    renderConsistencyResult(response.result);
  } catch (err) {
    resultEl.innerHTML = `<div style="color: var(--error);">
      <strong>Error:</strong> ${err.message}
    </div>`;
  } finally {
    loader.classList.add("hidden");
  }
}

function collectSceneEdits() {
  $$("#scenes-container textarea").forEach((ta) => {
    const idx = parseInt(ta.dataset.idx);
    const field = ta.dataset.field;
    if (state.scenes[idx]) {
      state.scenes[idx][field] = ta.value;
    }
  });
}

function renderConsistencyResult(result) {
  const el = $("#consistency-result");
  const isPass = result.status === "CONSISTENT";

  let html = `
    <div class="consistency-badge ${isPass ? "pass" : "fail"}">
      ${isPass ? "✅" : "⚠️"} ${result.status}
    </div>
    <div class="consistency-notes">${result.overall_notes || ""}</div>
  `;

  if (result.scene_notes) {
    result.scene_notes.forEach((note) => {
      const icon =
        note.status === "ok"
          ? "✅"
          : note.status === "warning"
            ? "⚠️"
            : "❌";
      html += `
        <div class="consistency-scene-note">
          <span class="status-icon">${icon}</span>
          <span><strong>Scene ${note.scene_number}:</strong> ${note.note}</span>
        </div>
      `;
    });
  }

  el.innerHTML = html;
}

// ── Automation ───────────────────────────────────────────────

let isAutomating = false;

function addLog(text, type = "") {
  const log = $("#automation-log");
  const entry = document.createElement("div");
  entry.className = `log-entry ${type}`;
  entry.textContent = `[${new Date().toLocaleTimeString()}] ${text}`;
  log.appendChild(entry);
  log.scrollTop = log.scrollHeight;
}

$("#start-automation-btn").addEventListener("click", async () => {
  if (isAutomating) {
    addLog("Automation is already running. Wait for it to finish.", "error");
    return;
  }

  const btn = $("#start-automation-btn");
  isAutomating = true;
  btn.disabled = true;
  btn.textContent = "⏳ Running...";

  // Clear previous logs
  $("#automation-log").innerHTML = "";

  addLog(`Starting automation on ${state.platform}...`, "info");
  addLog(`Orientation: ${state.orientation}`, "info");
  addLog(`Scenes: ${state.scenes.length}`, "info");

  try {
    collectSceneEdits();

    const response = await chrome.runtime.sendMessage({
      type: "AUTOMATE_PLATFORM",
      platform: state.platform,
      scenes: state.scenes,
      orientation: state.orientation,
      duration: state.duration,
      audio: state.audio,
      resolution: state.resolution,
    });

    if (response.error) {
      addLog(`Error: ${response.error}`, "error");
      isAutomating = false;
      btn.disabled = false;
      btn.textContent = "▶ Start Automation";
    } else {
      addLog(`${response.status}`, "success");
      addLog("Switch to the platform tab to watch the automation.", "info");
      addLog("Logs from the content script will appear here.", "info");
      // Button stays disabled — automation is running in the content script
    }
  } catch (err) {
    addLog(`Failed: ${err.message}`, "error");
    isAutomating = false;
    btn.disabled = false;
    btn.textContent = "▶ Start Automation";
  }
});

// ── Listen for log messages from content scripts ─────────────

chrome.runtime.onMessage.addListener((msg) => {
  if (msg.type === "AUTOMATION_LOG") {
    addLog(msg.text, msg.logType || "");
  }
  if (msg.type === "AUTOMATION_COMPLETE") {
    isAutomating = false;
    const btn = $("#start-automation-btn");
    btn.disabled = false;
    btn.textContent = "▶ Start Automation";
    addLog("✅ Automation complete!", "success");
  }
});

// ── Init ─────────────────────────────────────────────────────

(async function init() {
  // Check if API key is configured
  const data = await chrome.storage.local.get(["apiKey"]);
  if (!data.apiKey) {
    // Auto-open settings on first use
    setTimeout(() => {
      $("#open-settings").click();
    }, 600);
  }
})();
