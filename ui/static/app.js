const chat = document.getElementById("chat");
const form = document.getElementById("composer");
const input = document.getElementById("input");
const sendBtn = document.getElementById("sendBtn");
const clearBtn = document.getElementById("clearBtn");
const pipBtn = document.getElementById("pipBtn");
const coderSelect = document.getElementById("coderSelect");
const usageEl = document.getElementById("usage");

let sending = false;

const PIP_SUPPORTED = "documentPictureInPicture" in window;
let pipWindow = null;
let pipBodyEl = null;
let pipStatusEl = null;
let pipInputEl = null;

if (!PIP_SUPPORTED) {
  pipBtn.style.display = "none";
}

async function openPip() {
  if (!PIP_SUPPORTED || pipWindow) return;

  try {
    pipWindow = await documentPictureInPicture.requestWindow({ width: 340, height: 260 });
  } catch (e) {
    pipWindow = null;
    return; // browser refused (no active gesture / not supported here) — fail quietly
  }

  const pipDoc = pipWindow.document;
  pipDoc.title = "Lapis";

  const style = pipDoc.createElement("style");
  style.textContent = `
    * { box-sizing: border-box; }
    html, body { height: 100%; margin: 0; background: #000; color: #e8e8e8;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; }
    .pip-wrap { display: flex; flex-direction: column; height: 100vh; font-size: 13px; }
    .pip-header { display: flex; align-items: center; gap: 6px; padding: 8px 10px;
      border-bottom: 1px solid #2b2b2b; font-weight: 600; flex-shrink: 0; }
    .pip-dot { width: 6px; height: 6px; border-radius: 50%; background: #fff; }
    .pip-status { margin-left: auto; color: #8f8f8f; font-weight: 400; font-size: 11px; }
    .pip-body { flex: 1; overflow-y: auto; padding: 10px; line-height: 1.5; }
    .pip-body p { margin: 0 0 8px; }
    .pip-body p:last-child { margin-bottom: 0; }
    .pip-body strong { color: #fff; }
    .pip-body em { color: #b3b3b3; }
    .pip-body ul, .pip-body ol { margin: 0 0 8px; padding-left: 18px; }
    .pip-body li { margin: 2px 0; }
    .pip-body code { font-family: ui-monospace, Menlo, Consolas, monospace; font-size: 12px;
      background: #141414; border: 1px solid #2b2b2b; padding: 1px 4px; border-radius: 3px; }
    .pip-body pre { background: #0d0d0d; border: 1px solid #2b2b2b; border-radius: 6px;
      padding: 8px 10px; overflow-x: auto; margin: 0 0 8px; }
    .pip-body pre code { background: none; border: none; padding: 0; font-size: 11.5px; }
    .pip-body h1, .pip-body h2, .pip-body h3 { font-size: 13.5px; color: #fff; margin: 10px 0 4px; }
    .pip-body blockquote { margin: 0 0 8px; padding: 0 10px; border-left: 2px solid #3d3d3d; color: #8f8f8f; }
    .pip-body a { color: #fff; border-bottom: 1px solid #6b6b6b; text-decoration: none; }
    .pip-composer { border-top: 1px solid #2b2b2b; padding: 8px; flex-shrink: 0; }
    .pip-composer input { width: 100%; background: #0d0d0d; border: 1px solid #2b2b2b;
      color: #e8e8e8; padding: 8px 10px; border-radius: 8px; font-size: 13px; outline: none; }
    .pip-composer input:focus { border-color: #6b6b6b; }
  `;
  pipDoc.head.appendChild(style);

  const wrap = pipDoc.createElement("div");
  wrap.className = "pip-wrap";
  wrap.innerHTML = `
    <div class="pip-header">
      <span class="pip-dot"></span>
      <span>Lapis</span>
      <span class="pip-status" id="pipStatus">idle</span>
    </div>
    <div class="pip-body" id="pipBody"></div>
    <form class="pip-composer" id="pipComposer">
      <input type="text" id="pipInput" placeholder="Reply…" autocomplete="off">
    </form>
  `;
  pipDoc.body.appendChild(wrap);

  pipBodyEl = pipDoc.getElementById("pipBody");
  pipStatusEl = pipDoc.getElementById("pipStatus");
  pipInputEl = pipDoc.getElementById("pipInput");

  pipDoc.getElementById("pipComposer").addEventListener("submit", (e) => {
    e.preventDefault();
    const text = pipInputEl.value.trim();
    if (!text || sending) return;
    pipInputEl.value = "";
    sendMessage(text);
  });

  pipWindow.addEventListener("pagehide", () => {
    pipWindow = null;
    pipBodyEl = null;
    pipStatusEl = null;
    pipInputEl = null;
  }, { once: true });

  syncPipStatus();
}

function closePip() {
  if (pipWindow) pipWindow.close();
}

function togglePip() {
  if (pipWindow) closePip();
  else openPip();
}

function syncPipStatus(text) {
  if (!pipStatusEl) return;
  pipStatusEl.textContent = text !== undefined ? text : (sending ? "thinking…" : "idle");
}

function syncPipBody(rawText) {
  if (!pipBodyEl) return;
  const html = marked.parse(rawText);
  pipBodyEl.innerHTML = DOMPurify.sanitize(html);
  pipBodyEl.scrollTop = pipBodyEl.scrollHeight;
}

pipBtn.addEventListener("click", togglePip);

document.addEventListener("visibilitychange", () => {
  if (!PIP_SUPPORTED) return;
  if (document.hidden && !pipWindow) {
    openPip();
  } else if (!document.hidden && pipWindow) {
    closePip();
  }
});

function scrollToBottom() {
  chat.scrollTop = chat.scrollHeight;
}

function addUserMessage(text) {
  const el = document.createElement("div");
  el.className = "msg user";
  el.textContent = text;
  chat.appendChild(el);
  scrollToBottom();
}

marked.setOptions({ breaks: true, gfm: true });

// Raw markdown source per in-flight assistant message, keyed by element —
// we re-render the whole message from source on each token rather than
// appending text nodes, since markdown structure (e.g. a list, a code
// fence) can only be resolved once enough of it has streamed in.
const rawBuffers = new WeakMap();

function startAssistantMessage() {
  const el = document.createElement("div");
  el.className = "msg assistant";
  const content = document.createElement("span");
  content.className = "md-content";
  const cursor = document.createElement("span");
  cursor.className = "cursor";
  el.appendChild(content);
  el.appendChild(cursor);
  chat.appendChild(el);
  rawBuffers.set(el, "");
  scrollToBottom();
  return el;
}

function renderMarkdown(el) {
  const raw = rawBuffers.get(el) || "";
  const content = el.querySelector(".md-content");
  const html = marked.parse(raw);
  content.innerHTML = DOMPurify.sanitize(html);
}

function appendToken(el, text) {
  const updated = (rawBuffers.get(el) || "") + text;
  rawBuffers.set(el, updated);
  renderMarkdown(el);
  scrollToBottom();
  syncPipBody(updated); // mirror the live text into the PiP window, if open
}

function finishAssistantMessage(el) {
  renderMarkdown(el);
  const cursor = el.querySelector(".cursor");
  if (cursor) cursor.remove();
  const raw = rawBuffers.get(el) || "";
  if (!raw.trim()) el.remove();
  rawBuffers.delete(el);
  syncPipStatus("done");
}

function addToolChip(name, args) {
  const el = document.createElement("div");
  el.className = "tool-chip";
  const nameEl = document.createElement("span");
  nameEl.className = "name";
  nameEl.textContent = `⚙ ${name}`;
  const argsEl = document.createElement("span");
  argsEl.className = "args";
  argsEl.textContent = JSON.stringify(args);
  el.appendChild(nameEl);
  el.appendChild(argsEl);
  chat.appendChild(el);
  scrollToBottom();
  syncPipStatus(`⚙ ${name}`);
  syncPipBody(`Running ${name}…`);
}

function addToolResult(name, result) {
  const el = document.createElement("div");
  el.className = "tool-result";
  el.textContent = result;
  chat.appendChild(el);
  scrollToBottom();
  syncPipStatus("thinking…");
}

function addSystemNote(text) {
  const el = document.createElement("div");
  el.className = "system-note";
  el.textContent = text;
  chat.appendChild(el);
  scrollToBottom();
  syncPipStatus("⚠ " + text.slice(0, 30));
}

async function refreshState() {
  try {
    const res = await fetch("/api/state");
    const data = await res.json();
    usageEl.textContent = `${data.total_in} in / ${data.total_out} out`;
    coderSelect.value = data.coder_backend;

    const openrouterOpt = coderSelect.querySelector('option[value="openrouter"]');
    const groqOpt = coderSelect.querySelector('option[value="groq"]');
    if (openrouterOpt) openrouterOpt.disabled = !data.openrouter_available;
    if (groqOpt) groqOpt.disabled = !data.groq_available;
  } catch (e) {
    // server not up yet — ignore, next refresh will retry
  }
}

function setSending(state) {
  sending = state;
  sendBtn.disabled = state;
  input.disabled = state;
  syncPipStatus();
}

async function sendMessage(text) {
  addUserMessage(text);
  setSending(true);

  let assistantEl = null;

  const res = await fetch("/api/chat", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ message: text }),
  });

  if (!res.ok || !res.body) {
    addSystemNote("Couldn't reach Lapis — is the server running?");
    setSending(false);
    return;
  }

  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });

    const events = buffer.split("\n\n");
    buffer = events.pop(); // last chunk may be incomplete

    for (const raw of events) {
      if (!raw.trim()) continue;
      const lines = raw.split("\n");
      let eventName = "message";
      let dataStr = "";
      for (const line of lines) {
        if (line.startsWith("event:")) eventName = line.slice(6).trim();
        if (line.startsWith("data:")) dataStr += line.slice(5).trim();
      }
      let data = {};
      try { data = JSON.parse(dataStr); } catch (e) { continue; }

      if (eventName === "token") {
        if (!assistantEl) assistantEl = startAssistantMessage();
        appendToken(assistantEl, data.text);
      } else if (eventName === "tool_call") {
        if (assistantEl) { finishAssistantMessage(assistantEl); assistantEl = null; }
        addToolChip(data.name, data.args);
      } else if (eventName === "tool_result") {
        addToolResult(data.name, data.result);
      } else if (eventName === "warning") {
        addSystemNote(data.message);
      } else if (eventName === "error") {
        addSystemNote(data.message);
      } else if (eventName === "done") {
        if (assistantEl) finishAssistantMessage(assistantEl);
        assistantEl = null;
      }
    }
  }

  setSending(false);
  refreshState();
  input.focus();
}

form.addEventListener("submit", (e) => {
  e.preventDefault();
  const text = input.value.trim();
  if (!text || sending) return;

  if (text.toLowerCase() === "clear") {
    input.value = "";
    input.style.height = "auto";
    runClear();
    return;
  }

  input.value = "";
  input.style.height = "auto";
  sendMessage(text);
});

input.addEventListener("keydown", (e) => {
  if (e.key === "Enter" && !e.shiftKey) {
    e.preventDefault();
    form.requestSubmit();
  }
});

input.addEventListener("input", () => {
  input.style.height = "auto";
  input.style.height = Math.min(input.scrollHeight, 140) + "px";
});

async function runClear() {
  await fetch("/api/clear", { method: "POST" });
  chat.innerHTML = "";
  closePip();
  refreshState();
}

clearBtn.addEventListener("click", runClear);

coderSelect.addEventListener("change", async () => {
  const previous = coderSelect.dataset.previous || "local";
  const chosen = coderSelect.value;

  const res = await fetch("/api/toggle-coder", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ coder_backend: chosen }),
  });

  if (!res.ok) {
    coderSelect.value = previous;
    const data = await res.json();
    addSystemNote(data.error || "Couldn't switch coder backend.");
  } else {
    coderSelect.dataset.previous = chosen;
  }
});

refreshState();