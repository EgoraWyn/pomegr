// QuestVR video bridge. Most sites never use the Media Session API, so the VR player's timeline,
// play/pause and seeking talk to the <video> element itself through this script. Runs in every
// frame (players are often embedded in iframes); a frame only connects once it has a video.
"use strict";

let port = null;
let video = null;
let lastSent = 0;

function area(v) {
  const r = v.getBoundingClientRect();
  return r.width * r.height;
}

function score(v) {
  // Players often keep several <video> elements (ads, previews, preloaders). The real one is
  // playing, has data and a duration, and is the biggest on screen.
  // Longest video wins among playing ones: hover previews and ads are short clips.
  const duration = Number.isFinite(v.duration) && v.duration > 0 ? Math.min(v.duration, 36000) : 0;
  return (v.paused ? 0 : 1e14) + (v.readyState >= 2 ? 1e13 : 0) + duration * 1e8 + area(v);
}

function pickVideo() {
  const fs = document.fullscreenElement;
  let candidates = [];
  if (fs) {
    candidates = fs.tagName === "VIDEO" ? [fs] : [...fs.querySelectorAll("video")];
  }
  if (!candidates.length) {
    candidates = [...document.querySelectorAll("video")];
  }
  let best = null;
  let bestScore = -1;
  for (const v of candidates) {
    if (v.readyState === 0 && v.paused) continue;
    const s = score(v);
    if (s > bestScore) {
      best = v;
      bestScore = s;
    }
  }
  return best;
}

function ensurePort() {
  if (port) return port;
  port = browser.runtime.connectNative("videoBridge");
  port.onMessage.addListener(onCommand);
  port.onDisconnect.addListener(() => { port = null; });
  return port;
}

function sendState(force) {
  const now = Date.now();
  if (!force && now - lastSent < 250) return;
  const v = pickVideo();
  if (!v) return;
  video = v;
  lastSent = now;
  ensurePort().postMessage({
    type: "state",
    t: v.currentTime,
    d: Number.isFinite(v.duration) ? v.duration : -1,
    paused: v.paused,
    ended: v.ended,
    rate: v.playbackRate,
    volume: v.volume,
    muted: v.muted,
    w: v.videoWidth,
    h: v.videoHeight,
  });
}

function onCommand(m) {
  const v = pickVideo() || video;
  if (!v) return;
  switch (m.cmd) {
    case "seek": {
      const max = Number.isFinite(v.duration) ? v.duration : m.t;
      v.currentTime = Math.max(0, Math.min(m.t, max));
      break;
    }
    case "seekBy":
      v.currentTime = Math.max(0, v.currentTime + m.dt);
      break;
    case "play":
      v.play().catch(() => {});
      break;
    case "pause":
      v.pause();
      break;
    case "volume":
      v.volume = Math.max(0, Math.min(1, m.v));
      break;
    case "mute":
      v.muted = !!m.muted;
      break;
    case "rate":
      v.playbackRate = m.r;
      break;
  }
  setTimeout(() => sendState(true), 60);
}

for (const type of ["loadedmetadata", "durationchange", "play", "playing", "pause", "seeked",
                    "ended", "volumechange", "ratechange", "timeupdate"]) {
  window.addEventListener(type, event => {
    if (event.target instanceof HTMLVideoElement) {
      sendState(type !== "timeupdate");
    }
  }, true);
}
document.addEventListener("fullscreenchange", () => sendState(true));

// Ports are disconnected when a page enters the bfcache.
window.addEventListener("pageshow", event => {
  if (event.persisted) port = null;
});
