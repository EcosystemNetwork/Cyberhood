// Background sound: a quiet loop for the place you're in (they blend as you walk between
// places) and a calm tune now and then outdoors. The files are in game/assets/ambience, made
// by tools/sfx/ambience.py. Shares the sound effects' audio, mute and volume (sfx.js).
//
//   ambience.set(sceneMix({ town: 1, night: 0.2 }), true);  // call it as often as you like
//
// Each file loads only when it is first needed, and nothing loads while muted.
import { sfx } from './sfx.js';

export const LOOPS = ['meadow', 'night', 'town', 'shore', 'mine', 'crowd', 'room'];
const LOOP_START = 0.25, LOOP_LEN = 25; // each file is 25 s plus its first half second again
const FIRST_TUNE = 6, TUNE_GAP = 75;    // seconds before the first tune, and of quiet between tunes

// How loud each loop is in a place. town, shore and night run 0..1.
export function sceneMix({ mine = false, room = false, pit = false, town = 0, shore = 0, night = 0 } = {}) {
  if (mine) return { mine: 1 };
  if (room) return { room: 1 };
  if (pit) return { crowd: 1 };
  const land = 1 - shore * 0.6; // the waves cover some of it
  const mix = {
    shore,
    town: town * land * (1 - night * 0.75), // the market empties after dark
    meadow: (1 - night) * land * (1 - town * 0.7),
    night: night * land * (1 - town * 0.4),
  };
  return Object.fromEntries(Object.entries(mix).filter(([, v]) => v > 0.02));
}

const buffers = {}; // name -> promise of a decoded file (null if it can't load)
const load = (ctx, name) => buffers[name] ||= fetch(new URL(`../assets/ambience/${name}.mp3`, import.meta.url))
  .then((r) => (r.ok ? r.arrayBuffer() : Promise.reject(r.status))).then((b) => ctx.decodeAudioData(b)).catch(() => null);

const beds = {}; // name -> { gain, src }
let want = {}, tune = null, tuneAt = Infinity, tuneWanted = false;

async function startBed(ctx, bus, name) {
  const bed = beds[name] = { gain: ctx.createGain(), src: null };
  bed.gain.gain.value = 0;
  const buf = await load(ctx, name);
  if (!buf) return; // stays in beds, so a missing file isn't asked for again
  const src = bed.src = ctx.createBufferSource();
  src.buffer = buf;
  src.loop = true;
  src.loopStart = LOOP_START;
  src.loopEnd = LOOP_START + LOOP_LEN;
  src.connect(bed.gain).connect(bus);
  src.start(0, LOOP_START + Math.random() * LOOP_LEN); // not the same birds on every visit
  bed.gain.gain.setTargetAtTime(want[name] || 0, ctx.currentTime, 1);
}

async function startTune(ctx, bus) {
  tuneAt = Infinity;
  const buf = await load(ctx, 'music');
  if (!buf || !tuneWanted) return;
  const src = ctx.createBufferSource();
  tune = { src };
  src.buffer = buf;
  src.connect(bus);
  src.onended = () => { tune = null; tuneAt = ctx.currentTime + TUNE_GAP; };
  src.start();
}

export const ambience = {
  set(mix, music = false) {
    const audio = sfx.audio;
    if (!audio || sfx.muted) return; // the bus is silent while muted; catch up on the next call
    const { ctx, bus } = audio, now = ctx.currentTime;
    for (const name of LOOPS) {
      const v = mix[name] || 0;
      if (v && !beds[name]) { want[name] = v; startBed(ctx, bus, name); continue; }
      if (beds[name]?.src && Math.abs(v - (want[name] || 0)) > 0.01) beds[name].gain.gain.setTargetAtTime(v, now, 1); // about 3 s to cross over
      want[name] = v;
    }
    if (music && !tuneWanted && !tune) tuneAt = now + FIRST_TUNE;
    tuneWanted = music;
    if (!music && tune) tune.src.stop();
    if (music && now >= tuneAt) startTune(ctx, bus);
  },
  // what is playing now (tests read this)
  get state() { return { loops: Object.fromEntries(LOOPS.filter((n) => beds[n]?.src && want[n]).map((n) => [n, want[n]])), music: !!tune }; },
};
