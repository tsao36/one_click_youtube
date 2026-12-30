/**
 * Shared Browser Scene Clip Player Modal
 * Seeks directly inside the project's rendered MP4 via HTTP byte-range requests
 * (zero re-encoding, zero extra disk space) and auto-stops cleanly at scene.end.
 */
(function () {
  "use strict";

  let initialized = false;
  let loadedUrl = null;
  let isSeeking = false;
  let seekSafetyTimer = null;
  let pendingMetaHandler = null;
  let pendingSeekedHandler = null;
  let currentState = {
    videoUrl: "",
    title: "",
    sceneIndex: null,
    start: 0,
    end: 0,
    beats: [],
    scenes: [],
    currentIndex: -1,
    finished: false,
  };

  const el = (id) => document.getElementById(id);

  function esc(v) {
    return typeof window.escapeHtml === "function"
      ? window.escapeHtml(v)
      : String(v ?? "")
          .replace(/&/g, "&amp;")
          .replace(/</g, "&lt;")
          .replace(/>/g, "&gt;")
          .replace(/"/g, "&quot;");
  }

  function fmtTime(sec) {
    const val = Math.max(0, Number(sec) || 0);
    const mins = Math.floor(val / 60);
    const rem = val - mins * 60;
    const remStr = rem.toFixed(1).padStart(4, "0");
    return `${String(mins).padStart(2, "0")}:${remStr}`;
  }

  function clearSeekWaiters() {
    const video = el("scp-video");
    if (seekSafetyTimer) {
      clearTimeout(seekSafetyTimer);
      seekSafetyTimer = null;
    }
    if (video && pendingMetaHandler) {
      video.removeEventListener("loadedmetadata", pendingMetaHandler);
      pendingMetaHandler = null;
    }
    if (video && pendingSeekedHandler) {
      video.removeEventListener("seeked", pendingSeekedHandler);
      pendingSeekedHandler = null;
    }
  }

  function setStatus(text, tone = "info") {
    const st = el("scp-status");
    if (!st) return;
    st.textContent = text || "";
    st.dataset.tone = tone;
  }

  function updateTimeUi() {
    const video = el("scp-video");
    const timerEl = el("scp-timer");
    const absEl = el("scp-abs-time");
    const fillEl = el("scp-progress-fill");
    const cur = video ? Number(video.currentTime) || 0 : currentState.start;
    const dur = Math.max(0, currentState.end - currentState.start);
    const rel = dur > 0 ? Math.max(0, Math.min(dur, cur - currentState.start)) : 0;

    if (timerEl) {
      timerEl.textContent = dur > 0 ? `${fmtTime(rel)} / ${fmtTime(dur)}` : fmtTime(cur);
    }
    if (absEl) {
      absEl.textContent = `@ ${fmtTime(cur)}`;
    }
    if (fillEl) {
      const pct = dur > 0 ? Math.max(0, Math.min(100, (rel / dur) * 100)) : 0;
      fillEl.style.width = `${pct.toFixed(2)}%`;
    }
  }

  function renderBeatsStrip() {
    const strip = el("scp-beats-strip");
    if (!strip) return;
    const beats = Array.isArray(currentState.beats) ? currentState.beats : [];
    if (!beats.length) {
      strip.style.display = "none";
      strip.innerHTML = "";
      return;
    }
    strip.style.display = "flex";
    strip.innerHTML = beats
      .map((b, idx) => {
        const tc = b.timecode || fmtTime(b.start);
        const snippetRaw = String(b.text || "").trim();
        const snippet = snippetRaw.length > 24 ? `${snippetRaw.slice(0, 24)}…` : snippetRaw;
        return `<button type="button" class="scp-beat-pill" data-beat-idx="${idx}" title="${esc(snippetRaw)}">▶ ${esc(tc)}${snippet ? ` · ${esc(snippet)}` : ""}</button>`;
      })
      .join("");
  }

  function updateNavButtons() {
    const prevBtn = el("scp-btn-prev");
    const nextBtn = el("scp-btn-next");
    const scenes = Array.isArray(currentState.scenes) ? currentState.scenes : [];
    const hasNav = scenes.length > 1 && currentState.currentIndex >= 0;
    if (prevBtn) {
      prevBtn.disabled = !hasNav || findAdjacentPlayable(-1) < 0;
    }
    if (nextBtn) {
      nextBtn.disabled = !hasNav || findAdjacentPlayable(1) < 0;
    }
  }

  function findAdjacentPlayable(dir) {
    const scenes = Array.isArray(currentState.scenes) ? currentState.scenes : [];
    let i = currentState.currentIndex + dir;
    while (i >= 0 && i < scenes.length) {
      const s = scenes[i];
      if (s && Number(s.end) > Number(s.start)) return i;
      i += dir;
    }
    return -1;
  }

  function seekAndPlay(targetSec, autoplay = true) {
    const video = el("scp-video");
    if (!video || !currentState.videoUrl) return;
    clearSeekWaiters();
    currentState.finished = false;
    isSeeking = true;
    const clampedTarget = Math.max(0, Number(targetSec) || 0);

    const performSeek = () => {
      try {
        const maxDur = Number.isFinite(video.duration) && video.duration > 0 ? video.duration : Infinity;
        video.currentTime = Math.min(clampedTarget, Math.max(0, maxDur - 0.1));
      } catch (_) {}

      pendingSeekedHandler = () => {
        if (seekSafetyTimer) {
          clearTimeout(seekSafetyTimer);
          seekSafetyTimer = null;
        }
        isSeeking = false;
        pendingSeekedHandler = null;
        updateTimeUi();
        if (autoplay) {
          setStatus(`Playing clip (${fmtTime(currentState.start)} – ${fmtTime(currentState.end)})`, "info");
          video.play().catch(() => {
            setStatus("Ready — click play in the video controls.", "warn");
          });
        }
      };
      video.addEventListener("seeked", pendingSeekedHandler, { once: true });

      seekSafetyTimer = setTimeout(() => {
        isSeeking = false;
        if (pendingSeekedHandler) {
          video.removeEventListener("seeked", pendingSeekedHandler);
          pendingSeekedHandler = null;
        }
        updateTimeUi();
      }, 600);

      if (autoplay) {
        video.play().catch(() => {
          setStatus("Ready — click play in the video controls.", "warn");
        });
      }
    };

    const rateSel = el("scp-rate");
    const desiredRate = rateSel ? Number(rateSel.value) || 1 : 1;
    video.playbackRate = desiredRate;

    const urlChanged = loadedUrl !== currentState.videoUrl;
    if (urlChanged || video.readyState < 1) {
      loadedUrl = currentState.videoUrl;
      video.src = currentState.videoUrl;
      setStatus(`Loading video & seeking to ${fmtTime(clampedTarget)}…`, "info");
      pendingMetaHandler = () => {
        pendingMetaHandler = null;
        performSeek();
      };
      video.addEventListener("loadedmetadata", pendingMetaHandler, { once: true });
      video.load();
    } else {
      setStatus(`Seeking to ${fmtTime(clampedTarget)}…`, "info");
      performSeek();
    }
  }

  function applyScene(opts) {
    const start = Math.max(0, Number(opts.start) || 0);
    const end = Math.max(start, Number(opts.end) || start);
    const scenes = Array.isArray(opts.scenes) ? opts.scenes : [];
    const curIdx = Number.isInteger(opts.currentIndex) ? opts.currentIndex : -1;

    currentState = {
      videoUrl: String(opts.videoUrl || ""),
      title: String(opts.title || "Scene Clip"),
      sceneIndex: opts.sceneIndex ?? null,
      start,
      end,
      beats: Array.isArray(opts.beats) ? opts.beats : [],
      scenes,
      currentIndex: curIdx,
      finished: false,
    };

    const titleEl = el("scp-title");
    const subEl = el("scp-subtitle");
    if (titleEl) {
      const prefix = currentState.sceneIndex != null ? `Scene ${currentState.sceneIndex} · ` : "";
      titleEl.textContent = `${prefix}${currentState.title}`;
    }
    if (subEl) {
      const dur = Math.max(0, end - start);
      subEl.textContent = dur > 0 ? `${fmtTime(start)} – ${fmtTime(end)} (${dur.toFixed(1)}s)` : fmtTime(start);
    }

    const autoEl = el("scp-autostop");
    if (autoEl) autoEl.checked = true;

    updateNavButtons();
    renderBeatsStrip();
    updateTimeUi();

    const target = opts.initialSeek != null ? Number(opts.initialSeek) : start;
    seekAndPlay(target, true);
  }

  function bindOnce() {
    if (initialized) return;
    initialized = true;

    const modal = el("scene-clip-modal");
    const video = el("scp-video");

    el("scp-close")?.addEventListener("click", closeSceneClipPlayer);
    modal?.addEventListener("click", (e) => {
      if (e.target === modal) closeSceneClipPlayer();
    });

    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape" && modal && modal.style.display !== "none") {
        closeSceneClipPlayer();
      }
    });

    el("scp-btn-replay")?.addEventListener("click", () => {
      seekAndPlay(currentState.start, true);
    });

    el("scp-btn-continue")?.addEventListener("click", () => {
      const autoEl = el("scp-autostop");
      if (autoEl) autoEl.checked = false;
      currentState.finished = false;
      setStatus("Continuing full video…", "info");
      video?.play().catch(() => {});
    });

    el("scp-btn-prev")?.addEventListener("click", () => {
      const prevIdx = findAdjacentPlayable(-1);
      if (prevIdx < 0) return;
      const s = currentState.scenes[prevIdx];
      applyScene({
        videoUrl: currentState.videoUrl,
        title: s.title,
        sceneIndex: s.sceneIndex,
        start: s.start,
        end: s.end,
        beats: s.beats || [],
        scenes: currentState.scenes,
        currentIndex: prevIdx,
      });
    });

    el("scp-btn-next")?.addEventListener("click", () => {
      const nextIdx = findAdjacentPlayable(1);
      if (nextIdx < 0) return;
      const s = currentState.scenes[nextIdx];
      applyScene({
        videoUrl: currentState.videoUrl,
        title: s.title,
        sceneIndex: s.sceneIndex,
        start: s.start,
        end: s.end,
        beats: s.beats || [],
        scenes: currentState.scenes,
        currentIndex: nextIdx,
      });
    });

    el("scp-rate")?.addEventListener("change", (e) => {
      if (video) video.playbackRate = Number(e.target.value) || 1;
    });

    el("scp-progress-track")?.addEventListener("click", (e) => {
      const track = e.currentTarget;
      const rect = track.getBoundingClientRect();
      if (!rect.width || currentState.end <= currentState.start) return;
      const ratio = Math.max(0, Math.min(1, (e.clientX - rect.left) / rect.width));
      const target = currentState.start + ratio * (currentState.end - currentState.start);
      seekAndPlay(target, true);
    });

    el("scp-beats-strip")?.addEventListener("click", (e) => {
      const btn = e.target.closest(".scp-beat-pill");
      if (!btn) return;
      const bIdx = Number(btn.dataset.beatIdx);
      const b = currentState.beats[bIdx];
      if (!b) return;
      seekAndPlay(Number(b.start) || currentState.start, true);
    });

    video?.addEventListener("timeupdate", () => {
      updateTimeUi();
      const autoEl = el("scp-autostop");
      const autoStop = autoEl ? autoEl.checked : true;
      if (
        autoStop &&
        !isSeeking &&
        !currentState.finished &&
        currentState.end > currentState.start &&
        video.currentTime >= currentState.end - 0.08
      ) {
        currentState.finished = true;
        video.pause();
        setStatus("✓ Scene clip finished — click Replay or Next Scene", "ok");
      }
    });

    video?.addEventListener("error", () => {
      setStatus("⚠ Could not load video stream for this clip.", "err");
    });
  }

  function openSceneClipPlayer(opts) {
    if (!opts || !opts.videoUrl) return;
    bindOnce();
    const modal = el("scene-clip-modal");
    if (!modal) return;
    modal.style.display = "flex";
    applyScene(opts);
  }

  function closeSceneClipPlayer() {
    clearSeekWaiters();
    const video = el("scp-video");
    if (video) {
      try {
        video.pause();
      } catch (_) {}
    }
    const modal = el("scene-clip-modal");
    if (modal) modal.style.display = "none";
  }

  window.openSceneClipPlayer = openSceneClipPlayer;
  window.closeSceneClipPlayer = closeSceneClipPlayer;
})();
