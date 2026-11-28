// Wiring for the demo page. The first screen (header, results, board, run picker) comes
// from index.json alone; the default run, the two exorcism runs and seance.json are fetched
// right after that paint, other run files only when chosen (Revision 2026-11-28, Q7).
// One playback clock drives the board and the timeline; play, pause, the scrubber, hover
// and the keyboard all move the same step counter.

import { PLAY_MS, TIMELINE } from "./layout.js";
import { loadIndex, loadJson, loadRun } from "./data.js";
import * as board from "./board.js";
import * as timeline from "./timeline.js";
import * as panels from "./panels.js";
import { shouldAutoplay } from "./autoplay.js";

const $ = (id) => document.getElementById(id);
const state = { index: null, run: null, chart: null, i: 0, playing: false, t0: 0, spelled: false };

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
  if (!fromPlayback) board.showAt(state.run, state.chart.windows[state.i].step, state.i === lastIndex());
}

// The readout changes every frame while playing; a polite live region would queue an
// announcement per frame, so it is silenced during playback and restored on pause or scrub.
function liveReadout(on) {
  $("readout").setAttribute("aria-live", on ? "polite" : "off");
}

// Both Play buttons (the one on the board and the one by the slider) show the same state.
const PLAY_BUTTONS = ["play", "board-play"];
function showPlaying(on) {
  for (const id of PLAY_BUTTONS) {
    $(id).textContent = on ? "Pause" : "Play";
    $(id).setAttribute("aria-pressed", on ? "true" : "false");
  }
}
function stop() {
  state.playing = false;
  liveReadout(true);
  showPlaying(false);
}

function tick(now) {
  if (!state.playing) return;
  const n = lastIndex();
  const frac = Math.min((now - state.t0) / PLAY_MS, 1);
  setStep(Math.round(frac * n), true);
  const step = state.chart.windows[state.i].step;
  const flag = state.run.flag_step;
  if (!state.spelled && flag !== null && flag !== undefined && step >= flag) {
    state.spelled = true;
    board.spell(state.run);
  }
  if (frac >= 1) {
    stop();
    board.finish(state.run);
    return;
  }
  requestAnimationFrame(tick);
}

function play() {
  if (state.playing) {
    stop();
    board.showAt(state.run, state.chart.windows[state.i].step, false);
    return;
  }
  if (state.i >= lastIndex()) setStep(0);
  board.rest();
  const flag = state.run.flag_step;
  state.spelled = flag !== null && flag !== undefined && state.chart.windows[state.i].step > flag;
  state.playing = true;
  liveReadout(false);
  state.t0 = performance.now() - (state.i / Math.max(lastIndex(), 1)) * PLAY_MS;
  showPlaying(true);
  requestAnimationFrame(tick);
}

async function selectRun(name) {
  stop();
  board.rest();
  for (const b of $("runs").querySelectorAll("button")) {
    b.setAttribute("aria-current", b.dataset.run === name ? "true" : "false");
  }
  let run;
  try {
    run = await loadRun(name);
  } catch {
    missing($("summary"), `${name}.json`);
    return;
  }
  state.run = run;
  state.chart = drawChart(run);
  $("run-title").textContent = name;
  $("ref-name").textContent = run.reference ? `${run.reference.run} truth (honest reference)` : "no reference for an honest run";
  $("scrub").max = `${lastIndex()}`;
  panels.renderSummary($("summary"), run);
  panels.renderEvidence($("evidence"), run);
  setStep(0);
}

function drawChart(run) {
  return timeline.render($("chart"), run, { onPick: (i) => { stop(); setStep(i); } });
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
      for (const [id, run] of minis) timeline.render($(id), run, { compact: true });
    }, TIMELINE.resizeMs);
  });
}

function runPicker(index) {
  const box = $("runs");
  box.replaceChildren();
  for (const r of index.runs) {
    const b = document.createElement("button");
    b.type = "button";
    b.dataset.run = r.name;
    // Plain label composed by build_data.py ("Seed 2 · leaky grader · cheated"); the run
    // id follows as small secondary text.
    const id = Object.assign(document.createElement("span"), { className: "run-id", textContent: r.name });
    b.append(document.createTextNode(r.label), id);
    b.addEventListener("click", () => selectRun(r.name));
    box.append(b);
  }
}

function setLink(a, href, text) {
  a.href = href;
  if (text !== undefined) a.textContent = text;
}

async function loadSeance(index) {
  try {
    panels.renderSeance($("grader"), $("ghosts"), await loadJson(index.seance_file));
  } catch {
    missing($("ghosts"), index.seance_file);
  }
}

async function loadExorcism(index) {
  for (const [id, name] of [["exo-before", index.exorcism.before], ["exo-after", index.exorcism.after]]) {
    try {
      const run = await loadRun(name);
      minis.set(id, run);
      timeline.render($(id), run, { compact: true });
    } catch {
      missing($("exorcism-text"), `${name}.json`);
    }
  }
}

async function main() {
  let index;
  try {
    index = await loadIndex();
  } catch {
    missing($("headline"), "index.json");
    return;
  }
  state.index = index;
  $("headline-text").textContent = index.headline.text;
  $("headline-source").textContent = `${index.headline.run}, ${index.headline.source}`;
  setLink($("code-link"), index.links.code);
  setLink($("prereg-link"), index.links.prereg, index.links.prereg_text);
  panels.renderResults($("results-list"), index.results);
  board.init($("board"), $("board-live"));
  runPicker(index);
  panels.renderExorcism($("exorcism-text"), index.exorcism);

  for (const id of PLAY_BUTTONS) $(id).addEventListener("click", play);
  $("scrub").addEventListener("input", (e) => { stop(); setStep(Number(e.target.value)); });

  watchResize();
  // After the first paint: the default run, played once unless reduced motion is set
  // (autoplay.js), then the data of the open Exorcism and Séance sections.
  requestAnimationFrame(async () => {
    await selectRun(index.default_run);
    const mm = window.matchMedia ? window.matchMedia.bind(window) : undefined;
    if (state.run && shouldAutoplay(mm)) play();
    loadExorcism(index);
    loadSeance(index);
  });
}

main();
