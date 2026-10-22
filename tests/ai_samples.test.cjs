const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const test = require("node:test");
const vm = require("node:vm");

class FakeClassList {
  constructor() { this.values = new Set(); }
  add(name) { this.values.add(name); }
  remove(name) { this.values.delete(name); }
  contains(name) { return this.values.has(name); }
  toggle(name, force) {
    if (force === undefined) force = !this.values.has(name);
    if (force) this.values.add(name); else this.values.delete(name);
    return force;
  }
}

class FakeElement {
  constructor(tagName = "div") {
    this.tagName = tagName;
    this.children = [];
    this.attributes = {};
    this.listeners = {};
    this.classList = new FakeClassList();
    this.disabled = false;
    this.textContent = "";
    this.value = "";
  }
  addEventListener(type, callback) { this.listeners[type] = callback; }
  async click() { if (!this.disabled && this.listeners.click) await this.listeners.click(); }
  setAttribute(name, value) { this.attributes[name] = String(value); }
  getAttribute(name) { return this.attributes[name] ?? null; }
  appendChild(child) { this.children.push(child); return child; }
  replaceChildren(...children) { this.children = children; }
}

function makeHarness(storage = new Map()) {
  const ids = [
    "piano-sample-generate", "piano-sample-select", "piano-sample-play", "piano-sample-stop", "piano-sample-status", "piano-sample-notes",
    "theremin-sample-generate", "theremin-sample-select", "theremin-sample-play", "theremin-sample-stop", "theremin-sample-status", "theremin-sample-notes",
    "theremin-sample-graph",
  ];
  const elements = Object.fromEntries(ids.map((id) => [id, new FakeElement(id.endsWith("-graph") ? "svg" : "div")]));
  const pianoKeys = [48, 49, 60, 61, 72].map((midi) => {
    const key = new FakeElement();
    key.setAttribute("data-midi", midi);
    key.classList.add("piano-key");
    key.classList.add([1, 3, 6, 8, 10].includes(midi % 12) ? "key-black" : "key-white");
    return key;
  });
  let onDomReady;
  const document = {
    getElementById: (id) => elements[id] || null,
    createElement: (tag) => new FakeElement(tag),
    createElementNS: (_namespace, tag) => new FakeElement(tag),
    addEventListener: (_name, callback) => { onDomReady = callback; },
    querySelectorAll(selector) {
      if (selector.startsWith("#piano-sample-keyboard")) {
        const activeOnly = selector.endsWith(".active");
        return pianoKeys.filter((key) => !activeOnly || key.classList.contains("active"));
      }
      if (selector.startsWith("#theremin-sample-graph")) {
        const markers = elements["theremin-sample-graph"].children.filter((child) => child.tagName === "circle");
        return selector.endsWith(".current") ? markers.filter((marker) => marker.classList.contains("current")) : markers;
      }
      return [];
    },
  };
  const timers = new Map();
  let timerId = 0;
  let now = 0;
  const audioEvents = [];
  const melodies = [];
  const failures = [];
  let fetchRequests = 0;
  const pendingResponses = [];
  const window = {
    localStorage: {
      getItem: (key) => storage.get(key) ?? null,
      setItem: (key, value) => storage.set(key, value),
    },
    audioEngine: {
      init: () => audioEvents.push(["init"]),
      resumeContext: () => audioEvents.push(["resume"]),
      noteOn: (midi) => audioEvents.push(["piano-on", midi]),
      noteOff: (midi) => audioEvents.push(["piano-off", midi]),
      updateTheremin: (freq, amp, muted) => audioEvents.push(["theremin", freq, amp, muted]),
    },
  };
  const context = {
    window, document,
    fetch: async (url, options) => {
      assert.match(url, /^\/api\/ai-samples\/(piano|theremin)$/);
      fetchRequests += 1;
      if (pendingResponses.length) {
        pendingResponses.shift();
        return new Promise((_resolve, reject) => options.signal.addEventListener("abort", () => reject(new Error("request timed out"))));
      }
      if (failures.length) {
        const failure = failures.shift();
        if (failure instanceof Error) throw failure;
        return { ok: false, json: async () => ({ detail: failure }) };
      }
      const notes = melodies.shift();
      return { ok: true, json: async () => ({ notes }) };
    },
    AbortController: class {
      constructor() {
        const listeners = [];
        this.signal = { addEventListener: (_event, callback) => listeners.push(callback) };
        this.abort = () => listeners.forEach((callback) => callback());
      }
    },
    Math: Object.assign(Object.create(Math), { random: (() => { let seed = 37; return () => { seed = (seed * 48271) % 2147483647; return seed / 2147483647; }; })() }),
    setTimeout(callback, delay) {
      const id = ++timerId;
      timers.set(id, { callback, at: now + delay });
      return id;
    },
    clearTimeout: (id) => timers.delete(id),
  };
  vm.runInNewContext(fs.readFileSync(path.join(__dirname, "../frontend/js/ai_samples.js"), "utf8"), context);
  onDomReady();

  function advance(ms) {
    const end = now + ms;
    while (true) {
      const next = [...timers.entries()].filter(([, timer]) => timer.at <= end).sort((a, b) => a[1].at - b[1].at)[0];
      if (!next) break;
      const [id, timer] = next;
      timers.delete(id);
      now = timer.at;
      timer.callback();
    }
    now = end;
  }
  return { elements, pianoKeys, audioEvents, melodies, failures, pendingResponses, window, advance, get fetchRequests() { return fetchRequests; } };
}

const sampleText = (element) => element.children.map((note) => note.textContent).join("|");

test("each instrument selects varied melodies from its offline library without network requests", async () => {
  const h = makeHarness();
  for (const instrument of ["piano", "theremin"]) {
    const generated = new Set();
    for (let i = 0; i < 10; i += 1) {
      await h.elements[`${instrument}-sample-generate`].click();
      generated.add(sampleText(h.elements[`${instrument}-sample-notes`]));
      assert.equal(h.elements[`${instrument}-sample-notes`].children.length, 6);
    }
    assert.equal(generated.size, 10);
  }
  assert.equal(h.fetchRequests, 0);
});

test("the selected local-library melodies persist separately and replay with each instrument's synthesis", async () => {
  const storage = new Map();
  const generated = makeHarness(storage);
  for (const instrument of ["piano", "theremin"]) {
    await generated.elements[`${instrument}-sample-generate`].click();
    await generated.elements[`${instrument}-sample-generate`].click();
  }
  const pianoSaved = JSON.parse(storage.get("airwave-piano-samples-v1")).samples;
  const thereminSaved = JSON.parse(storage.get("airwave-theremin-samples-v1")).samples.map((item) => item.notes);
  assert.equal(pianoSaved.length, 2);
  assert.equal(thereminSaved.length, 2);
  assert.notDeepEqual(pianoSaved[0].map((note) => note.midi), thereminSaved[0].map((note) => note.midi));

  const replay = makeHarness(storage);
  for (const instrument of ["piano", "theremin"]) {
    const selector = replay.elements[`${instrument}-sample-select`];
    assert.equal(selector.children.length, 2);
    for (let index = 0; index < 2; index += 1) {
      selector.value = String(index);
      selector.listeners.change({ target: selector });
      await replay.elements[`${instrument}-sample-play`].click();
      if (instrument === "piano") {
        const midi = JSON.parse(storage.get("airwave-piano-samples-v1")).samples[index][0].midi;
        assert.ok(replay.audioEvents.some((event) => event[0] === "piano-on" && event[1] === midi));
      } else {
        const midi = JSON.parse(storage.get("airwave-theremin-samples-v1")).samples[index].notes[0].midi;
        assert.ok(replay.audioEvents.some((event) => event[0] === "theremin" && event[2] === 0.42 && event[1] === 440 * Math.pow(2, (midi - 69) / 12)));
      }
    }
  }
  assert.equal(replay.fetchRequests, 0);
});

test("Theremin pitch visualization and playback continue to follow the chosen library melody", async () => {
  const h = makeHarness();
  await h.elements["theremin-sample-generate"].click();
  const graph = h.elements["theremin-sample-graph"];
  assert.equal(graph.children.filter((item) => item.tagName === "circle").length, h.elements["theremin-sample-notes"].children.length);
  await h.elements["theremin-sample-play"].click();
  assert.equal(graph.children.filter((item) => item.tagName === "circle" && item.classList.contains("current")).length, 1);
  assert.ok(h.audioEvents.some((event) => event[0] === "theremin" && event[2] === 0.42));
});
