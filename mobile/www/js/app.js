import { fetchState, postChat, postConfirm, postObjectPhoto, postTranscribe } from "./api.js?v=4";
import { getCoords, initGps } from "./gps.js";
import { addMessage, addObjectCards, addPlacesMap, hideConfirmation, hideLoading, initTabs, renderState, showConfirmation, showLoading } from "./ui.js?v=5";
import { speak, startAlwaysListening } from "./voice.js?v=2";

const langSelect = document.getElementById("langSelect");
const textInput = document.getElementById("textInput");
const sendBtn = document.getElementById("sendBtn");

initGps(document.getElementById("gpsStatus"));

initTabs(async () => {
  try {
    const state = await fetchState();
    renderState(state);
  } catch {
    // ignore
  }
});

function renderActionResult(data, lat, lon) {
  if (data.action_result && data.action_result.open_camera) {
    const camInput = document.getElementById("objPhotoInput");
    if (camInput) {
      camInput.onchange = async () => {
        if (!camInput.files.length) return;
        const userLabel = window.prompt("What is this object? (e.g. Keys, Glasses, Wallet)");
        const objName = (userLabel && userLabel.trim()) ? userLabel.trim() : "saved object";
        showLoading("Saving " + objName + "...");
        await postObjectPhoto(objName, "Photo saved", camInput.files[0]);
        hideLoading();
        camInput.value = "";
        const msg = `Saved ${objName}. You can ask where your ${objName} is anytime.`;
        addMessage("bot", msg);
        speak(msg, langSelect.value);
      };
      const panel = document.getElementById("chatPanel");
      const btn = document.createElement("button");
      btn.className = "btn btn-primary";
      btn.textContent = "Open Camera";
      btn.onclick = () => camInput.click();
      panel.appendChild(btn);
      panel.scrollTop = panel.scrollHeight;
    }
    return;
  }
  const items = data.action_result && Array.isArray(data.action_result.data) ? data.action_result.data : [];
  if (items.length && items[0].lat != null && items[0].lon != null) {
    addPlacesMap(items, lat, lon);
  } else if (items.length && items[0].object != null) {
    addObjectCards(items);
  }
}

async function handleSendText(text, onDone) {
  if (!text.trim()) {
    if (onDone) onDone();
    return;
  }
  addMessage("user", text);
  showLoading("Thinking...");
  const { lat, lon } = getCoords();
  try {
    const data = await postChat(text, lat, lon);
    hideLoading();
    addMessage("bot", data.text);
    renderActionResult(data, lat, lon);
    if (data.needs_confirmation) {
      showConfirmation(data.pending_summary || data.text);
    } else {
      hideConfirmation();
    }
    speak(data.text, langSelect.value, onDone);
  } catch {
    hideLoading();
    addMessage("bot", "Connection error.");
    if (onDone) onDone();
  }
}

async function handleConfirm(approved) {
  showLoading("Working...");
  try {
    const data = await postConfirm(approved);
    hideLoading();
    hideConfirmation();
    addMessage("bot", data.text);
    const { lat, lon } = getCoords();
    renderActionResult(data, lat, lon);
    speak(data.text, langSelect.value);
  } catch {
    hideLoading();
    addMessage("bot", "Connection error.");
  }
}

document.getElementById("approveBtn").onclick = () => handleConfirm(true);
document.getElementById("cancelBtn").onclick = () => handleConfirm(false);

document.getElementById("saveObjBtn").onclick = async () => {
  const nameEl = document.getElementById("objNameInput");
  const locEl = document.getElementById("objLocInput");
  const photoEl = document.getElementById("objPhotoInput");
  if (!nameEl.value.trim() || !locEl.value.trim() || !photoEl.files.length) return;
  await postObjectPhoto(nameEl.value.trim(), locEl.value.trim(), photoEl.files[0]);
  nameEl.value = "";
  locEl.value = "";
  photoEl.value = "";
  const state = await fetchState();
  renderState(state);
};

sendBtn.onclick = () => {
  handleSendText(textInput.value);
  textInput.value = "";
};

textInput.addEventListener("keydown", (e) => {
  if (e.key === "Enter") sendBtn.click();
});

const listener = startAlwaysListening(
  async (blob, resumeListening) => {
    try {
      const data = await postTranscribe(blob, langSelect.value);
      if (data.text) {
        await handleSendText(data.text, resumeListening);
      } else {
        resumeListening();
      }
    } catch {
      resumeListening();
    }
  },
  (errMsg) => addMessage("bot", errMsg)
);

window.addEventListener("load", () => {
  listener.start();
  startReminderWatcher();
});

function startReminderWatcher() {
  const lastFired = {};
  setInterval(async () => {
    try {
      const state = await fetchState();
      const now = Date.now();
      (state.reminders || []).forEach((r) => {
        if (r.done) return;
        const when = ((r.text || "") + " " + (r.when || "")).toLowerCase();
        let intervalMs = null;
        if (when.includes("every minute") || when.includes("chaque minute") || when.includes("every 1 minute")) {
          intervalMs = 60 * 1000;
        } else {
          const m = when.match(/(?:every|chaque|in|dans)\s+(\d+)\s*min/);
          if (m) intervalMs = parseInt(m[1], 10) * 60 * 1000;
        }
        if (!intervalMs) return;
        const prev = lastFired[r.id] || 0;
        if (now - prev >= intervalMs) {
          lastFired[r.id] = now;
          const msg = "Reminder: " + r.text;
          addMessage("bot", msg);
          if (navigator.vibrate) navigator.vibrate([200, 100, 200]);
          speak(msg, langSelect.value);
        }
      });
    } catch {
      // ignore
    }
  }, 15000);
}
