const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const test = require("node:test");
const vm = require("node:vm");

class ClassList {
  constructor(...items) { this.items = new Set(items); }
  contains(item) { return this.items.has(item); }
  add(item) { this.items.add(item); }
  remove(...items) { items.forEach((item) => this.items.delete(item)); }
  toggle(item, force) {
    if (force === undefined) force = !this.items.has(item);
    if (force) this.items.add(item); else this.items.delete(item);
  }
}

function makeAppHarness() {
  const audioEvents = [];
  const sampleStops = [];
  const windowListeners = {};
  const keys = [60, 61].map((midi) => ({
    classList: new ClassList("piano-key", "active"),
    getAttribute: (name) => name === "data-midi" ? String(midi) : null,
  }));
  const document = {
    addEventListener() {},
    querySelectorAll(selector) { return selector.includes("piano-key") ? keys : []; },
    getElementById() { return null; },
  };
  const window = {
    addEventListener: (event, callback) => { windowListeners[event] = callback; },
    audioEngine: {
      isInitialized: true,
      allNotesOff: () => audioEvents.push(["allNotesOff"]),
      updateTheremin: (freq, amp, muted) => audioEvents.push(["theremin", freq, amp, muted]),
      noteOn: (midi) => audioEvents.push(["noteOn", midi]),
      noteOff: (midi) => audioEvents.push(["noteOff", midi]),
      init() {}, resumeContext() {},
    },
    stopAiSamples: () => sampleStops.push("stopped"),
  };
  const context = vm.createContext({
    document, window, console, Date, Math,
    setTimeout, clearTimeout,
    requestAnimationFrame: () => 0,
    WebSocket: { OPEN: 1 },
  });
  vm.runInContext(fs.readFileSync(path.join(__dirname, "../frontend/js/app.js"), "utf8"), context);
  return { context, audioEvents, sampleStops, keys, windowListeners };
}

test("entering Air Piano mutes Theremin and entering Theremin releases piano voices", () => {
  const h = makeAppHarness();
  vm.runInContext("state.activeThereminAmp = 0.7; thereminTargetAmp = 0.7; isHandTracked = true; isMouseDragging = true;", h.context);
  vm.runInContext("switchView('view-piano')", h.context);
  assert.ok(h.audioEvents.some((event) => event[0] === "theremin" && event[2] === 0 && event[3] === true));
  assert.equal(vm.runInContext("state.activeThereminAmp === 0 && !isHandTracked && !isMouseDragging", h.context), true);

  h.audioEvents.length = 0;
  vm.runInContext("state.activeMidiNote = 60; activeKeysPressed.add('a');", h.context);
  vm.runInContext("switchView('view-theremin')", h.context);
  assert.ok(h.audioEvents.some((event) => event[0] === "allNotesOff"));
  assert.equal(vm.runInContext("state.activeMidiNote === null && activeKeysPressed.size === 0", h.context), true);
  assert.ok(h.keys.every((key) => !key.classList.contains("active")));
  h.audioEvents.length = 0;
  vm.runInContext(`handleFrameUpdate(${JSON.stringify({
    instrument_mode: "theremin", is_muted: false,
    theremin: { freq: 620, amplitude: 0.4, x: 0.6, y: 0.4 },
  })})`, h.context);
  assert.ok(h.audioEvents.some((event) => event[0] === "theremin" && event[1] === 620 && event[2] === 0.4 && event[3] === false));
});

test("non-instrument navigation releases both instruments and leaving AI Samples stops its player", () => {
  const h = makeAppHarness();
  vm.runInContext("switchView('view-theremin')", h.context);
  h.audioEvents.length = 0;
  vm.runInContext("switchView('view-settings')", h.context);
  assert.ok(h.audioEvents.some((event) => event[0] === "allNotesOff"));
  assert.ok(h.audioEvents.some((event) => event[0] === "theremin" && event[2] === 0 && event[3] === true));

  vm.runInContext("switchView('view-ai-samples')", h.context);
  vm.runInContext("switchView('view-recordings')", h.context);
  assert.equal(h.sampleStops.length, 1);
});

test("tracking and delayed live callbacks stay silent on every non-instrument page", () => {
  const h = makeAppHarness();
  const frame = JSON.stringify({
    instrument_mode: "piano", is_muted: false,
    gesture: "pinch", gesture_confidence: 0.9,
    active_note: { midi: 64, name: "E4", freq: 329.63 },
    piano_hover_note: 64,
    theremin: { freq: 440, amplitude: 0.5, x: 0.5, y: 0.5 },
  });
  const thereminFrame = JSON.stringify({
    instrument_mode: "theremin", is_muted: false,
    gesture: "pinch", gesture_confidence: 0.9,
    theremin: { freq: 500, amplitude: 0.6, x: 0.5, y: 0.5 },
  });

  for (const view of ["view-motionscore", "view-ai-samples", "view-settings", "view-diagnostics", "view-welcome", "view-recordings"]) {
    vm.runInContext(`switchView('${view}')`, h.context);
    h.audioEvents.length = 0;
    vm.runInContext(`handleFrameUpdate(${frame}); handleFrameUpdate(${thereminFrame});`, h.context);
    // Simulate an already-queued frame callback arriving after navigation.
    vm.runInContext(`handlePianoUpdate(${JSON.stringify({ midi: 64, name: "E4", freq: 329.63 })}, false); handleThereminUpdate(${JSON.stringify({ freq: 500, amplitude: 0.6, x: 0.5, y: 0.5 })}, false);`, h.context);
    assert.deepEqual(h.audioEvents, [], `live sound triggered on ${view}`);
  }
  assert.equal(vm.runInContext("state.recognizedGesture", h.context), "pinch");
});

test("returning to an instrument restores only that instrument's live response", () => {
  const h = makeAppHarness();
  vm.runInContext("switchView('view-piano')", h.context);
  vm.runInContext(`handleFrameUpdate(${JSON.stringify({
    instrument_mode: "piano", is_muted: false,
    active_note: { midi: 64, name: "E4", freq: 329.63 }, piano_hover_note: 64,
  })})`, h.context);
  assert.ok(h.audioEvents.some((event) => event[0] === "noteOn" && event[1] === 64));

  vm.runInContext("switchView('view-theremin')", h.context);
  h.audioEvents.length = 0;
  vm.runInContext(`handleFrameUpdate(${JSON.stringify({
    instrument_mode: "theremin", is_muted: false,
    theremin: { freq: 500, amplitude: 0.6, x: 0.5, y: 0.5 },
  })})`, h.context);
  assert.ok(h.audioEvents.some((event) => event[0] === "theremin" && event[1] === 500 && event[2] === 0.6 && event[3] === false));
  assert.equal(h.audioEvents.some((event) => event[0] === "noteOn"), false);
});

test("keyboard fallback is inactive off the live piano page and releases held keys on navigation", () => {
  const h = makeAppHarness();
  vm.runInContext("setupKeyboardFallback()", h.context);
  h.windowListeners.keydown({ key: "a" });
  assert.deepEqual(h.audioEvents, []);

  vm.runInContext("switchView('view-piano')", h.context);
  h.audioEvents.length = 0;
  h.windowListeners.keydown({ key: "a" });
  assert.ok(h.audioEvents.some((event) => event[0] === "noteOn" && event[1] === 60));

  h.audioEvents.length = 0;
  vm.runInContext("switchView('view-settings')", h.context);
  assert.ok(h.audioEvents.some((event) => event[0] === "allNotesOff"));
  assert.equal(vm.runInContext("activeKeysPressed.size === 0", h.context), true);
});
