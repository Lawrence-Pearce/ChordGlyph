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

const plural = (n, word) => `${n} ${word}${n === 1 ? "" : "s"}`;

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

// ---------- settings ----------

const SETTINGS_KEY = "chordglyph-settings";
// Layout each folder's charts were last made with, to spot unapplied changes
const APPLIED_KEY = "chordglyph-applied";
const LAYOUT_NAMES = ["compact_level", "subdivisions", "repeat_chord_names",
  "confidence_threshold", "ascii_only"];

const folderInput = $("folder");
const input = (name) => document.querySelector(`[name="${name}"]`);

function readOptions() {
  const radio = (name) => Number(document.querySelector(`[name="${name}"]:checked`).value);
  return {
    folder: folderInput.value.trim(),
    compact_level: radio("compact_level"),
    subdivisions: radio("subdivisions"),
    repeat_chord_names: input("repeat_chord_names").checked,
    ascii_only: input("ascii_only").checked,
    confidence_threshold: Number(input("confidence_threshold").value),
    jobs: Math.max(1, Number(input("jobs").value) || 1),
    existing: document.querySelector('[name="existing"]:checked').value,
  };
}

function layoutOf(options) {
  return JSON.stringify(LAYOUT_NAMES.map((name) => options[name]));
}

function readStore(key) {
  try { return JSON.parse(localStorage.getItem(key) || "null"); } catch (e) { return null; }
}
function writeStore(key, value) {
  try { localStorage.setItem(key, JSON.stringify(value)); } catch (e) {}
}

function saveOptions() {
  // What to do with existing charts is never remembered: every run starts
  // from "skip them", so nothing slow or sweeping happens by accident
  const { existing, ...options } = readOptions();
  writeStore(SETTINGS_KEY, options);
}

function setExisting(value) {
  document.querySelector(`[name="existing"][value="${value}"]`).checked = true;
  updatePlan();
}

function loadOptions() {
  const saved = readStore(SETTINGS_KEY);
  if (!saved) return;
  if (saved.folder) folderInput.value = saved.folder;
  for (const name of ["compact_level", "subdivisions"]) {
    const radio = document.querySelector(`[name="${name}"][value="${saved[name]}"]`);
    if (radio) radio.checked = true;
  }
  for (const name of ["repeat_chord_names", "ascii_only"]) {
    if (typeof saved[name] === "boolean") input(name).checked = saved[name];
  }
  if (saved.confidence_threshold !== undefined) {
    input("confidence_threshold").value = saved.confidence_threshold;
  }
  if (saved.jobs) input("jobs").value = saved.jobs;
}

function showConfidence() {
  const value = Number(input("confidence_threshold").value);
  $("confidence-out").textContent = value ? value.toFixed(2) : "off";
}
input("confidence_threshold").addEventListener("input", showConfidence);

document.addEventListener("change", () => {
  saveOptions();
  updatePlan();
  updateExistingHelp();
});

// ---------- the folder: what a run would do ----------

let scan = null;            // counts from /api/scan for the current folder
let scanFor = "";
let scanTimer = null;

function queueScan() {
  clearTimeout(scanTimer);
  scanTimer = setTimeout(runScan, 350);
}

async function runScan() {
  const folder = folderInput.value.trim();
  scanFor = folder;
  scan = null;
  if (!folder) { updatePlan(); return; }
  updatePlan("Counting songs…");
  try {
    const counts = await api("/api/scan?folder=" + encodeURIComponent(folder));
    if (scanFor === folder) scan = counts;
    updatePlan();
  } catch (err) {
    if (scanFor === folder) updatePlan(err.message);
  }
}

// Say exactly what pressing the button will do, so nobody runs the slow
// path by accident or misses that a layout change still needs applying
function updatePlan(override) {
  const plan = $("plan");
  const options = readOptions();
  updateApplyHint(options);
  if (override) { plan.textContent = override; return; }
  if (!options.folder) { plan.textContent = "Choose your music folder first (step 1)."; return; }
  if (!scan) { plan.textContent = ""; return; }
  if (scan.songs === 0) { plan.textContent = "No songs found in this folder."; return; }

  plan.replaceChildren();
  const charted = scan.cached + scan.uncached;
  if (options.existing === "relisten") {
    plan.append(el("span", { class: "is-slow" }, `All ${plural(scan.songs, "song")} will be listened to.`),
      " That takes as long as charting them the first time.");
    return;
  }
  const parts = [];
  parts.push(scan.new
    ? [el("strong", {}, plural(scan.new, "new song")), " to listen to (the slow part)."]
    : ["No new songs."]);
  if (charted && options.existing === "skip") {
    parts.push([`${plural(charted, "song")} with a chart already will be skipped.`]);
  }
  if (options.existing === "update") {
    if (scan.cached) {
      parts.push([el("strong", {}, plural(scan.cached, "chart")),
        " will get the current look from saved results, in seconds."]);
    }
    if (scan.uncached) {
      parts.push([`${plural(scan.uncached, "older chart")} without saved results will be skipped.`]);
    }
  }
  parts.forEach((part, i) => plan.append(...(i ? [" "] : []), ...part));
}

const EXISTING_HELP = {
  skip: "Only songs without a chart are listened to. The usual choice.",
  update: "Rebuilds their charts with the current look from what ChordGlyph " +
    "heard the first time. Takes seconds, no listening. Use it after changing step 2.",
  relisten: "Throws away what ChordGlyph heard and listens to every song again. " +
    "As slow as the first time: only worth it after a ChordGlyph update to the models.",
};
function updateExistingHelp() {
  $("existing-help").textContent = EXISTING_HELP[readOptions().existing];
}

// On the Look card: a nudge when the look has changed since this folder's
// charts were made, saying it's quick to apply
function updateApplyHint(options) {
  const hint = $("apply-hint");
  const applied = (readStore(APPLIED_KEY) || {})[options.folder];
  const charts = scan ? scan.cached : 0;
  const changed = applied !== undefined && applied !== layoutOf(options);
  hint.hidden = !(changed && charts && !running && options.existing === "skip");
  if (!hint.hidden) {
    $("apply-text").textContent = `Your ${plural(charts, "chart")} still use${charts === 1 ? "s" : ""} ` +
      "the old look. Updating them takes seconds, with no listening.";
  }
}

// "Update them": pick that option in step 3 and point at the button
$("apply-choose").addEventListener("click", () => {
  setExisting("update");
  updateExistingHelp();
  $("start").focus();
});

function rememberApplied(options) {
  const applied = readStore(APPLIED_KEY) || {};
  applied[options.folder] = layoutOf(options);
  writeStore(APPLIED_KEY, applied);
}

folderInput.addEventListener("input", () => { checkSlowFolder(); queueScan(); });

function setFolder(folder) {
  folderInput.value = folder;
  saveOptions();
  checkSlowFolder();
  runScan();
}

// ---------- players ----------

function versionText(version) {
  if (!version) return "Rockbox";
  return /^\d+(\.\d+)+$/.test(version) ? "Rockbox " + version : "Rockbox daily build " + version;
}

function playerRow(device, button, status) {
  return el("div", { class: "player" },
    el("span", { class: "player-bar", "aria-hidden": "true" }),
    el("span", { class: "player-text" },
      el("span", { class: "player-name" }, device.name),
      el("span", {}, versionText(device.version) + " · ",
        el("span", { class: "typed" }, device.mount)),
      status || ""),
    button);
}

// What's on the player now. Comparing with the latest release asks GitHub,
// so it follows the "Check for updates" setting.
const PLUGIN_STATES = {
  missing: ["", "Install the chord player"],
  installed: ["Chord player installed", "Reinstall"],
  current: ["Chord player up to date", "Reinstall"],
  outdated: ["A newer chord player is out", "Update the chord player"],
  // installed by an older ChordGlyph, which left .chord files hidden
  unregistered: ["Charts are hidden in the file browser", "Reinstall"],
};

async function showPluginStatus(device, status, button) {
  let state = "missing";
  try {
    const check = readStore("check-updates") === false ? "0" : "1";
    ({ state } = await api("/api/plugin-status?mount=" + encodeURIComponent(device.mount) +
                          "&check=" + check));
  } catch (err) {
    return;   // unplugged meanwhile: the next "Look again" tidies up
  }
  const [text, label] = PLUGIN_STATES[state] || PLUGIN_STATES.installed;
  status.textContent = text;
  status.hidden = !text;
  status.classList.toggle("is-new", state === "outdated" || state === "unregistered");
  if (!button.disabled) button.textContent = label;
  button.dataset.label = label;
}

let knownDevices = [];

// Charting straight off an old iPod's disk is slow: say so when the
// chosen folder is on a plugged-in player
function checkSlowFolder() {
  const folder = folderInput.value.trim();
  const sep = /[\\/]$/;
  const onPlayer = folder && knownDevices.some((d) => {
    const mount = d.mount.replace(sep, "");
    return folder === mount || folder.startsWith(mount + "/") || folder.startsWith(mount + "\\");
  });
  $("slow-warning").hidden = !onPlayer;
}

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
      onclick: () => setFolder(device.mount),
    }, "Use the music on it")));

    const status = el("span", { class: "player-status", hidden: "" });
    const button = el("button", {
      class: "button button-light", type: "button",
      onclick: (event) => installPlugin(device, event.currentTarget),
    }, "Install the chord player");
    plugin.append(playerRow(device, button, status));
    showPluginStatus(device, status, button);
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
      "Plugins › Applications › chord_player. After you restart the player, you can also " +
      "select a .chord file to open it.");
    button.textContent = "Installed";
  } catch (err) {
    result.className = "plugin-result is-error";
    result.replaceChildren(err.message);
    if (err.link) {
      result.append(" ", el("a", { href: err.link, target: "_blank", rel: "noopener" },
        "Open the download page"));
    }
    button.textContent = button.dataset.label || "Install the chord player";
    button.disabled = false;
  }
  result.hidden = false;
}

$("rescan").addEventListener("click", rescan);

// ---------- folder picker ----------

$("pick").addEventListener("click", async () => {
  const button = $("pick");
  button.disabled = true;
  try {
    const { folder } = await api("/api/pick-folder", { initial: folderInput.value });
    if (folder) setFolder(folder);
  } catch (err) {
    showError(err.message);
  } finally {
    button.disabled = false;
  }
});

// ---------- the terminal ----------

const log = $("log");
const bar = $("bar");
const MAX_LOG_LINES = 1500;
const SPIN = ["|", "/", "-", "\\"];
let spinTimer = null;
let running = false;
let tally = { charted: 0, updated: 0, failed: 0 };
let barState = { done: 0, total: 0, eta: null };

function formatDuration(seconds) {
  const s = Math.round(seconds);
  const h = Math.floor(s / 3600);
  const m = Math.floor((s % 3600) / 60);
  const sec = String(s % 60).padStart(2, "0");
  return h ? `${h}:${String(m).padStart(2, "0")}:${sec}` : `${m}:${sec}`;
}

// Keep following the log unless the reader has scrolled up to look at something
function logLine(...parts) {
  const atBottom = log.scrollHeight - log.scrollTop - log.clientHeight < 24;
  const line = el("p");
  for (const part of parts) {
    line.append(typeof part === "string" ? part : el("span", { class: part[0] }, part[1]));
  }
  log.append(line);
  while (log.childElementCount > MAX_LOG_LINES) log.firstElementChild.remove();
  if (atBottom) log.scrollTop = log.scrollHeight;
}

function idleLog() {
  log.replaceChildren();
  logLine(["t-dim", "ready. choose a folder, then press Make the charts."]);
  log.dataset.idle = "true";
}

// The first line of a run replaces the "ready" line
function clearIdle() {
  if (log.dataset.idle) log.replaceChildren();
  delete log.dataset.idle;
}

// [##########..........]  50%  16/32  eta 1:20
function drawBar() {
  const { done, total, eta } = barState;
  bar.hidden = total === 0;
  if (!total) return;
  const percent = Math.floor((100 * done) / total);
  const charW = parseFloat(getComputedStyle(bar).fontSize) * 0.78 || 10;
  const width = Math.max(10, Math.min(60, Math.floor(bar.clientWidth / charW) - 30));
  const filled = Math.round((width * done) / total);
  const etaText = done === total ? "" : `  eta ${eta == null ? "--:--" : formatDuration(eta)}`;
  bar.replaceChildren(
    "[", el("span", { class: "bar-fill" }, "#".repeat(filled)),
    el("span", { class: "bar-empty" }, ".".repeat(width - filled)), "]",
    `  ${String(percent).padStart(3)}%  ${done}/${total}${etaText}`);
  bar.setAttribute("aria-valuenow", percent);
}
new ResizeObserver(drawBar).observe(bar);

function setRunning(on) {
  running = on;
  $("start").disabled = on;
  $("stop").hidden = !on;
  $("stop").disabled = false;
  clearInterval(spinTimer);
  $("spinner").textContent = "";
  if (on) {
    let i = 0;
    spinTimer = setInterval(() => { $("spinner").textContent = SPIN[i++ % 4]; }, 120);
  }
  updateApplyHint(readOptions());
}

function showError(message) {
  const box = $("run-error");
  box.textContent = message;
  box.hidden = !message;
}

// Tabs: the layout preview, the log, or the newest chart written. The
// preview tab only exists on short windows; taller ones show it in step 2.
const SHORT = matchMedia("(min-width: 1000px) and (min-height: 600px) and (max-height: 959px)");
const TABS = { preview: $("preview"), log, chart: $("chart") };
function showTab(name) {
  if (name === "preview" && !SHORT.matches) name = "log";
  for (const [tab, body] of Object.entries(TABS)) {
    $("tab-" + tab).setAttribute("aria-selected", tab === name);
    body.hidden = tab !== name;
  }
  if (name === "log") log.scrollTop = log.scrollHeight;
}
for (const tab of Object.keys(TABS)) {
  $("tab-" + tab).addEventListener("click", () => showTab(tab));
}
SHORT.addEventListener("change", () => showTab(SHORT.matches && !running ? "preview" : "log"));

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
      $("chart-name").textContent = "# " + name;
      $("chart-text").textContent = lines.join("\n");
      $("tab-chart").disabled = false;
    } catch (e) { /* preview is a nicety */ }
  }, 2000);
}

function handle(event) {
  switch (event.type) {
    case "reset":
      // the server replays the current run after this, if there is one
      tally = { charted: 0, updated: 0, failed: 0 };
      barState = { done: 0, total: 0, eta: null };
      drawBar();
      if (!running) idleLog(); else log.replaceChildren();
      break;
    case "message":
      clearIdle();
      logLine(["t-dim", event.text]);
      break;
    case "start":
      clearIdle();
      setRunning(true);
      showTab("log");
      barState = { done: 0, total: event.total, eta: null };
      drawBar();
      break;
    case "file":
      setRunning(true);
      barState = { done: event.done, total: event.total, eta: event.eta };
      drawBar();
      if (event.error) {
        tally.failed++;
        logLine(["t-fail t-tag", "error"], event.name, ["t-dim", "  " + event.error]);
      } else if (event.reused) {
        tally.updated++;
        logLine(["t-ok t-tag", "updated"], event.name);
      } else {
        tally.charted++;
        logLine(["t-new t-tag", "charted"], event.name);
      }
      if (!event.error && event.output) queuePreview(event.output, event.name);
      break;
    case "fatal":
      logLine(["t-fail", "stopped: " + event.error]);
      showError("ChordGlyph stopped: " + event.error);
      break;
    case "done": {
      setRunning(false);
      if (event.total) {
        const parts = [];
        if (tally.charted) parts.push(`${tally.charted} charted`);
        if (tally.updated) parts.push(`${tally.updated} updated`);
        if (tally.failed) parts.push(`${tally.failed} couldn't be charted`);
        const word = event.stopped ? "stopped" : "finished";
        logLine(["t-ok", `${word}: ${parts.join(", ") || "nothing done"} in ${formatDuration(event.elapsed)}.`]);
        if (tally.failed) {
          logLine(["t-dim", "songs marked error are listed above with the reason."]);
        }
      }
      runScan();
      break;
    }
  }
}

let updating = false;   // the window has closed to update: stop reconnecting

function listen() {
  const source = new EventSource("/api/events?t=" + encodeURIComponent(TOKEN));
  source.onerror = () => { if (updating) source.close(); };
  source.onmessage = (message) => handle(JSON.parse(message.data));
  // EventSource reconnects by itself; the server replays the run so far
}

$("start").addEventListener("click", async () => {
  showError("");
  const options = readOptions();
  if (!options.folder) {
    showError("Choose your music folder first (step 1).");
    folderInput.focus();
    return;
  }
  saveOptions();
  setRunning(true);
  showTab("log");
  clearIdle();
  log.replaceChildren();
  logLine(["t-dim", "$ "], `chordglyph "${options.folder}"`);
  try {
    await api("/api/run", options);
    rememberApplied(options);
    // back to the usual choice, so the next press only does new songs
    setExisting("skip");
    updateExistingHelp();
  } catch (err) {
    setRunning(false);
    logLine(["t-fail", err.message]);
    showError(err.message);
  }
});

$("stop").addEventListener("click", async () => {
  $("stop").disabled = true;
  logLine(["t-dim", "stopping after the current song…"]);
  await api("/api/stop", {}).catch(() => {});
});

// ---------- layout preview ----------

// The server lays out a fixed two-bar sample with the real formatter, so
// this always matches what a run will write.
let layoutTimer = null;
function queueLayout() {
  clearTimeout(layoutTimer);
  layoutTimer = setTimeout(updateLayout, 120);
}

async function updateLayout() {
  const { folder, existing, jobs, ...options } = readOptions();
  const query = new URLSearchParams();
  for (const [key, value] of Object.entries(options)) query.set(key, String(value));
  try {
    const { source, lines, error } = await api("/api/layout?" + query);
    const bars = [...new Set(source.map((c) => c.bar))];
    const sample = bars.map((barNo) => source
      .filter((c) => c.bar === barNo)
      .map((c) => `${c.chord} (${c.beats})`).join(", ")).join(" | ");
    const text = error ? "(" + error + ")" : lines.join("\n");
    $("layout-source").textContent = "#   " + sample;
    $("look-source").textContent = sample;
    $("layout-lines").textContent = text;
    $("look-lines").textContent = text;
  } catch (e) { /* preview is a nicety */ }
}

// Changing the look shows its preview, unless a run's log is being watched
$("look-title").closest("section").addEventListener("input", () => {
  queueLayout();
  updatePlan();
  if (!running && SHORT.matches) showTab("preview");
});

// ---------- updates ----------
// Only a check: nothing is downloaded until the Update button is pressed.

const DAY_MS = 24 * 60 * 60 * 1000;
let currentVersion = "";

function linkTo(href, text) {
  return el("a", { href, target: "_blank", rel: "noopener" }, text);
}

function showUpdate(info) {
  const notice = $("update-notice");
  if (!info || !info.newer || readStore("update-dismissed") === info.latest) {
    notice.hidden = true;
    return;
  }
  const later = el("button", { type: "button" }, "Not now");
  later.addEventListener("click", () => {
    writeStore("update-dismissed", info.latest);
    notice.hidden = true;
  });
  let action;
  if (info.can_update) {
    action = el("button", { type: "button", class: "update-go" }, "Update");
    action.addEventListener("click", () => startUpdate(info, action));
  } else {
    action = el("a", { href: info.notes_url, target: "_blank", rel: "noopener",
                       class: "update-go" }, "Download");
  }
  notice.className = "update-notice";
  notice.replaceChildren(el("b", {}, "ChordGlyph " + info.latest + " is out."),
    linkTo(info.notes_url, "What's new"), action, later);
  notice.hidden = false;
}

async function checkUpdates(force) {
  if (!force) {
    if (readStore("check-updates") === false) return null;
    const last = readStore("update-last");
    if (last && last.current === currentVersion && Date.now() - last.at < DAY_MS) {
      showUpdate(last.info);
      return last.info;
    }
  }
  try {
    const info = await api("/api/update");
    writeStore("update-last", { at: Date.now(), current: currentVersion, info });
    showUpdate(info);
    return info;
  } catch (err) {
    if (force) throw err;
    return null;   // offline, or GitHub is busy: try again next time
  }
}

async function startUpdate(info, button) {
  const ok = confirm(
    "Update ChordGlyph to " + info.latest + "?\n\n" +
    "ChordGlyph will close and its installer will run in the ChordGlyph window. " +
    "It reopens here when it's done, usually in a minute or two. " +
    "Your charts and settings are kept.");
  if (!ok) return;
  const notice = $("update-notice");
  button.disabled = true;
  button.textContent = "Downloading…";
  try {
    await api("/api/update", {});
    updating = true;
    notice.replaceChildren(el("b", {}, "Updating to " + info.latest + "."),
      " Follow the installer in the ChordGlyph window. A new page opens when it's done, " +
      "and you can close this one.");
  } catch (err) {
    notice.className = "update-notice is-error";
    notice.replaceChildren(err.message);
    if (err.link) notice.append(linkTo(err.link, "Open the download page"));
  }
}

const checkBox = $("check-updates");
checkBox.checked = readStore("check-updates") !== false;
checkBox.addEventListener("change", () => {
  writeStore("check-updates", checkBox.checked);
  if (!checkBox.checked) $("update-notice").hidden = true;
});

$("check-now").addEventListener("click", async () => {
  const button = $("check-now");
  const result = $("check-result");
  button.disabled = true;
  result.textContent = "Checking…";
  try {
    const info = await checkUpdates(true);
    if (info.newer) {
      localStorage.removeItem("update-dismissed");
      showUpdate(info);
      result.textContent = "ChordGlyph " + info.latest + " is out.";
    } else {
      result.textContent = "You have the latest version.";
    }
  } catch (err) {
    result.textContent = err.message;
  } finally {
    button.disabled = false;
  }
});

// Close the version menu when clicking elsewhere
document.addEventListener("click", (event) => {
  const menu = $("version-menu");
  if (menu.open && !menu.contains(event.target)) menu.open = false;
});

// ---------- start up ----------

(async function init() {
  loadOptions();
  showConfidence();
  updateExistingHelp();
  updateLayout();
  idleLog();
  showTab("preview");
  try {
    const state = await api("/api/state");
    currentVersion = state.version;
    $("version").textContent = "v" + state.version;
    input("jobs").max = state.cpus;
    renderPlayers(state.devices);
    if (state.running) { setRunning(true); showTab("log"); }
    runScan();
    listen();
    checkUpdates(false);
  } catch (err) {
    showError(TOKEN
      ? "Can't reach ChordGlyph. Is its window still open?"
      : "Open ChordGlyph from its shortcut (this address is missing its key).");
  }
})();
