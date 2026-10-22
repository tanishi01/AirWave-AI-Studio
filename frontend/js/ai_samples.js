/* AI-composed sample playback using the studio's existing Web Audio engine. */
(() => {
  const STORAGE_KEY = "airwave-ai-samples-v1";
  const PIANO_STORAGE_KEY = "airwave-piano-samples-v1";
  const THEREMIN_STORAGE_KEY = "airwave-theremin-samples-v1";
  const THEREMIN_HISTORY_LIMIT = 8;
  const PIANO_MELODIES = [
    [[60,.3],[64,.3],[67,.42],[64,.3],[60,.48],[55,.48]], [[60,.28],[62,.28],[64,.4],[67,.4],[64,.28],[60,.5]],
    [[62,.3],[65,.3],[69,.42],[67,.3],[65,.3],[62,.5]], [[64,.28],[67,.28],[72,.42],[69,.3],[67,.3],[64,.5]],
    [[65,.3],[69,.3],[72,.42],[74,.3],[72,.3],[69,.5]], [[67,.28],[71,.28],[74,.4],[71,.28],[67,.28],[62,.5]],
    [[60,.25],[67,.25],[64,.4],[69,.25],[67,.4],[60,.5]], [[62,.3],[69,.3],[65,.42],[71,.3],[69,.3],[62,.5]],
    [[64,.28],[72,.28],[69,.42],[67,.28],[64,.4],[60,.5]], [[65,.3],[72,.3],[69,.42],[74,.3],[72,.3],[65,.5]],
    [[67,.25],[74,.25],[71,.4],[76,.25],[74,.4],[67,.5]], [[60,.3],[62,.25],[67,.4],[65,.25],[64,.4],[60,.5]],
  ];
  const THEREMIN_MELODIES = [
    [[67,.36],[72,.32],[76,.4],[79,.32],[76,.4],[72,.5]], [[69,.32],[74,.36],[77,.42],[81,.32],[77,.4],[74,.5]],
    [[65,.35],[69,.3],[72,.42],[76,.32],[72,.4],[69,.5]], [[72,.3],[76,.3],[79,.42],[84,.34],[79,.42],[76,.5]],
    [[67,.32],[74,.36],[71,.42],[79,.32],[76,.4],[72,.5]], [[69,.34],[72,.3],[77,.42],[74,.3],[72,.4],[69,.5]],
    [[64,.34],[69,.3],[72,.42],[79,.32],[76,.4],[72,.5]], [[71,.32],[76,.36],[79,.42],[83,.32],[79,.4],[76,.5]],
    [[67,.3],[71,.3],[74,.42],[79,.32],[74,.4],[71,.5]], [[72,.34],[79,.3],[76,.42],[84,.32],[81,.4],[76,.5]],
    [[65,.32],[72,.36],[76,.42],[81,.32],[76,.4],[72,.5]], [[69,.3],[76,.3],[81,.42],[77,.32],[74,.4],[69,.5]],
  ];
  function readCachedSamples() {
    try {
      const stored = JSON.parse(window.localStorage.getItem(STORAGE_KEY) || "{}");
      return {
        piano: Array.isArray(stored.piano) ? stored.piano.filter(isValidSample).slice(-2) : [],
        theremin: Array.isArray(stored.theremin) ? stored.theremin.filter(isValidSample).slice(-2) : [],
      };
    } catch (_error) {
      return { piano: [], theremin: [] };
    }
  }
  function readInstrumentCache(key, legacySamples) {
    try {
      const stored = JSON.parse(window.localStorage.getItem(key) || "null");
      if (Array.isArray(stored)) return { library: stored.filter(isValidSample).slice(-2), recent: [] };
      if (stored && typeof stored === "object") {
        const library = Array.isArray(stored.samples) ? stored.samples.filter(isValidSample).slice(-2) : [];
        const recent = Array.isArray(stored.recent) ? stored.recent.filter((item) => typeof item === "string").slice(-THEREMIN_HISTORY_LIMIT) : [];
        return { library, recent };
      }
    } catch (_error) { /* Ignore unavailable or malformed cache data. */ }
    return { library: legacySamples, recent: [] };
  }
  function readThereminCache(legacySamples) {
    try {
      const stored = JSON.parse(window.localStorage.getItem(THEREMIN_STORAGE_KEY) || "null");
      if (Array.isArray(stored)) return { library: stored.filter(isValidSample).slice(-2), sources: [], recent: [] };
      if (stored && typeof stored === "object") {
        return {
          library: Array.isArray(stored.samples) ? stored.samples.filter((item) => item && isValidSample(item.notes)).slice(-2).map((item) => item.notes) : [],
          sources: Array.isArray(stored.samples) ? stored.samples.filter((item) => item && isValidSample(item.notes)).slice(-2).map((item) => item.source === "local" ? "local" : "ai") : [],
          recent: Array.isArray(stored.recent) ? stored.recent.filter((item) => typeof item === "string").slice(-THEREMIN_HISTORY_LIMIT) : [],
        };
      }
    } catch (_error) { /* Ignore unavailable or malformed cache data. */ }
    return { library: legacySamples, sources: legacySamples.map(() => "ai"), recent: [] };
  }
  function isValidSample(notes) {
    return Array.isArray(notes) && notes.length >= 3 && notes.length <= 8 &&
      notes.every((note) => note && Number.isInteger(note.midi) && note.midi >= 0 && note.midi <= 127 &&
        Number.isFinite(note.duration) && note.duration > 0 && note.duration <= 10 && typeof note.name === "string" && note.name.trim().length > 0);
  }
  const cachedSamples = readCachedSamples();
  const cachedPiano = readInstrumentCache(PIANO_STORAGE_KEY, cachedSamples.piano);
  const cachedTheremin = readThereminCache(cachedSamples.theremin);
  const samples = {
    piano: { currentMidi: null, timer: null, library: cachedPiano.library, recent: cachedPiano.recent, selectedIndex: cachedPiano.library.length - 1, notes: cachedPiano.library.at(-1) || [], index: 0, playing: false, generating: false },
    theremin: { currentMidi: null, timer: null, library: cachedTheremin.library, sources: cachedTheremin.sources, recent: cachedTheremin.recent, selectedIndex: cachedTheremin.library.length - 1, notes: cachedTheremin.library.at(-1) || [], index: 0, playing: false },
  };
  const elementIds = {
    piano: { generate: "piano-sample-generate", play: "piano-sample-play", stop: "piano-sample-stop", status: "piano-sample-status", notes: "piano-sample-notes", select: "piano-sample-select" },
    theremin: { generate: "theremin-sample-generate", play: "theremin-sample-play", stop: "theremin-sample-stop", status: "theremin-sample-status", notes: "theremin-sample-notes", select: "theremin-sample-select" },
  };
  let generationCount = 0;

  function syncPlayButtons() {
    Object.keys(samples).forEach((instrument) => {
      const button = document.getElementById(elementIds[instrument].play);
      if (button) button.disabled = generationCount > 0 || samples[instrument].notes.length === 0;
    });
  }

  function saveSamples() {
    try {
      window.localStorage.setItem(PIANO_STORAGE_KEY, JSON.stringify({ samples: samples.piano.library, recent: samples.piano.recent.slice(-THEREMIN_HISTORY_LIMIT) }));
    } catch (_error) {
      // Keep playback available for this session if browser storage is unavailable.
    }
  }

  function saveThereminSamples() {
    const sample = samples.theremin;
    try {
      window.localStorage.setItem(THEREMIN_STORAGE_KEY, JSON.stringify({
        samples: sample.library.map((notes, index) => ({ notes, source: sample.sources[index] || "ai" })),
        recent: sample.recent.slice(-THEREMIN_HISTORY_LIMIT),
      }));
    } catch (_error) { /* Keep playback available for this session if browser storage is unavailable. */ }
  }

  function sequenceKey(notes) {
    return notes.map((note) => note.midi).join(",");
  }

  function selectLibraryMelody(instrument, recent) {
    const names = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"];
    const library = instrument === "piano" ? PIANO_MELODIES : THEREMIN_MELODIES;
    const candidates = library.map((melody) => melody.map(([midi, duration]) => ({
      midi, name: `${names[midi % 12]}${Math.floor(midi / 12) - 1}`, duration,
    })));
    const unseen = candidates.filter((notes) => !recent.includes(sequenceKey(notes)));
    const choices = unseen.length ? unseen : candidates;
    return choices[Math.floor(Math.random() * choices.length)];
  }

  function saveGeneratedSample(instrument, notes, source) {
    const sample = samples[instrument];
    sample.library.push(notes);
    sample.library = sample.library.slice(-2);
    sample.selectedIndex = sample.library.length - 1;
    sample.notes = sample.library[sample.selectedIndex];
    if (instrument === "theremin") {
      sample.sources.push(source);
      sample.sources = sample.sources.slice(-2);
      sample.recent.push(sequenceKey(notes));
      sample.recent = sample.recent.slice(-THEREMIN_HISTORY_LIMIT);
      saveThereminSamples();
    } else {
      sample.recent.push(sequenceKey(notes));
      sample.recent = sample.recent.slice(-THEREMIN_HISTORY_LIMIT);
      saveSamples();
    }
  }

  function renderSampleOptions(instrument) {
    const sample = samples[instrument];
    const selector = document.getElementById(elementIds[instrument].select);
    if (!selector) return;
    selector.replaceChildren();
    if (!sample.library.length) {
      const option = document.createElement("option");
      option.value = "";
      option.textContent = "No saved samples";
      selector.appendChild(option);
      selector.disabled = true;
      return;
    }
    sample.library.forEach((_notes, index) => {
      const option = document.createElement("option");
      option.value = String(index);
      const source = instrument === "theremin" && sample.sources[index] !== "local" ? " (AI)" : "";
      option.textContent = `Sample ${index + 1}${source}`;
      selector.appendChild(option);
    });
    selector.value = String(sample.selectedIndex);
    selector.disabled = sample.library.length < 2;
  }

  function selectSample(instrument, index) {
    const sample = samples[instrument];
    if (!Number.isInteger(index) || !sample.library[index]) return;
    stop(instrument);
    sample.selectedIndex = index;
    sample.notes = sample.library[index];
    renderNotes(instrument, sample.notes);
    if (instrument === "theremin") renderPitchGraph(sample.notes);
    syncPlayButtons();
    const source = instrument === "theremin" ? ` (${sample.sources[index] === "local" ? "from local library" : "AI-generated"})` : "";
    setStatus(instrument, `Sample ${index + 1} ready${source}.`);
  }

  function setStatus(instrument, message, isError = false) {
    const node = document.getElementById(elementIds[instrument].status);
    if (node) {
      node.textContent = message;
      node.setAttribute("aria-live", "polite");
      node.classList.toggle("error", isError);
    }
  }

  function renderNotes(instrument, notes) {
    const list = document.getElementById(elementIds[instrument].notes);
    if (!list) return;
    list.replaceChildren();
    notes.forEach((note) => {
      const item = document.createElement("li");
      item.textContent = `${note.name} — ${note.duration.toFixed(2)} s`;
      list.appendChild(item);
    });
  }

  function clearVisualization(instrument) {
    if (instrument === "piano") {
      document.querySelectorAll("#piano-sample-keyboard .piano-key.active, #piano-sample-keyboard .piano-key.preview")
        .forEach((key) => key.classList.remove("active", "preview"));
      return;
    }
    document.querySelectorAll("#theremin-sample-graph .pitch-point.current").forEach((point) => point.classList.remove("current"));
  }

  function showCurrentNote(instrument, note, noteIndex) {
    clearVisualization(instrument);
    if (instrument === "piano") {
      document.querySelectorAll("#piano-sample-keyboard .piano-key").forEach((key) => {
        key.classList.toggle("active", Number(key.getAttribute("data-midi")) === note.midi);
      });
      return;
    }
    document.querySelectorAll("#theremin-sample-graph .pitch-point").forEach((point) => {
      point.classList.toggle("current", Number(point.getAttribute("data-note-index")) === noteIndex);
    });
  }

  function renderPitchGraph(notes) {
    const graph = document.getElementById("theremin-sample-graph");
    if (!graph) return;
    graph.replaceChildren();
    if (!notes.length) return;

    const svg = "http://www.w3.org/2000/svg";
    const values = notes.map((note) => note.midi);
    const min = Math.min(...values);
    const range = Math.max(...values) - min || 1;
    const points = notes.map((note, index) => ({
      note,
      index,
      x: notes.length === 1 ? 300 : 24 + index * (552 / (notes.length - 1)),
      y: 112 - ((note.midi - min) / range) * 78,
    }));
    const line = document.createElementNS(svg, "polyline");
    line.setAttribute("class", "pitch-line");
    line.setAttribute("points", points.map((point) => `${point.x},${point.y}`).join(" "));
    graph.appendChild(line);

    points.forEach((point) => {
      const marker = document.createElementNS(svg, "circle");
      marker.setAttribute("class", "pitch-point");
      marker.setAttribute("data-note-index", String(point.index));
      marker.setAttribute("cx", String(point.x));
      marker.setAttribute("cy", String(point.y));
      marker.setAttribute("r", "5");
      graph.appendChild(marker);

      const label = document.createElementNS(svg, "text");
      label.setAttribute("class", "pitch-label");
      label.setAttribute("x", String(point.x));
      label.setAttribute("y", String(Math.max(12, point.y - 10)));
      label.textContent = point.note.name;
      graph.appendChild(label);
    });
  }

  function stop(instrument) {
    const sample = samples[instrument];
    if (!sample) return;
    clearTimeout(sample.timer);
    sample.timer = null;
    sample.playing = false;
    if (sample.currentMidi !== null && window.audioEngine) {
      if (instrument === "piano") window.audioEngine.noteOff(sample.currentMidi);
      else {
        const freq = 440 * Math.pow(2, (sample.currentMidi - 69) / 12);
        window.audioEngine.updateTheremin(freq, 0, true);
      }
      sample.currentMidi = null;
    }
    clearVisualization(instrument);
    const playButton = document.getElementById(elementIds[instrument].play);
    const stopButton = document.getElementById(elementIds[instrument].stop);
    if (playButton) playButton.disabled = generationCount > 0 || sample.notes.length === 0;
    if (stopButton) stopButton.disabled = true;
  }

  function stopAll() {
    stop("piano");
    stop("theremin");
  }

  function playNext(instrument) {
    const sample = samples[instrument];
    if (!sample.playing || sample.index >= sample.notes.length) {
      stop(instrument);
      setStatus(instrument, "Playback complete.");
      return;
    }
    const noteIndex = sample.index++;
    const note = sample.notes[noteIndex];
    sample.currentMidi = note.midi;
    const freq = 440 * Math.pow(2, (note.midi - 69) / 12);
    showCurrentNote(instrument, note, noteIndex);
    if (instrument === "piano") window.audioEngine.noteOn(note.midi, 0.7);
    else window.audioEngine.updateTheremin(freq, 0.42, false);

    sample.timer = setTimeout(() => {
      if (!sample.playing) return;
      if (instrument === "piano") window.audioEngine.noteOff(note.midi);
      else window.audioEngine.updateTheremin(freq, 0, true);
      sample.currentMidi = null;
      clearVisualization(instrument);
      sample.timer = setTimeout(() => playNext(instrument), 25);
    }, note.duration * 1000);
  }

  async function generate(instrument) {
    const sample = samples[instrument];
    if (sample.generating) return;
    sample.generating = true;
    stopAll();
    generationCount += 1;
    syncPlayButtons();
    const button = document.getElementById(elementIds[instrument].generate);
    if (button) button.disabled = true;
    setStatus(instrument, "Generating melody...");
    try {
      const notes = selectLibraryMelody(instrument, sample.recent);
      saveGeneratedSample(instrument, notes, "local");
      renderSampleOptions(instrument);
      renderNotes(instrument, notes);
      if (instrument === "theremin") renderPitchGraph(notes);
      syncPlayButtons();
    } finally {
      sample.generating = false;
      if (button) button.disabled = false;
      generationCount = Math.max(0, generationCount - 1);
      syncPlayButtons();
    }
  }

  function bind(instrument) {
    const sample = samples[instrument];
    sample.notes = sample.library[sample.selectedIndex] || [];
    renderSampleOptions(instrument);
    renderNotes(instrument, sample.notes);
    if (instrument === "theremin") renderPitchGraph(sample.notes);
    if (sample.notes.length) {
      const source = instrument === "theremin" ? ` (${sample.sources[sample.selectedIndex] === "local" ? "from local library" : "AI-generated"})` : "";
      setStatus(instrument, `Sample ${sample.selectedIndex + 1} ready${source}.`);
    }
    document.getElementById(elementIds[instrument].generate)?.addEventListener("click", () => generate(instrument));
    document.getElementById(elementIds[instrument].select)?.addEventListener("change", (event) => {
      const index = Number(event.target.value);
      if (Number.isInteger(index)) selectSample(instrument, index);
    });
    document.getElementById(elementIds[instrument].play)?.addEventListener("click", () => {
      const sample = samples[instrument];
      if (!sample.notes.length || generationCount > 0) return;
      stopAll();
      window.audioEngine.init();
      window.audioEngine.resumeContext();
      sample.index = 0;
      sample.playing = true;
      const playButton = document.getElementById(elementIds[instrument].play);
      const stopButton = document.getElementById(elementIds[instrument].stop);
      if (playButton) playButton.disabled = true;
      if (stopButton) stopButton.disabled = false;
      setStatus(instrument, "Playing melody…");
      playNext(instrument);
    });
    document.getElementById(elementIds[instrument].stop)?.addEventListener("click", () => {
      stop(instrument);
      setStatus(instrument, "Playback stopped.");
    });
  }

  window.stopAiSamples = stopAll;
  document.addEventListener("DOMContentLoaded", () => {
    bind("piano");
    bind("theremin");
  });
})();
