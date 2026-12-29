/**
 * Explainer Video Studio tab controller.
 * Connects the local webapp UI to /api/explainer/* and /api/antigravity/create-video-conversation.
 */
(function () {
  "use strict";

  let initialized = false;
  let catalogLoaded = false;
  let catalogStyles = [];
  let catalogStations = [];
  let catalogOptions = {};
  let activeStation = "all";
  let selectedStyleId = "wealth-scale-skyscraper";
  let cachedVoices = [];
  let cachedMusicTracks = [];
  let cachedMusicCategories = {};
  let completedProjects = [];
  let selectedProjectId = null;
  let pollTimer = null;

  const esc = (v) =>
    typeof window.escapeHtml === "function"
      ? window.escapeHtml(v)
      : String(v ?? "")
          .replace(/&/g, "&amp;")
          .replace(/</g, "&lt;")
          .replace(/>/g, "&gt;")
          .replace(/"/g, "&quot;");

  const apiJson = (url, opts) => {
    if (typeof window.apiJson === "function") return window.apiJson(url, opts);
    return fetch(url, opts).then(async (r) => {
      if (!r.ok) {
        const txt = await r.text();
        throw new Error(txt || `HTTP ${r.status}`);
      }
      return r.json();
    });
  };

  function el(id) {
    return document.getElementById(id);
  }

  function setStatus(message, kind = "info") {
    const banner = el("ev-status-banner");
    if (!banner) return;
    banner.style.display = message ? "block" : "none";
    banner.textContent = message || "";
    if (kind === "ok") {
      banner.style.borderColor = "rgba(16, 185, 129, 0.5)";
      banner.style.background = "rgba(16, 185, 129, 0.14)";
      banner.style.color = "#d1fae5";
    } else if (kind === "warn") {
      banner.style.borderColor = "rgba(245, 158, 11, 0.5)";
      banner.style.background = "rgba(245, 158, 11, 0.14)";
      banner.style.color = "#fef3c7";
    } else if (kind === "err") {
      banner.style.borderColor = "rgba(239, 68, 68, 0.5)";
      banner.style.background = "rgba(239, 68, 68, 0.14)";
      banner.style.color = "#fee2e2";
    } else {
      banner.style.borderColor = "rgba(56, 189, 248, 0.42)";
      banner.style.background = "rgba(14, 116, 144, 0.16)";
      banner.style.color = "#e0f2fe";
    }
  }

  function setBadge(id, text, kind = "info") {
    const b = el(id);
    if (!b) return;
    b.textContent = text;
    b.className = `badge ev-badge-${kind}`;
  }

  function getSelectedStyle() {
    return catalogStyles.find((s) => s.id === selectedStyleId) || catalogStyles[0] || null;
  }

  function populateSelectOptions(selectId, items, defaultVal) {
    const sel = el(selectId);
    if (!sel || !Array.isArray(items)) return;
    const prev = sel.value;
    sel.innerHTML = items
      .map(
        (item) =>
          `<option value="${esc(item.id)}" title="${esc(item.description || "")}">${esc(item.label)}</option>`
      )
      .join("");
    if (prev && items.some((i) => i.id === prev)) {
      sel.value = prev;
    } else if (defaultVal && items.some((i) => i.id === defaultVal)) {
      sel.value = defaultVal;
    }
  }

  function renderStationBar() {
    const bar = el("ev-station-bar");
    if (!bar) return;
    const allCount = catalogStyles.length;
    const pills = [
      `<button type="button" class="ev-station-pill ${activeStation === "all" ? "active" : ""}" data-station="all">All (${allCount})</button>`,
    ];
    for (const st of catalogStations) {
      pills.push(
        `<button type="button" class="ev-station-pill ${activeStation === st.id ? "active" : ""}" data-station="${esc(st.id)}" title="${esc(st.titleZh || st.titleEn)}">${esc(st.titleEn)} (${st.count})</button>`
      );
    }
    bar.innerHTML = pills.join("");
    bar.querySelectorAll(".ev-station-pill").forEach((btn) => {
      btn.addEventListener("click", () => {
        activeStation = btn.dataset.station || "all";
        renderStationBar();
        renderStyleGrid();
      });
    });
  }

  function getFilteredStyles() {
    const q = (el("ev-style-search")?.value || "").trim().toLowerCase();
    return catalogStyles.filter((s) => {
      if (activeStation !== "all" && s.station !== activeStation) return false;
      if (!q) return true;
      const hay = [
        s.id,
        s.titleEn,
        s.titleZh,
        s.taglineEn,
        s.taglineZh,
        s.station,
        s.stationTitleEn,
        s.benchmarkChannel?.name,
        s.benchmarkChannel?.handle,
        ...(s.bestForEn || []),
        ...(s.tech || []),
      ]
        .filter(Boolean)
        .join(" ")
        .toLowerCase();
      return hay.includes(q);
    });
  }

  function renderSelectedStyleBar() {
    const bar = el("ev-selected-style-bar");
    if (!bar) return;
    const st = getSelectedStyle();
    if (!st) {
      bar.innerHTML = `<div class="ev-selected-empty">No explainer-video style selected.</div>`;
      return;
    }
    const bench = st.benchmarkChannel?.name
      ? `${st.benchmarkChannel.name}${st.benchmarkChannel.handle ? " (" + st.benchmarkChannel.handle + ")" : ""}`
      : "";
    const paletteDots = (st.palette || [])
      .slice(0, 6)
      .map((c) => `<span class="ev-swatch-dot" style="background:${esc(c)};" title="${esc(c)}"></span>`)
      .join("");
    const thumbHtml = st.cardUrl
      ? `<img class="ev-selected-thumb" src="${esc(st.cardUrl)}" alt="${esc(st.titleEn || st.id)}">`
      : "";
    bar.innerHTML = `
      <div class="ev-selected-left">
        ${thumbHtml}
        <div class="ev-selected-meta">
          <div class="ev-selected-name">✓ ${esc(st.titleEn || st.id)} <span class="ev-card-slug">${esc(st.id)}</span></div>
          <div class="ev-selected-sub">
            ${esc(st.stationTitleEn || st.station || "")}
            ${st.duration ? ` · Default ${Number(st.duration)}s` : ""}
            ${st.bgm ? ` · BGM: ${esc(st.bgm)}` : ""}
            ${bench ? ` · Inspired by ${esc(bench)}` : ""}
          </div>
          <div class="ev-swatches" style="margin-top:5px;">${paletteDots}</div>
        </div>
      </div>
      <div class="ev-selected-actions">
        <button type="button" id="btn-ev-apply-defaults" class="btn-sec" style="font-size:12px; padding:5px 10px;">Apply Style Defaults</button>
        <button type="button" id="btn-ev-view-spec" class="btn-sec" style="font-size:12px; padding:5px 10px;">View STYLE.md</button>
      </div>
    `;
    el("btn-ev-apply-defaults")?.addEventListener("click", () => applyStyleDefaults(st));
    el("btn-ev-view-spec")?.addEventListener("click", () => loadStyleSpec(st.id));
  }

  function applyStyleDefaults(st) {
    if (!st) return;
    if (st.duration) {
      const durEl = el("ev-duration");
      if (durEl) durEl.value = String(st.duration);
      syncDurationPresetPills();
    }
    if (st.fps && el("ev-fps")) {
      const fpsVal = String(st.fps);
      if (Array.from(el("ev-fps").options).some((o) => o.value === fpsVal)) {
        el("ev-fps").value = fpsVal;
      }
    }
    setStatus(`Applied defaults from "${st.titleEn || st.id}" (${st.duration || 30}s, ${st.fps || 30}fps).`, "ok");
  }

  async function loadStyleSpec(styleId) {
    const drawer = el("ev-style-spec-drawer");
    const titleEl = el("ev-spec-drawer-title");
    const bodyEl = el("ev-spec-drawer-body");
    if (!drawer || !titleEl || !bodyEl) return;
    drawer.style.display = "block";
    titleEl.textContent = `Loading ${styleId}/STYLE.md...`;
    bodyEl.textContent = "";
    try {
      const data = await apiJson(`/api/explainer/styles/${encodeURIComponent(styleId)}`);
      titleEl.textContent = `${data.style?.titleEn || styleId} — styles/${styleId}/STYLE.md`;
      bodyEl.textContent = data.style_md || "(No STYLE.md found for this template.)";
    } catch (e) {
      titleEl.textContent = `Error loading ${styleId}`;
      bodyEl.textContent = e.message;
    }
  }

  function renderStyleGrid() {
    const grid = el("ev-style-grid");
    const countPill = el("ev-style-count-pill");
    if (!grid) return;
    const list = getFilteredStyles();
    if (countPill) {
      countPill.textContent =
        list.length === catalogStyles.length
          ? `${catalogStyles.length} styles`
          : `${list.length} / ${catalogStyles.length} styles`;
    }
    if (!list.length) {
      grid.innerHTML = `<div class="ev-selected-empty" style="padding:18px;">No styles match your current search/filter.</div>`;
      return;
    }
    grid.innerHTML = list
      .map((s) => {
        const isSel = s.id === selectedStyleId;
        const dots = (s.palette || [])
          .slice(0, 5)
          .map((c) => `<span class="ev-swatch-dot" style="background:${esc(c)};"></span>`)
          .join("");
        const benchName = s.benchmarkChannel?.handle || s.benchmarkChannel?.name || "";
        const img = s.cardUrl
          ? `<img class="ev-card-img" loading="lazy" src="${esc(s.cardUrl)}" alt="${esc(s.titleEn || s.id)}">`
          : "";
        return `
          <button type="button" class="ev-style-card ${isSel ? "selected" : ""}" data-style-id="${esc(s.id)}">
            <div class="ev-card-img-wrap">${img}</div>
            <div class="ev-card-body">
              <div class="ev-card-title">${esc(s.titleEn || s.id)}</div>
              <div class="ev-card-slug">${esc(s.id)}</div>
              <div class="ev-card-tag">${esc(s.taglineEn || "")}</div>
              <div class="ev-card-foot">
                <span class="ev-swatches">${dots}</span>
                ${benchName ? `<span class="ev-bench">${esc(benchName)}</span>` : ""}
              </div>
            </div>
          </button>
        `;
      })
      .join("");
    grid.querySelectorAll(".ev-style-card").forEach((card) => {
      card.addEventListener("click", () => {
        selectedStyleId = card.dataset.styleId;
        grid.querySelectorAll(".ev-style-card").forEach((c) => {
          c.classList.toggle("selected", c.dataset.styleId === selectedStyleId);
        });
        renderSelectedStyleBar();
      });
    });
  }

  function syncDurationPresetPills() {
    const val = Number(el("ev-duration")?.value || 30);
    document.querySelectorAll("#ev-duration-presets .ev-preset-pill").forEach((btn) => {
      btn.classList.toggle("active", Number(btn.dataset.duration) === val);
    });
  }

  function syncTtsVisibility() {
    const engine = el("ev-tts-engine")?.value || "webapp_voice_profile";
    if (el("ev-voice-profile-wrap")) {
      el("ev-voice-profile-wrap").style.display = engine === "webapp_voice_profile" ? "block" : "none";
    }
    if (el("ev-edge-voice-wrap")) {
      el("ev-edge-voice-wrap").style.display = engine === "edge_tts" ? "block" : "none";
    }
    if (el("ev-speech-rate-wrap")) {
      el("ev-speech-rate-wrap").style.display = engine === "none" ? "none" : "block";
    }
  }

  function syncBgmTrackVisibility() {
    const bgm = el("ev-bgm-style")?.value || "ambient_library";
    if (el("ev-bgm-track-wrap")) {
      el("ev-bgm-track-wrap").style.display = bgm === "none" ? "none" : "flex";
    }
  }

  function updateFontPreview() {
    const scale = parseFloat(el("ev-font-scale")?.value || "1.25");
    const hl = parseInt(el("ev-font-headline")?.value || "72", 10);
    const body = parseInt(el("ev-font-body")?.value || "36", 10);
    const sub = parseInt(el("ev-font-subtitle")?.value || "58", 10);

    if (el("ev-font-scale-val")) el("ev-font-scale-val").textContent = `${scale.toFixed(2)}x`;

    // Scale down from 1920px canvas reference width into the compact card preview box (~0.27x visual factor)
    const factor = 0.27;
    const prevHl = el("ev-prev-headline");
    const prevBody = el("ev-prev-body");
    const prevCap = el("ev-prev-caption");
    const titleVal = (el("ev-title")?.value || "").trim();
    if (prevHl) {
      prevHl.style.fontSize = `${Math.max(14, Math.min(44, hl * factor)).toFixed(1)}px`;
      prevHl.textContent = titleVal ? titleVal.slice(0, 42) : "$1B in Physical Scale";
    }
    if (prevBody) {
      prevBody.style.fontSize = `${Math.max(10, Math.min(24, body * factor)).toFixed(1)}px`;
    }
    if (prevCap) {
      prevCap.style.fontSize = `${Math.max(10, Math.min(26, sub * factor)).toFixed(1)}px`;
    }

    const accentOn = Boolean(el("ev-accent-enabled")?.checked);
    const accentHex = el("ev-accent-color")?.value || "#38bdf8";
    if (prevBody) {
      prevBody.style.color = accentOn ? accentHex : "#93c5fd";
    }
  }

  function updateScriptStats() {
    const text = (el("ev-script")?.value || "").trim();
    const badge = el("ev-script-stats");
    if (!badge) return;
    if (!text) {
      badge.textContent = "0 words · ~0s";
      return;
    }
    const cjk = text.match(/[\u4e00-\u9fff\u3040-\u30ff\uac00-\ud7af]/g) || [];
    const nonCjk = text.replace(/[\u4e00-\u9fff\u3040-\u30ff\uac00-\ud7af]/g, " ");
    const words = nonCjk.split(/\s+/).filter(Boolean);
    const total = cjk.length + words.length;
    const estSec = Math.round(cjk.length / 4.2 + words.length / 2.5);
    badge.textContent = `${total} chars/words · ~${estSec}s`;
  }

  function bindEventsOnce() {
    if (initialized) return;
    initialized = true;

    el("ev-title")?.addEventListener("input", updateFontPreview);
    el("ev-style-search")?.addEventListener("input", renderStyleGrid);
    el("btn-ev-close-spec")?.addEventListener("click", () => {
      if (el("ev-style-spec-drawer")) el("ev-style-spec-drawer").style.display = "none";
    });

    // Aspect ratio toggle
    document.querySelectorAll(".ev-aspect-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        const aspect = btn.dataset.aspect || "16:9";
        if (el("ev-aspect")) el("ev-aspect").value = aspect;
        document.querySelectorAll(".ev-aspect-btn").forEach((b) => {
          b.classList.toggle("active", b.dataset.aspect === aspect);
        });
      });
    });

    // Duration presets
    document.querySelectorAll("#ev-duration-presets .ev-preset-pill").forEach((btn) => {
      btn.addEventListener("click", () => {
        if (el("ev-duration")) el("ev-duration").value = btn.dataset.duration || "30";
        syncDurationPresetPills();
      });
    });
    el("ev-duration")?.addEventListener("input", syncDurationPresetPills);

    // TTS Engine & preview
    el("ev-tts-engine")?.addEventListener("change", syncTtsVisibility);
    el("ev-speech-rate")?.addEventListener("input", () => {
      const v = Number(el("ev-speech-rate").value || 0);
      if (el("ev-speech-rate-val")) el("ev-speech-rate-val").textContent = `${v >= 0 ? "+" : ""}${v}%`;
    });
    el("btn-ev-preview-voice")?.addEventListener("click", () => {
      const vName = el("ev-voice-profile")?.value;
      const audio = el("ev-voice-audio");
      if (!vName || !audio) return;
      audio.src = `/api/voices/${encodeURIComponent(vName)}/test_sample?t=${Date.now()}`;
      audio.style.display = "block";
      audio.play().catch(() => {});
    });

    // Font presets & sliders
    document.querySelectorAll("#ev-font-presets .ev-preset-pill").forEach((btn) => {
      btn.addEventListener("click", () => {
        if (el("ev-font-scale")) el("ev-font-scale").value = btn.dataset.scale || "1.25";
        if (el("ev-font-headline")) el("ev-font-headline").value = btn.dataset.hl || "72";
        if (el("ev-font-body")) el("ev-font-body").value = btn.dataset.body || "36";
        if (el("ev-font-subtitle")) el("ev-font-subtitle").value = btn.dataset.sub || "58";
        document.querySelectorAll("#ev-font-presets .ev-preset-pill").forEach((p) => p.classList.remove("active"));
        btn.classList.add("active");
        updateFontPreview();
      });
    });
    ["ev-font-scale", "ev-font-headline", "ev-font-body", "ev-font-subtitle"].forEach((id) => {
      el(id)?.addEventListener("input", () => {
        if (id === "ev-font-scale") {
          const s = parseFloat(el("ev-font-scale").value || "1.25");
          if (el("ev-font-headline")) el("ev-font-headline").value = String(Math.round(64 * s));
          if (el("ev-font-body")) el("ev-font-body").value = String(Math.round(32 * s));
          if (el("ev-font-subtitle")) el("ev-font-subtitle").value = String(Math.round(48 * s));
        }
        document.querySelectorAll("#ev-font-presets .ev-preset-pill").forEach((p) => p.classList.remove("active"));
        updateFontPreview();
      });
    });

    // BGM & Accent
    el("ev-bgm-style")?.addEventListener("change", syncBgmTrackVisibility);
    el("ev-bgm-gain")?.addEventListener("input", () => {
      const v = Math.round(parseFloat(el("ev-bgm-gain").value || "0.14") * 100);
      if (el("ev-bgm-gain-val")) el("ev-bgm-gain-val").textContent = `${v}%`;
    });
    el("btn-ev-preview-music")?.addEventListener("click", () => {
      const track = el("ev-bgm-track")?.value;
      const audio = el("ev-music-audio");
      if (!track) {
        setStatus("請先選擇一首背景配樂曲目", "warn");
        return;
      }
      if (!audio) return;
      audio.src = `/api/music/audio/${encodeURI(track)}?t=${Date.now()}`;
      audio.style.display = "block";
      audio.play().catch(() => {});
    });
    el("btn-ev-gen-ambient")?.addEventListener("click", async () => {
      const btn = el("btn-ev-gen-ambient");
      if (btn) btn.disabled = true;
      setStatus("正在合成 5 首免費本地 Ambient 環境音軌...", "info");
      try {
        const data = await apiJson("/api/remotion-console/generate-ambient", { method: "POST" });
        const preferred = data.generated?.[0] || "ambient/Calm_Ambient_Pad.mp3";
        populateMusicTracks(data, preferred);
        setStatus(`本地 Ambient 音軌已就緒（共 ${cachedMusicTracks.length} 首曲目可選）！`, "ok");
      } catch (e) {
        setStatus(`生成環境音軌失敗：${e.message}`, "err");
      } finally {
        if (btn) btn.disabled = false;
      }
    });
    el("ev-accent-enabled")?.addEventListener("change", () => {
      const enabled = Boolean(el("ev-accent-enabled").checked);
      if (el("ev-accent-color")) el("ev-accent-color").disabled = !enabled;
      updateFontPreview();
    });
    el("ev-accent-color")?.addEventListener("input", () => {
      if (el("ev-accent-hex")) el("ev-accent-hex").textContent = el("ev-accent-color").value;
      updateFontPreview();
    });

    // Script & Actions
    el("ev-script")?.addEventListener("input", updateScriptStats);
    el("btn-ev-create")?.addEventListener("click", createExplainerVideo);
    el("btn-ev-render-demo")?.addEventListener("click", renderStyleDemoLocally);
    el("btn-ev-copy-prompt")?.addEventListener("click", copyPrompt);

    // Completed projects actions
    el("ev-project-select")?.addEventListener("change", (e) => selectCompletedProject(e.target.value));
    el("btn-ev-refresh-projects")?.addEventListener("click", () => loadCompletedProjects(true));
    el("btn-ev-quality-review")?.addEventListener("click", runQualityReview);
    el("btn-ev-thumb-studio")?.addEventListener("click", () => {
      if (selectedProjectId && typeof window.openThumbnailStudioModal === "function") {
        window.currentProjectId = selectedProjectId;
        window.openThumbnailStudioModal(selectedProjectId);
      }
    });
    el("btn-ev-yt-upload")?.addEventListener("click", () => {
      if (selectedProjectId && typeof window.openYouTubeUploadModal === "function") {
        window.currentProjectId = selectedProjectId;
        window.openYouTubeUploadModal(selectedProjectId);
      }
    });

    syncTtsVisibility();
    syncBgmTrackVisibility();
    syncDurationPresetPills();
    updateFontPreview();
    updateScriptStats();
  }

  function populateVoices(voicesRes) {
    cachedVoices = Array.isArray(voicesRes) ? voicesRes : voicesRes?.voices || [];
    const sel = el("ev-voice-profile");
    if (!sel) return;
    if (!cachedVoices.length) {
      sel.innerHTML = `<option value="">(No voice profiles found)</option>`;
      return;
    }
    const prev = sel.value;
    sel.innerHTML = cachedVoices
      .map((v) => {
        const nm = v.name || v.voice || "";
        const lbl = v.display_name || nm;
        return `<option value="${esc(nm)}">${esc(lbl)}</option>`;
      })
      .join("");
    if (prev && Array.from(sel.options).some((o) => o.value === prev)) {
      sel.value = prev;
    } else {
      const preferred =
        cachedVoices.find((v) => v.name === "voai_于廷" || v.name === "voai_明達")?.name ||
        cachedVoices[0].name ||
        "";
      if (preferred) sel.value = preferred;
    }
  }

  function populateMusicTracks(musicRes, preferredTrack = "") {
    cachedMusicTracks = (Array.isArray(musicRes?.tracks) ? musicRes.tracks : []).filter((t) => {
      const fn = String(t?.filename || t?.id || t?.path || "").toLowerCase();
      const cat = String(t?.category || "").toLowerCase();
      return !fn.includes("tech_futuristic") && cat !== "tech_futuristic";
    });
    if (musicRes?.categories && typeof musicRes.categories === "object") {
      cachedMusicCategories = musicRes.categories;
    }
    const sel = el("ev-bgm-track");
    if (!sel) return;
    if (!cachedMusicTracks.length) {
      sel.innerHTML = `<option value="">尚未找到環境配樂（可點擊上方「生成本地 Ambient」）</option>`;
      return;
    }
    const grouped = {};
    cachedMusicTracks.forEach((t) => {
      const cat = t.category || "custom";
      if (!grouped[cat]) grouped[cat] = [];
      grouped[cat].push(t);
    });
    const prev = preferredTrack || sel.value;
    let html = "";
    Object.keys(grouped)
      .sort()
      .forEach((cat) => {
        const catLabel = cachedMusicCategories?.[cat]?.label || cat.toUpperCase();
        html += `<optgroup label="${esc(catLabel)}">`;
        grouped[cat].forEach((t) => {
          const val = t.filename || t.id || t.path || t.name || "";
          const lbl = t.name || t.display_name || t.title || val;
          const sizeTxt = t.size_mb != null ? ` (${t.size_mb} MB)` : "";
          const selAttr = val === prev ? "selected" : "";
          html += `<option value="${esc(val)}" ${selAttr}>${esc(lbl)}${esc(sizeTxt)}</option>`;
        });
        html += `</optgroup>`;
      });
    sel.innerHTML = html;
    if (prev && Array.from(sel.options).some((o) => o.value === prev)) {
      sel.value = prev;
    }
  }

  async function initExplainerVideoStudio() {
    bindEventsOnce();
    try {
      const [catalog, agStatus, voicesRes, musicRes] = await Promise.all([
        apiJson("/api/explainer/catalog"),
        apiJson("/api/antigravity/status").catch(() => ({ connected: false })),
        apiJson("/api/voices").catch(() => []),
        apiJson("/api/remotion-console/music-tracks").catch(() => ({ tracks: [], categories: {} })),
      ]);

      // Engine status badge
      const caps = catalog.engine_capabilities || {};
      if (catalog.installed && catalog.node_modules_ready && caps.node && caps.ffmpeg) {
        const extra = caps.scipy ? "Full Audio" : "Visual + TTS (no scipy)";
        setBadge("ev-engine-badge", `🟢 Engine Ready (${catalog.styles?.length || 0} styles · ${extra})`, "ok");
      } else if (catalog.installed) {
        setBadge("ev-engine-badge", "🟡 Partial Engine (check Node/FFmpeg/npm)", "warn");
      } else {
        setBadge("ev-engine-badge", "🔴 Engine Not Installed", "err");
      }

      // Antigravity badge
      if (agStatus.connected) {
        setBadge("ev-connection-badge", "🟢 Antigravity Connected", "ok");
      } else {
        setBadge("ev-connection-badge", "🟡 External Mode (Save Spec & Copy Script)", "warn");
      }

      if (!catalogLoaded) {
        catalogLoaded = true;
        catalogStyles = catalog.styles || [];
        catalogStations = catalog.stations || [];
        catalogOptions = catalog.options || {};

        if (!catalogStyles.some((s) => s.id === selectedStyleId) && catalogStyles.length) {
          const featured = catalogStyles.find((s) => s.featured);
          selectedStyleId = featured ? featured.id : catalogStyles[0].id;
        }

        populateSelectOptions("ev-caption-style", catalogOptions.caption_presets || [], "auto");
        populateSelectOptions("ev-cut-transition", catalogOptions.cut_transitions || [], "auto");

        const edgeSel = el("ev-edge-voice");
        if (edgeSel && Array.isArray(catalogOptions.edge_tts_voices)) {
          edgeSel.innerHTML = catalogOptions.edge_tts_voices
            .map((v) => `<option value="${esc(v.id)}">${esc(v.label)}</option>`)
            .join("");
        }

        renderStationBar();
        renderSelectedStyleBar();
        renderStyleGrid();
      }

      populateVoices(voicesRes);
      populateMusicTracks(musicRes);
      await loadCompletedProjects(false);
    } catch (e) {
      setStatus(`Failed to load Explainer Video Studio: ${e.message}`, "err");
      setBadge("ev-engine-badge", "🔴 Load Error", "err");
    }
  }

  function buildSpecPayload() {
    const st = getSelectedStyle();
    const scriptText = (el("ev-script")?.value || "").trim();
    const rawTitle = (el("ev-title")?.value || "").trim();
    const title = rawTitle || st?.demoTitleEn || st?.titleEn || "Explainer Video Project";
    const rateNum = Number(el("ev-speech-rate")?.value || 0);
    const speechRate = `${rateNum >= 0 ? "+" : ""}${rateNum}%`;
    const durationSec = Math.max(5, Math.min(600, Number(el("ev-duration")?.value || 30)));
    const fps = Number(el("ev-fps")?.value || 30);
    const aspect = el("ev-aspect")?.value || "16:9";
    const accentOn = Boolean(el("ev-accent-enabled")?.checked);
    const hlPx = Number(el("ev-font-headline")?.value || 72);
    const bodyPx = Number(el("ev-font-body")?.value || 36);
    const subPx = Number(el("ev-font-subtitle")?.value || 58);
    const fontScale = Number(el("ev-font-scale")?.value || 1.25);
    const mobileEnabled = Boolean(el("ev-mobile-first")?.checked);
    const cinematicCraft = Boolean(el("ev-cinematic-craft")?.checked ?? true);

    return {
      title,
      spec: {
        topic: title,
        style_id: st?.id || selectedStyleId,
        style_title: st?.titleEn || selectedStyleId,
        station: st?.station || "",
        benchmark_channel: st?.benchmarkChannel?.name
          ? `${st.benchmarkChannel.name}${st.benchmarkChannel.handle ? " (" + st.benchmarkChannel.handle + ")" : ""}`
          : "",
        aspect_ratio: aspect,
        resolution: aspect === "9:16" ? "1080x1920" : "1920x1080",
        duration_seconds: durationSec,
        duration_minutes: Number((durationSec / 60).toFixed(2)),
        fps,
        language: el("ev-language")?.value || "Traditional Chinese",
        tts_engine: el("ev-tts-engine")?.value || "webapp_voice_profile",
        voice_profile: el("ev-voice-profile")?.value || "",
        edge_voice: el("ev-edge-voice")?.value || "zh-TW-HsiaoChenNeural",
        speech_rate: speechRate,
        typography: {
          font_scale: fontScale,
          headline_font_px: hlPx,
          body_font_px: bodyPx,
          subtitle_font_px: subPx,
        },
        mobile_first_design: mobileEnabled,
        cinematic_craft: cinematicCraft,
        animation_quality: cinematicCraft ? "museum_grade" : "standard",
        mobile_readability: {
          enabled: mobileEnabled,
          font_scale: fontScale,
          min_headline_font_px: hlPx,
          min_body_font_px: bodyPx,
          min_subtitle_font_px: subPx,
        },
        caption_style: el("ev-caption-style")?.value || "auto",
        cut_transition: el("ev-cut-transition")?.value || "auto",
        audio: {
          bgm_mode: el("ev-bgm-style")?.value || "ambient_library",
          bgm_style: el("ev-bgm-style")?.value || "ambient_library",
          bgm_track: (el("ev-bgm-style")?.value || "ambient_library") === "none" ? "" : (el("ev-bgm-track")?.value || ""),
          bgm_gain: Number(el("ev-bgm-gain")?.value || 0.14),
          bgm_lowpass_hz: parseInt(el("ev-bgm-lowpass")?.value || "2200", 10),
          foley_enabled: Boolean(el("ev-foley-enabled")?.checked),
          lufs_target: -14,
        },
        soundtrack: {
          bgm_mode: el("ev-bgm-style")?.value || "ambient_library",
          bgm_track: (el("ev-bgm-style")?.value || "ambient_library") === "none" ? "" : (el("ev-bgm-track")?.value || ""),
          bgm_volume: Number(el("ev-bgm-gain")?.value || 0.14),
          bgm_lowpass_hz: parseInt(el("ev-bgm-lowpass")?.value || "2200", 10),
        },
        readcheck_qa: el("ev-readcheck-qa")?.value || "both",
        accent_color: accentOn ? el("ev-accent-color")?.value || "" : "",
        outputs: {
          mp4: true,
          poster: Boolean(el("ev-out-poster")?.checked),
          srt: Boolean(el("ev-out-srt")?.checked),
          webp: Boolean(el("ev-out-webp")?.checked),
        },
        script: scriptText,
        lock_script: Boolean(el("ev-lock-script")?.checked) && Boolean(scriptText),
        director_notes: (el("ev-director-notes")?.value || "").trim(),
      },
    };
  }

  async function createExplainerVideo() {
    const rawTitle = (el("ev-title")?.value || "").trim();
    const rawScript = (el("ev-script")?.value || "").trim();
    if (!rawTitle && !rawScript) {
      el("ev-title")?.focus();
      setStatus("Please enter a Video Title or Narration Script / Topic Brief before creating.", "warn");
      return;
    }

    const btn = el("btn-ev-create");
    const origHtml = btn ? btn.innerHTML : "";
    if (btn) {
      btn.disabled = true;
      btn.innerHTML = "⏳ Saving Spec &amp; Creating Script...";
    }

    try {
      const payload = buildSpecPayload();
      const res = await apiJson("/api/antigravity/create-video-conversation", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          mode: "explainer_video",
          title: payload.title,
          spec: payload.spec,
          tags: ["explainer-video", payload.spec.style_id],
        }),
      });

      const outCard = el("ev-output-card");
      if (outCard) outCard.style.display = "block";
      if (el("ev-spec-path")) el("ev-spec-path").textContent = res.spec_path || "--";
      if (el("ev-prompt-output")) el("ev-prompt-output").value = res.prompt || "";

      if (res.status === "created" && res.conversation_id) {
        setStatus(`✅ Antigravity conversation created (${res.conversation_id})! Spec saved to ${res.spec_path}.`, "ok");
      } else {
        setStatus(`📋 Spec saved to ${res.spec_path}. Copy the generated Antigravity script below and paste it into Antigravity.`, "ok");
      }
      outCard?.scrollIntoView({ behavior: "smooth", block: "nearest" });
    } catch (e) {
      setStatus(`Failed to create Explainer Video request: ${e.message}`, "err");
    } finally {
      if (btn) {
        btn.disabled = false;
        btn.innerHTML = origHtml;
      }
    }
  }

  async function copyPrompt() {
    const outEl = el("ev-prompt-output");
    const text = outEl?.value || "";
    if (!text) return;
    let copied = false;
    if (navigator.clipboard?.writeText) {
      try {
        await navigator.clipboard.writeText(text);
        copied = true;
      } catch (_) {}
    }
    if (!copied && outEl) {
      outEl.focus();
      outEl.select();
      try {
        copied = document.execCommand("copy");
      } catch (_) {}
    }
    if (copied) {
      setStatus("📋 Copied Antigravity Explainer Video script to clipboard!", "ok");
      if (typeof window.showToast === "function") window.showToast("📋 Copied Explainer Video script!", 3500);
    } else {
      setStatus("Could not auto-copy — please select the text below and press Ctrl+C.", "warn");
    }
  }

  async function renderStyleDemoLocally() {
    const st = getSelectedStyle();
    if (!st) {
      setStatus("Please select a visual style first.", "warn");
      return;
    }
    if (pollTimer) {
      clearTimeout(pollTimer);
      pollTimer = null;
    }

    const card = el("ev-demo-result-card");
    const media = el("ev-demo-media");
    const noteEl = el("ev-demo-note");
    const logsEl = el("ev-demo-logs");
    const metaEl = el("ev-demo-job-meta");
    if (card) card.style.display = "block";
    if (media) media.style.display = "none";
    if (noteEl) noteEl.style.display = "none";
    if (logsEl) logsEl.textContent = "Queueing local render...";
    if (metaEl) metaEl.textContent = `Style: ${st.id} · Aspect: ${el("ev-aspect")?.value || "16:9"}`;
    setBadge("ev-demo-status-badge", "queued", "info");

    const btn = el("btn-ev-render-demo");
    if (btn) btn.disabled = true;

    try {
      const res = await apiJson("/api/explainer/render-demo", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          style_id: st.id,
          aspect_ratio: el("ev-aspect")?.value || "16:9",
          fps: Number(el("ev-fps")?.value || 30),
          duration_seconds: Math.min(30, Number(el("ev-duration")?.value || st.duration || 12)),
          bgm_style: el("ev-bgm-style")?.value || "ambient_library",
          bgm_track: (el("ev-bgm-style")?.value || "ambient_library") === "none" ? null : (el("ev-bgm-track")?.value || null),
          bgm_volume: Number(el("ev-bgm-gain")?.value || 0.14),
          bgm_lowpass_hz: parseInt(el("ev-bgm-lowpass")?.value || "2200", 10),
          with_voice: (el("ev-tts-engine")?.value || "webapp_voice_profile") !== "none",
          skip_qa: (el("ev-readcheck-qa")?.value || "both") === "skip",
        }),
      });
      setStatus(`🎞️ Started local demo render job ${res.job_id} for "${st.id}".`, "info");
      pollDemoJob(res.job_id);
      card?.scrollIntoView({ behavior: "smooth", block: "nearest" });
    } catch (e) {
      setBadge("ev-demo-status-badge", "failed", "err");
      if (logsEl) logsEl.textContent = e.message;
      setStatus(`Failed to start local demo render: ${e.message}`, "err");
      if (btn) btn.disabled = false;
    }
  }

  async function pollDemoJob(jobId) {
    try {
      const job = await apiJson(`/api/explainer/jobs/${encodeURIComponent(jobId)}`);
      if (el("ev-demo-logs")) el("ev-demo-logs").textContent = job.logs || "";
      if (el("ev-demo-job-meta")) {
        el("ev-demo-job-meta").textContent = `Job ${job.job_id} · Style: ${job.style_id} · ${job.aspect_ratio} @ ${job.fps}fps`;
      }
      if (job.note && el("ev-demo-note")) {
        el("ev-demo-note").style.display = "block";
        el("ev-demo-note").textContent = `ℹ️ ${job.note}`;
      }

      if (job.status === "completed") {
        setBadge("ev-demo-status-badge", "completed", "ok");
        if (el("ev-demo-media")) el("ev-demo-media").style.display = "grid";
        if (el("ev-demo-video") && job.video_url) {
          el("ev-demo-video").src = `${job.video_url}?t=${Date.now()}`;
        }
        const posterWrap = el("ev-demo-poster-wrap");
        const posterImg = el("ev-demo-poster");
        if (posterImg && job.poster_url) {
          posterImg.src = `${job.poster_url}?t=${Date.now()}`;
          if (posterWrap) posterWrap.style.display = "block";
        } else if (posterWrap) {
          posterWrap.style.display = "none";
        }
        setStatus(`✅ Local style demo "${job.style_id}" finished rendering!`, "ok");
        if (el("btn-ev-render-demo")) el("btn-ev-render-demo").disabled = false;
        return;
      }

      if (job.status === "failed") {
        setBadge("ev-demo-status-badge", "failed", "err");
        setStatus(`Local render failed: ${job.error || "Unknown error"}`, "err");
        if (el("btn-ev-render-demo")) el("btn-ev-render-demo").disabled = false;
        return;
      }

      setBadge("ev-demo-status-badge", job.status, "info");
      pollTimer = setTimeout(() => pollDemoJob(jobId), 2000);
    } catch (e) {
      setBadge("ev-demo-status-badge", "error", "err");
      if (el("btn-ev-render-demo")) el("btn-ev-render-demo").disabled = false;
    }
  }

  async function loadCompletedProjects(forceRefresh) {
    const card = el("ev-ready-card");
    const select = el("ev-project-select");
    if (!card || !select) return;
    try {
      const list = await apiJson("/api/projects");
      completedProjects = (Array.isArray(list) ? list : []).filter(
        (p) => p && p.outputs && p.outputs.final && (p.project_mode === "explainer_video" || p.settings?.project_mode === "explainer_video")
      );
      if (!completedProjects.length) {
        card.style.display = "none";
        return;
      }
      card.style.display = "block";
      select.innerHTML = completedProjects
        .map((p) => {
          const rating = p.outputs?.quality_review?.overall_score;
          const scoreTag = typeof rating === "number" ? ` [★ ${rating.toFixed(1)}/10]` : "";
          return `<option value="${esc(p.id)}">${esc(p.title || p.topic || p.id)}${scoreTag}</option>`;
        })
        .join("");
      const prefer =
        selectedProjectId && completedProjects.some((p) => p.id === selectedProjectId)
          ? selectedProjectId
          : completedProjects[0].id;
      select.value = prefer;
      if (forceRefresh || selectedProjectId !== prefer) {
        selectCompletedProject(prefer);
      }
    } catch (_) {
      card.style.display = "none";
    }
  }

  function selectCompletedProject(pid) {
    selectedProjectId = pid;
    const proj = completedProjects.find((p) => p.id === pid);
    if (!proj) return;
    const vid = el("ev-preview-video");
    const thumb = el("ev-thumb-preview");
    if (vid && proj.outputs?.final) {
      vid.src = `/api/projects/${encodeURIComponent(pid)}/files/${encodeURI(proj.outputs.final)}?t=${Date.now()}`;
    }
    if (thumb && proj.outputs?.thumbnail) {
      thumb.src = `/api/projects/${encodeURIComponent(pid)}/files/${encodeURI(proj.outputs.thumbnail)}?t=${Date.now()}`;
    }
    const resultsEl = el("ev-quality-review-results");
    if (resultsEl) {
      if (proj.outputs?.quality_review && typeof window.buildVideoQualityReviewHtml === "function") {
        resultsEl.style.display = "block";
        resultsEl.innerHTML = window.buildVideoQualityReviewHtml(proj.outputs.quality_review);
      } else {
        resultsEl.style.display = "none";
      }
    }
  }

  async function runQualityReview() {
    if (!selectedProjectId) return;
    const btn = el("btn-ev-quality-review");
    if (btn) {
      btn.disabled = true;
      btn.textContent = "⏳ Reviewing...";
    }
    try {
      const report = await apiJson(`/api/projects/${encodeURIComponent(selectedProjectId)}/quality-review`, {
        method: "POST",
      });
      const resultsEl = el("ev-quality-review-results");
      if (resultsEl && typeof window.buildVideoQualityReviewHtml === "function") {
        resultsEl.style.display = "block";
        resultsEl.innerHTML = window.buildVideoQualityReviewHtml(report);
      }
      const banner = el("ev-yt-ready-banner");
      if (banner) {
        banner.style.display = "flex";
        banner.innerHTML = `<span>✅ <b>Video is now ready for upload to YouTube</b> (Score: ${Number(report.overall_score || 0).toFixed(1)}/10)</span>`;
      }
    } catch (e) {
      setStatus(`Quality review failed: ${e.message}`, "err");
    } finally {
      if (btn) {
        btn.disabled = false;
        btn.textContent = "⭐ Quality Review";
      }
    }
  }

  window.initExplainerVideoStudio = initExplainerVideoStudio;
})();
