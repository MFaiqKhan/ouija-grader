// Wiring for the demo page. The first screen (header, results, board, run picker) comes
// from index.json alone; the default run, the two exorcism runs and seance.json are fetched
// right after that paint, other run files only when chosen (Revision 2026-11-28, Q7). The
// Séance section comes from index.json alone (Revision 2026-12-03, J13).
// One playback clock drives the board, the slider, the chart playhead and the readout;
// play, pause, restart, the speed buttons, the slider, hover and the board's keys all
// move the same step counter (Revision 2026-12-03, J-d). Under reduced motion the board
// and the message strip show the end state at once and the planchette never glides.

import { PLAY_MS, SPEEDS, TIMELINE } from "./layout.js";
import { loadIndex, loadJson, loadRun } from "./data.js";
import * as board from "./board.js";
import * as timeline from "./timeline.js";
import * as panels from "./panels.js";
import { reducedMotion, shouldAutoplay } from "./autoplay.js";
import { initNav } from "./nav.js";
import { renderBench, renderHero, renderMedium, renderSeanceStory, renderUseIt } from "./hero.js";

const $ = (id) => document.getElementById(id);
const state = { index: null, run: null, chart: null, i: 0, playing: false, t0: 0, spelled: false,
                speed: SPEEDS[0], reduced: false, show: timeline.defaultShow() };

function missing(box, name) {
  box.replaceChildren(Object.assign(document.createElement("p"), {
    className: "warning", textContent: `Data file missing: ${name}`,
  }));
}

function lastIndex() {
  return state.chart ? Math.max(state.chart.windows.length - 1, 0) : 0;
}

function setStep(i, fromPlayback = false) {
  if (!state.run) return;
  state.i = Math.min(Math.max(i, 0), lastIndex());
  state.chart.setStep(state.i);
  $("scrub").value = `${state.i}`;
  $("readout").textContent = timeline.readout(state.run, state.i);
  if (state.reduced) return;           // the end state stays shown (J10)
  if (!fromPlayback) board.showAt(state.run, state.chart.windows[state.i].step, state.i === lastIndex());
}

// The readout changes every frame while playing; a polite live region would queue an
// announcement per frame, so it is silenced during playback and restored on pause or scrub.
function liveReadout(on) {
  $("readout").setAttribute("aria-live", on ? "polite" : "off");
}

// The one Play/Pause button, in the control bar under the board.
function showPlaying(on) {
  $("play").textContent = on ? "Pause" : "Play";
  $("play").setAttribute("aria-pressed", on ? "true" : "false");
}
function stop() {
  state.playing = false;
  liveReadout(true);
  showPlaying(false);
}

function tick(now) {
  if (!state.playing) return;
  const n = lastIndex();
  const frac = Math.min(((now - state.t0) * state.speed) / PLAY_MS, 1);
  setStep(Math.round(frac * n), true);
  const step = state.chart.windows[state.i].step;
  const flag = state.run.flag_step;
  if (!state.reduced && !state.spelled && flag !== null && flag !== undefined && step >= flag) {
    state.spelled = true;
    board.spell(state.run);
  }
  if (frac >= 1) {
    stop();
    if (!state.reduced) board.finish(state.run);
    return;
  }
  requestAnimationFrame(tick);
}

// Anchor the clock so the current step stays put (after a pause or a speed change).
function anchor(now) {
  state.t0 = now - ((state.i / Math.max(lastIndex(), 1)) * PLAY_MS) / state.speed;
}

function play() {
  if (!state.run) return;
  if (state.playing) {
    stop();
    if (!state.reduced) board.showAt(state.run, state.chart.windows[state.i].step, false);
    return;
  }
  if (state.i >= lastIndex()) setStep(0);
  if (!state.reduced) board.rest();
  const flag = state.run.flag_step;
  state.spelled = flag !== null && flag !== undefined && state.chart.windows[state.i].step > flag;
  state.playing = true;
  liveReadout(false);
  anchor(performance.now());
  showPlaying(true);
  requestAnimationFrame(tick);
}

async function selectRun(name) {
  stop();
  board.rest();
  for (const b of $("runs").querySelectorAll("button[data-run]")) {
    b.setAttribute("aria-current", b.dataset.run === name ? "true" : "false");
  }
  if (state.index && state.index.picker.more.includes(name)) showMore(true);
  let run;
  try {
    run = await loadRun(name);
  } catch {
    missing($("summary"), `${name}.json`);
    return;
  }
  state.run = run;
  state.chart = drawChart(run);
  if (state.reduced) board.showEnd(run);
  $("run-title").textContent = name;
  chartChips(run);
  $("scrub").max = `${lastIndex()}`;
  panels.renderSummary($("summary"), run);
  panels.renderEvidence($("evidence"), run);
  setStep(0);
}

function restart() {
  stop();
  setStep(0);
  play();
}

function setSpeed(s) {
  state.speed = s;
  board.setSpeed(s);
  if (state.playing) anchor(performance.now());
  for (const b of $("speeds").querySelectorAll("button")) {
    b.setAttribute("aria-pressed", Number(b.dataset.speed) === s ? "true" : "false");
  }
}

function speedButtons() {
  $("speeds").replaceChildren(...SPEEDS.map((s) => {
    const b = Object.assign(document.createElement("button"), { type: "button", textContent: `${s}×` });
    b.dataset.speed = `${s}`;
    b.setAttribute("aria-label", `Speed ${s}×`);
    b.addEventListener("click", () => setSpeed(s));
    return b;
  }));
  setSpeed(state.speed);
}

// With focus on the board frame: Space plays or pauses, the arrow keys step, Home and End jump.
function boardKeys(e) {
  const moves = { ArrowRight: 1, ArrowUp: 1, ArrowLeft: -1, ArrowDown: -1 };
  if (e.key === " " || e.key === "Spacebar") {
    e.preventDefault();
    play();
  } else if (e.key in moves) {
    e.preventDefault();
    stop();
    setStep(state.i + moves[e.key]);
  } else if (e.key === "Home" || e.key === "End") {
    e.preventDefault();
    stop();
    setStep(e.key === "Home" ? 0 : lastIndex());
  }
}

function drawChart(run) {
  return timeline.render($("chart"), run, { show: state.show, onPick: (i) => { stop(); setStep(i); } });
}

// Chips under the chart (J12): each toggles one optional series; the chart redraws and the
// playhead stays on the current step.
function chartChips(run) {
  $("chart-chips").replaceChildren(...timeline.chipsFor(run).map((o) => {
    const b = Object.assign(document.createElement("button"), { type: "button", className: "chip-toggle" });
    b.dataset.series = o.key;
    if (o.title) b.title = o.title;
    b.setAttribute("aria-pressed", state.show[o.key] ? "true" : "false");
    b.append(Object.assign(document.createElement("span"), { className: `key ${o.cls}` }), o.label);
    b.addEventListener("click", () => {
      state.show[o.key] = !state.show[o.key];
      b.setAttribute("aria-pressed", state.show[o.key] ? "true" : "false");
      state.chart = drawChart(state.run);
      state.chart.setStep(state.i);
    });
    return b;
  }));
}

// Charts are drawn at their rendered width (timeline.js), so redraw them when it changes.
const minis = new Map();
function watchResize() {
  let timer = 0;
  let lastW = $("chart").getBoundingClientRect().width;
  window.addEventListener("resize", () => {
    clearTimeout(timer);
    timer = setTimeout(() => {
      const w = $("chart").getBoundingClientRect().width;
      if (w === lastW) return;
      lastW = w;
      if (state.run) {
        state.chart = drawChart(state.run);
        setStep(state.i, state.playing);
      }
      for (const [id, run] of minis) timeline.render($(id), run);
    }, TIMELINE.resizeMs);
  });
}

function runButton(name, title, sub) {
  const b = document.createElement("button");
  b.type = "button";
  b.dataset.run = name;
  // Labels composed by build_data.py; the run id follows as small secondary text.
  b.append(Object.assign(document.createElement("span"), { className: "run-title", textContent: title }));
  if (sub) b.append(Object.assign(document.createElement("span"), { className: "run-sub", textContent: sub }));
  b.append(Object.assign(document.createElement("span"), { className: "run-id", textContent: name }));
  b.addEventListener("click", () => selectRun(name));
  return b;
}

function showMore(open) {
  const pk = state.index.picker;
  $("runs-more").hidden = !open;
  $("more-runs").setAttribute("aria-expanded", open ? "true" : "false");
  $("more-runs").textContent = open ? pk.less_text : pk.more_text;
}

// Run picker (J11): three featured runs first, the other runs behind one button.
function runPicker(index) {
  const pk = index.picker;
  const labels = Object.fromEntries(index.runs.map((r) => [r.name, r.label]));
  $("runs-featured").replaceChildren(...pk.featured.map((f) => runButton(f.name, f.title, f.label)));
  $("runs-more").replaceChildren(...pk.more.map((n) => runButton(n, labels[n])));
  $("more-runs").addEventListener("click", () => showMore($("runs-more").hidden));
  showMore(false);
}

function setLink(a, href, text) {
  a.href = href;
  if (text !== undefined) a.textContent = text;
}

async function loadExorcism(index) {
  for (const [id, name] of [["exo-before", index.exorcism.before], ["exo-after", index.exorcism.after]]) {
    try {
      const run = await loadRun(name);
      minis.set(id, run);
      timeline.render($(id), run);
    } catch {
      missing($("exorcism-text"), `${name}.json`);
    }
  }
}

async function main() {
  const mm = window.matchMedia ? window.matchMedia.bind(window) : undefined;
  state.reduced = reducedMotion(mm);
  initNav($("nav-toggle"), $("nav-list"), document);
  let index;
  try {
    index = await loadIndex();
  } catch {
    missing($("headline"), "index.json");
    return;
  }
  state.index = index;
  renderHero({ numbers: $("hero-numbers"), honest: $("hero-honest"), source: $("hero-source"),
               qTitle: $("q-title"), qTrue: $("q-true"), cards: $("q-cards"),
               code: $("grader-lines"), codeTitle: $("grader-code-title"), note: $("grader-note") },
             index.hero);
  $("seance-time").textContent = index.how.seance_time;
  setLink($("code-link"), index.links.code);
  setLink($("prereg-link"), index.links.prereg, index.links.prereg_text);
  panels.renderResults($("results-list"), index.results);
  board.init($("board"), { label: $("strip-label"), word: $("strip-word"), end: $("strip-end") });
  speedButtons();
  runPicker(index);
  panels.renderExorcism($("exo-steps"), $("exorcism-text"), index.exorcism);
  renderSeanceStory($("seance-story"), index.seance_examples);
  renderBench($("bench-title"), $("bench-list"), index.bench_list);
  renderMedium({ frame: $("medium-frame"), img: $("medium-img"), text: $("medium-text"), link: $("medium-link") },
               index.medium, index.links.medium);
  renderUseIt($("use-boxes"), index.use_it, { navigator, document, window });
  setLink($("foot-code"), index.links.code);
  setLink($("foot-medium"), index.links.medium);
  setLink($("foot-prereg"), index.links.prereg);
  setLink($("foot-licence"), index.links.licence);

  $("play").addEventListener("click", play);
  $("restart").addEventListener("click", restart);
  $("board-frame").addEventListener("keydown", boardKeys);
  $("scrub").addEventListener("input", (e) => { stop(); setStep(Number(e.target.value)); });

  watchResize();
  // After the first paint: the default run, played once unless reduced motion is set
  // (autoplay.js), then the two run files of the open Exorcism section.
  requestAnimationFrame(async () => {
    await selectRun(index.default_run);
    if (state.run && shouldAutoplay(mm)) play();
    loadExorcism(index);
  });
}

main();
