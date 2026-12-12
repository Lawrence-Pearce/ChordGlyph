// ChordGlyph page logic. Talks to the local server (server.py) with the
// one-time token from the address bar.
"use strict";

const TOKEN = new URLSearchParams(location.search).get("t") || "";
const $ = (id) => document.getElementById(id);
const root = document.documentElement;

// ---------- server calls ----------

async function api(path, body) {
  const options = { headers: { "X-ChordGlyph-Token": TOKEN } };
  if (body !== undefined) {
    options.method = "POST";
    options.headers["Content-Type"] = "application/json";
    options.body = JSON.stringify(body);
  }
  const resp = await fetch(path, options);
  const data = await resp.json().catch(() => ({}));
  if (!resp.ok) {
    const err = new Error(data.error || "Something went wrong (" + resp.status + ").");
    err.link = data.link;
    throw err;
  }
  return data;
}

// ---------- theme toggle (same behaviour as lawrencepearce.au) ----------

const toggle = document.querySelector(".theme-toggle");
function applyTheme(theme) {
  root.dataset.theme = theme;
  toggle.setAttribute("aria-pressed", theme === "dark");
}
applyTheme(root.dataset.theme);
toggle.addEventListener("click", () => {
  const next = root.dataset.theme === "dark" ? "light" : "dark";
  try { localStorage.setItem("theme", next); } catch (e) {}
  applyTheme(next);
});

// ---------- remembered settings ----------

const SETTINGS_KEY = "chordglyph-settings";
const form = {
  folder: $("folder"),
  get(name) { return document.querySelector(`[name="${name}"]`); },
};

function readOptions() {
  const radio = (name) => Number(document.querySelector(`[name="${name}"]:checked`).value);
  const checked = (name) => form.get(name).checked;
  return {
    folder: form.folder.value.trim(),
    compact_level: radio("compact_level"),
    subdivisions: radio("subdivisions"),
    repeat_chord_names: checked("repeat_chord_names"),
    overwrite: checked("overwrite"),
    reformat: checked("reformat"),
    confidence_threshold: Number(form.get("confidence_threshold").value),
    jobs: Math.max(1, Number(form.get("jobs").value) || 1),
  };
}

function saveOptions() {
  try { localStorage.setItem(SETTINGS_KEY, JSON.stringify(readOptions())); } catch (e) {}
}

function loadOptions() {
  let saved;
  try { saved = JSON.parse(localStorage.getItem(SETTINGS_KEY) || "null"); } catch (e) {}
  if (!saved) return;
  if (saved.folder) form.folder.value = saved.folder;
  for (const name of ["compact_level", "subdivisions"]) {
    const input = document.querySelector(`[name="${name}"][value="${saved[name]}"]`);
    if (input) input.checked = true;
  }
  for (const name of ["repeat_chord_names", "overwrite"]) {
    if (typeof saved[name] === "boolean") form.get(name).checked = saved[name];
  }
  if (saved.confidence_threshold !== undefined) {
    form.get("confidence_threshold").value = saved.confidence_threshold;
  }
  if (saved.jobs) form.get("jobs").value = saved.jobs;
}

const confidence = form.get("confidence_threshold");
function showConfidence() {
  $("confidence-out").textContent = Number(confidence.value).toFixed(2);
}
confidence.addEventListener("input", showConfidence);
document.addEventListener("change", saveOptions);

// ---------- players ----------

function el(tag, attrs = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(attrs)) {
    if (key === "class") node.className = value;
    else if (key === "onclick") node.addEventListener("click", value);
    else node.setAttribute(key, value);
  }
  for (const child of children) node.append(child);
  return node;
}

function versionText(version) {
  if (!version) return "Rockbox";
  return /^\d+(\.\d+)+$/.test(version) ? "Rockbox " + version : "Rockbox daily build " + version;
}

function playerRow(device, button) {
  return el("div", { class: "player" },
    el("span", { class: "player-bar", "aria-hidden": "true" }),
    el("span", { class: "player-text" },
      el("span", { class: "player-name" }, device.name),
      el("span", {}, versionText(device.version) + " · ",
        el("span", { class: "typed" }, device.mount))),
    button);
}

let knownDevices = [];

// Charting straight off an old iPod's disk is slow: say so when the
// chosen folder is on a plugged-in player
function checkSlowFolder() {
  const folder = form.folder.value.trim();
  const sep = /[\\/]$/;
  const onPlayer = folder && knownDevices.some((d) => {
    const mount = d.mount.replace(sep, "");
    return folder === mount || folder.startsWith(mount + "/") || folder.startsWith(mount + "\\");
  });
  $("slow-warning").hidden = !onPlayer;
}
form.folder.addEventListener("input", checkSlowFolder);

function renderPlayers(devices) {
  knownDevices = devices;
  const music = $("players");
  const plugin = $("plugin-players");
  music.replaceChildren();
  plugin.replaceChildren();
  music.hidden = devices.length === 0;
  $("no-players").hidden = devices.length > 0;
  checkSlowFolder();

  for (const device of devices) {
    music.append(playerRow(device, el("button", {
      class: "button button-dark", type: "button",
      onclick: () => { form.folder.value = device.mount; saveOptions(); checkSlowFolder(); },
    }, "Use the music on it")));

    plugin.append(playerRow(device, el("button", {
      class: "button button-light", type: "button",
      onclick: (event) => installPlugin(device, event.currentTarget),
    }, "Install the chord player")));
  }
}

async function rescan() {
  const button = $("rescan");
  button.disabled = true;
  try {
    renderPlayers(await api("/api/devices"));
  } finally {
    button.disabled = false;
  }
}

async function installPlugin(device, button) {
  const result = $("plugin-result");
  button.disabled = true;
  button.textContent = "Installing…";
  result.hidden = true;
  try {
    await api("/api/install-plugin", { mount: device.mount });
    result.className = "plugin-result";
    result.replaceChildren(
      "Done. On your " + device.name + ", play a song that has a chart, then open " +
      "Plugins › Applications › chord_player. You can also select a .chord file to open it.");
    button.textContent = "Installed";
  } catch (err) {
    result.className = "plugin-result is-error";
    result.replaceChildren(err.message);
    if (err.link) {
      result.append(" ", el("a", { href: err.link, target: "_blank", rel: "noopener" },
        "Open the download page"));
    }
    button.textContent = "Install the chord player";
    button.disabled = false;
  }
  result.hidden = false;
}

// ---------- folder picker ----------

$("pick").addEventListener("click", async () => {
  const button = $("pick");
  button.disabled = true;
  try {
    const { folder } = await api("/api/pick-folder", { initial: form.folder.value });
    if (folder) {
      form.folder.value = folder;
      saveOptions();
      checkSlowFolder();
    }
  } catch (err) {
    showError(err.message);
  } finally {
    button.disabled = false;
  }
});

// ---------- running ----------

function formatDuration(seconds) {
  const s = Math.round(seconds);
  const h = Math.floor(s / 3600);
  const m = Math.floor((s % 3600) / 60);
  const sec = String(s % 60).padStart(2, "0");
  return h ? `${h}:${String(m).padStart(2, "0")}:${sec}` : `${m}:${sec}`;
}

function showError(message) {
  const box = $("run-error");
  box.textContent = message;
  box.hidden = !message;
}

function setRunning(running) {
  $("start").disabled = running;
  $("stop").hidden = !running;
  $("stop").disabled = false;
  $("progress").classList.toggle("is-running", running);
}

function resetLog() {
  $("progress").hidden = true;
  $("stamp").hidden = true;
  $("failures").hidden = true;
  $("failure-list").replaceChildren();
  $("failure-count").textContent = "0";
  $("exhibit").hidden = true;
  $("status").textContent = "";
  setProgress(0, 0);
  $("eta").textContent = "working it out";
  $("current").textContent = " ";
}

function setProgress(done, total) {
  const percent = total ? Math.round((100 * done) / total) : 0;
  document.querySelector(".progress-fill").style.width = percent + "%";
  document.querySelector(".progress-track").setAttribute("aria-valuenow", percent);
  $("count").textContent = `${done} / ${total}`;
}

let previewTimer = null;
let latestOutput = null;
function queuePreview(output, name) {
  latestOutput = { output, name };
  if (previewTimer) return;
  // at most one preview fetch every two seconds, always of the newest chart
  previewTimer = setTimeout(async () => {
    previewTimer = null;
    const { output, name } = latestOutput;
    try {
      const { lines } = await api("/api/preview?path=" + encodeURIComponent(output));
      $("exhibit-name").textContent = name;
      $("exhibit-text").textContent = lines.join("\n");
      $("exhibit").hidden = false;
    } catch (e) { /* preview is a nicety */ }
  }, 2000);
}

function handle(event) {
  switch (event.type) {
    case "reset":
      resetLog();
      break;
    case "message":
      $("progress").hidden = false;
      $("status").textContent = event.text;
      break;
    case "start":
      $("progress").hidden = false;
      setRunning(true);
      setProgress(0, event.total);
      break;
    case "file":
      setRunning(true);
      setProgress(event.done, event.total);
      $("current").textContent = event.name;
      $("eta").textContent = event.eta == null ? "working it out" : formatDuration(event.eta);
      $("status").textContent = "";
      if (event.error) {
        $("failures").hidden = false;
        $("failure-count").textContent = event.failed;
        $("failure-list").append(el("li", {}, `${event.name}: ${event.error}`));
      } else if (event.output) {
        queuePreview(event.output, event.name);
      }
      break;
    case "fatal":
      showError("ChordGlyph stopped: " + event.error);
      break;
    case "done": {
      setRunning(false);
      $("eta").textContent = "—";
      let summary;
      if (event.total === 0) summary = $("status").textContent || "Nothing to do.";
      else {
        summary = `${event.stopped ? "Stopped. " : ""}Charted ${event.done - event.failed} of ` +
          `${event.total} song${event.total === 1 ? "" : "s"} in ${formatDuration(event.elapsed)}.`;
      }
      $("status").textContent = summary;
      $("stamp").hidden = event.stopped || event.total === 0;
      break;
    }
  }
}

function listen() {
  const source = new EventSource("/api/events?t=" + encodeURIComponent(TOKEN));
  source.onmessage = (message) => handle(JSON.parse(message.data));
  // EventSource reconnects by itself; the server replays the run so far
}

$("start").addEventListener("click", async () => {
  showError("");
  const options = readOptions();
  if (!options.folder) {
    showError("Choose your music folder first (File 1).");
    form.folder.focus();
    return;
  }
  saveOptions();
  setRunning(true);
  try {
    await api("/api/run", options);
  } catch (err) {
    setRunning(false);
    showError(err.message);
  }
});

$("stop").addEventListener("click", async () => {
  $("stop").disabled = true;
  $("status").textContent = "Stopping after the current song…";
  await api("/api/stop", {}).catch(() => {});
});

$("rescan").addEventListener("click", rescan);

// ---------- layout preview ----------

// The server lays out a fixed two-bar sample with the real formatter, so
// this always matches what a run will write.
let layoutTimer = null;
function queueLayout() {
  clearTimeout(layoutTimer);
  layoutTimer = setTimeout(updateLayout, 120);
}

async function updateLayout() {
  const { folder, ...options } = readOptions();
  const query = new URLSearchParams();
  for (const [key, value] of Object.entries(options)) query.set(key, String(value));
  try {
    const { source, lines, error } = await api("/api/layout?" + query);
    const list = $("layout-source");
    list.replaceChildren();
    for (const bar of [1, 2]) {
      const chords = source.filter((c) => c.bar === bar)
        .map((c) => `${c.chord} (${c.beats})`).join(", ");
      list.append(el("dt", {}, "Bar " + bar), el("dd", {}, chords));
    }
    $("layout-lines").textContent = error ? "(" + error + ")" : lines.join("\n");
  } catch (e) { /* preview is a nicety */ }
}

document.getElementById("options-title").closest("section")
  .addEventListener("input", queueLayout);

// ---------- start up ----------

(async function init() {
  loadOptions();
  showConfidence();
  updateLayout();
  try {
    const state = await api("/api/state");
    $("version").textContent = "v" + state.version;
    form.get("jobs").max = state.cpus;
    renderPlayers(state.devices);
    if (state.running) setRunning(true);
    listen();
  } catch (err) {
    showError(TOKEN
      ? "Can't reach ChordGlyph. Is its window still open?"
      : "Open ChordGlyph from its shortcut (this address is missing its key).");
  }
})();
