/**
 * Video Asset & Scene Review Tab Controller (#tab-assetreview)
 * Unified quick review for portraits, castles, scenes/durations, armies, SFX/audio,
 * and outputs, with per-item auto-saved comments and batch edit prompt generator.
 */
(function () {
  "use strict";

  let initialized = false;
  let projectsCache = [];
  let currentProjectId = null;
  let inventory = null;
  let activeSection = "all";
  let searchQuery = "";
  let commentedOnly = false;
  let commentsState = { overall: "", items: {} };
  let saveTimer = null;
  let sharedAudio = null;
  let activePlayBtn = null;
  let renderedScenes = [];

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

  const el = (id) => document.getElementById(id);

  function lsKey(pid) {
    return `asset_review_comments_${pid}`;
  }

  function loadLocalDraft(pid) {
    try {
      const raw = localStorage.getItem(lsKey(pid));
      if (!raw) return null;
      return JSON.parse(raw);
    } catch (_) {
      return null;
    }
  }

  function saveLocalDraft(pid) {
    if (!pid) return;
    try {
      localStorage.setItem(
        lsKey(pid),
        JSON.stringify({
          overall: commentsState.overall || "",
          items: commentsState.items || {},
          updatedAt: Date.now(),
        })
      );
    } catch (_) {}
  }

  function setBanner(msg, kind = "info") {
    const b = el("ar-status-banner");
    if (!b) return;
    if (!msg) {
      b.style.display = "none";
      b.textContent = "";
      return;
    }
    b.style.display = "block";
    b.textContent = msg;
    b.className = `ar-banner ${kind}`;
  }

  function setSaveStatus(text, color = "#6ee7b7") {
    const s = el("ar-save-status");
    if (!s) return;
    s.textContent = text;
    s.style.color = color;
  }

  function countComments() {
    const itemCount = Object.values(commentsState.items || {}).filter((v) => String(v || "").trim()).length;
    const overallCount = String(commentsState.overall || "").trim() ? 1 : 0;
    return itemCount + overallCount;
  }

  function updateCommentCounters() {
    const total = countComments();
    const counter = el("ar-comment-counter");
    if (counter) counter.textContent = `💬 ${total} item${total === 1 ? "" : "s"} commented`;
    const filterBtn = el("btn-ar-filter-commented");
    if (filterBtn) {
      filterBtn.textContent = `💬 Commented Only (${total})`;
      filterBtn.classList.toggle("active", commentedOnly);
    }
    const pill = el("ar-status-pill");
    if (pill) {
      pill.textContent = total > 0 ? `${total} Comment${total === 1 ? "" : "s"} Drafted` : "Ready to Review";
    }
  }

  function scheduleSaveComments() {
    if (!currentProjectId) return;
    saveLocalDraft(currentProjectId);
    setSaveStatus("Saving...", "#fcd34d");
    if (saveTimer) clearTimeout(saveTimer);
    saveTimer = setTimeout(() => persistCommentsToServer(true), 600);
  }

  async function persistCommentsToServer(silent = true) {
    if (!currentProjectId) return false;
    const cleanItems = {};
    for (const [k, v] of Object.entries(commentsState.items || {})) {
      const trimmed = String(v || "").trim();
      if (trimmed) cleanItems[k] = trimmed;
    }
    const overall = String(commentsState.overall || "").trim();
    try {
      await apiJson(`/api/asset-review/projects/${encodeURIComponent(currentProjectId)}/comments`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ overall, items: cleanItems }),
      });
      setSaveStatus("Saved", "#6ee7b7");
      return true;
    } catch (e) {
      setSaveStatus("Local draft only", "#fca5a5");
      if (!silent) setBanner(`Failed to save comments: ${e.message}`, "err");
      return false;
    }
  }

  function matchesFilter(commentKey, textParts) {
    const commentVal = String(commentsState.items?.[commentKey] || "").trim();
    if (commentedOnly && !commentVal) return false;
    if (!searchQuery) return true;
    const q = searchQuery.toLowerCase();
    const hay = [...textParts, commentVal].filter(Boolean).join(" ").toLowerCase();
    return hay.includes(q);
  }

  function stopSfxAudio() {
    if (sharedAudio) {
      try {
        sharedAudio.pause();
        sharedAudio.currentTime = 0;
      } catch (_) {}
    }
    if (activePlayBtn) {
      activePlayBtn.classList.remove("playing");
      activePlayBtn.textContent = activePlayBtn.dataset.origLabel || "▶ Play";
      activePlayBtn = null;
    }
  }

  function playSfxPreview(url, btn) {
    if (activePlayBtn === btn && sharedAudio && !sharedAudio.paused) {
      stopSfxAudio();
      return;
    }
    stopSfxAudio();
    if (!sharedAudio) {
      sharedAudio = new Audio();
      sharedAudio.addEventListener("ended", () => stopSfxAudio());
      sharedAudio.addEventListener("error", () => {
        setBanner("Could not play SFX preview audio.", "warn");
        stopSfxAudio();
      });
    }
    activePlayBtn = btn;
    if (!btn.dataset.origLabel) btn.dataset.origLabel = btn.textContent;
    btn.classList.add("playing");
    btn.textContent = "■ Stop";
    sharedAudio.src = url;
    sharedAudio.play().catch((err) => {
      setBanner(`Audio playback failed: ${err.message}`, "warn");
      stopSfxAudio();
    });
  }

  function openLightbox(src, title) {
    const lb = el("ar-lightbox");
    const img = el("ar-lightbox-img");
    const cap = el("ar-lightbox-title");
    if (!lb || !img) return;
    img.src = src;
    if (cap) cap.textContent = title || "";
    lb.style.display = "flex";
  }

  function renderSummaryStrip() {
    const strip = el("ar-summary-strip");
    if (!strip || !inventory) return;
    const p = inventory.project || {};
    const stats = [
      `⏱ Duration: <strong>${esc(p.durationFormatted || "00:00.0")}</strong>`,
      `👤 Portraits: <strong>${(inventory.portraits || []).length}</strong>`,
      `🏯 Castles: <strong>${(inventory.castles || []).length}</strong>`,
      `🎬 Scenes: <strong>${(inventory.scenes || []).length}</strong>`,
      `⚔️ Armies: <strong>${(inventory.armies || []).length}</strong>`,
      `🔊 SFX: <strong>${(inventory.sfx?.catalog || []).length}</strong> types (${inventory.sfx?.totalCues || 0} cues)`,
      p.styleId ? `🎨 <strong>${esc(p.styleId)}</strong>` : "",
      p.voiceProfile ? `🎙 <strong>${esc(p.voiceProfile)}</strong>` : "",
    ].filter(Boolean);

    const videoToggle = p.finalMp4Url
      ? `<button type="button" id="btn-ar-toggle-video" class="btn-sec ar-btn-sm ar-video-toggle">▶ Preview Final MP4</button>`
      : "";

    strip.innerHTML =
      stats.map((s) => `<span class="ar-stat-pill">${s}</span>`).join("") +
      videoToggle +
      (p.finalMp4Url
        ? `<div id="ar-inline-video-wrap" style="display:none; width:100%;"><video controls preload="metadata" class="ar-inline-video" src="${esc(p.finalMp4Url)}"></video></div>`
        : "");

    el("btn-ar-toggle-video")?.addEventListener("click", () => {
      const wrap = el("ar-inline-video-wrap");
      const btn = el("btn-ar-toggle-video");
      if (!wrap || !btn) return;
      const show = wrap.style.display === "none";
      wrap.style.display = show ? "block" : "none";
      btn.textContent = show ? "Hide Final MP4" : "▶ Preview Final MP4";
    });
  }

  function renderSectionPills() {
    const bar = el("ar-section-pills");
    if (!bar || !inventory) return;
    const defs = [
      { id: "all", label: "All Items", count: null },
      { id: "portraits", label: "👤 Portraits", count: (inventory.portraits || []).length },
      { id: "castles", label: "🏯 Castles", count: (inventory.castles || []).length },
      { id: "scenes", label: "🎬 Scenes", count: (inventory.scenes || []).length },
      { id: "armies", label: "⚔️ Armies", count: (inventory.armies || []).length },
      { id: "sfx", label: "🔊 SFX & Audio", count: (inventory.sfx?.catalog || []).length + (inventory.sfx?.audioTracks || []).length },
      { id: "other", label: "🗺️ Maps & Outputs", count: (inventory.otherAssets || []).length },
    ];
    bar.innerHTML = defs
      .map((d) => {
        const countTxt = d.count === null ? "" : ` (${d.count})`;
        const emptyCls = d.count === 0 ? "empty" : "";
        const activeCls = activeSection === d.id ? "active" : "";
        return `<button type="button" class="ar-pill ${activeCls} ${emptyCls}" data-section="${esc(d.id)}">${esc(d.label)}${countTxt}</button>`;
      })
      .join("");
    bar.querySelectorAll(".ar-pill").forEach((btn) => {
      btn.addEventListener("click", () => {
        activeSection = btn.dataset.section || "all";
        renderSectionPills();
        renderSections();
      });
    });
  }

  function commentBoxHtml(key, placeholder) {
    const val = commentsState.items?.[key] || "";
    return `
      <div class="ar-comment-wrap">
        <textarea class="ar-comment-input" data-comment-key="${esc(key)}" rows="2" placeholder="${esc(placeholder || "Add edit comment...")}">${esc(val)}</textarea>
      </div>
    `;
  }

  function cardHasCommentClass(key) {
    return String(commentsState.items?.[key] || "").trim() ? "has-comment" : "";
  }

  function buildPortraitsSection() {
    const list = (inventory.portraits || []).filter((p) =>
      matchesFilter(`portrait:${p.id}`, [p.id, p.name, p.role, p.allegiance, p.timecode, p.filePath])
    );
    if (!list.length) return "";
    const cards = list
      .map((p) => {
        const key = `portrait:${p.id}`;
        const img = p.imageUrl
          ? `<img class="ar-media-img" loading="lazy" src="${esc(p.imageUrl)}" alt="${esc(p.name)}" data-zoom-src="${esc(p.imageUrl)}" data-zoom-title="${esc(p.name)} (${esc(p.id)})">`
          : `<div class="ar-media-placeholder"><span>👤</span><span>Missing ${esc(p.filePath)}</span></div>`;
        return `
          <div class="ar-card ${cardHasCommentClass(key)}" data-card-key="${esc(key)}">
            <div class="ar-faction-bar" style="background:${esc(p.color || "#C19D49")};"></div>
            <div class="ar-media-wrap ar-media-square">
              ${img}
              ${p.timecode ? `<span class="ar-badge-tl">${esc(p.timecode)}</span>` : ""}
              <span class="ar-comment-dot">💬</span>
            </div>
            <div class="ar-card-body">
              <div class="ar-card-title">${esc(p.name)}</div>
              <div class="ar-card-meta">
                <span>${esc(p.role || p.id)}</span>
                ${p.allegiance ? `<span class="ar-chip" style="border-color:${esc(p.color || "#7C91B6")};">${esc(p.allegiance)}</span>` : ""}
                <span class="ar-chip">${esc(p.id)}</span>
              </div>
            </div>
            ${commentBoxHtml(key, "Comment on this portrait (face, helmet, armor, faction badge)...")}
          </div>
        `;
      })
      .join("");
    return `
      <section class="ar-section" data-section-id="portraits">
        <div class="ar-section-head">
          <div class="ar-section-title">👤 Portraits <span class="ar-section-count">${list.length}</span></div>
        </div>
        <div class="ar-grid-portraits">${cards}</div>
      </section>
    `;
  }

  function buildCastlesSection() {
    const list = (inventory.castles || []).filter((c) =>
      matchesFilter(`castle:${c.id}`, [c.id, c.varName, c.name, c.world, c.factionLabel])
    );
    if (!list.length) return "";
    const cards = list
      .map((c) => {
        const key = `castle:${c.id}`;
        let media = "";
        if (c.has3dPreview && c.previewUrl) {
          media = `<img class="ar-media-img" loading="lazy" src="${esc(c.previewUrl)}" alt="${esc(c.name)}" data-zoom-src="${esc(c.previewUrl)}" data-zoom-title="🏯 ${esc(c.name)} (${esc(c.world)})">`;
        } else if (c.fallbackImageUrl) {
          media = `
            <img class="ar-media-img ar-media-img-dim" loading="lazy" src="${esc(c.fallbackImageUrl)}" alt="${esc(c.name)}">
            <div class="ar-placeholder-overlay">
              <div style="font-size:28px;">🏯</div>
              <div style="font-weight:800; font-size:13px;">${esc(c.name)}</div>
              <div class="ar-placeholder-hint">Click "Render 3D Close-ups" above</div>
            </div>
          `;
        } else {
          media = `
            <div class="ar-media-placeholder">
              <div style="font-size:28px;">🏯</div>
              <div style="font-weight:700;">${esc(c.name)}</div>
              <div class="ar-placeholder-hint">Click "Render 3D Close-ups"</div>
            </div>
          `;
        }
        return `
          <div class="ar-card ${cardHasCommentClass(key)}" data-card-key="${esc(key)}">
            <div class="ar-faction-bar" style="background:${esc(c.color || "#f7cb67")};"></div>
            <div class="ar-media-wrap ar-media-3d">
              ${media}
              <span class="ar-badge-tl">${esc(c.world || "3D")}</span>
              ${c.scale ? `<span class="ar-badge-tr">scale ${esc(c.scale)}</span>` : ""}
              <span class="ar-comment-dot">💬</span>
            </div>
            <div class="ar-card-body">
              <div class="ar-card-title">${esc(c.name)}</div>
              <div class="ar-card-meta">
                <span class="ar-chip" style="border-color:${esc(c.color || "#7C91B6")};">${esc(c.factionLabel)}</span>
                ${c.tiers ? `<span class="ar-chip">${esc(c.tiers)} tiers</span>` : ""}
                ${c.lineNumber ? `<span class="ar-chip">L${esc(c.lineNumber)}</span>` : ""}
              </div>
            </div>
            ${commentBoxHtml(key, "Comment on castle position, color, scale, or model...")}
          </div>
        `;
      })
      .join("");
    return `
      <section class="ar-section" data-section-id="castles">
        <div class="ar-section-head">
          <div class="ar-section-title">🏯 Castles <span class="ar-section-count">${list.length}</span></div>
          <button type="button" class="btn-sec ar-btn-sm ar-btn-gold ar-trigger-capture-3d">📸 Render 3D Close-ups</button>
        </div>
        <div class="ar-grid-castles">${cards}</div>
      </section>
    `;
  }

  function buildScenesSection() {
    const list = (inventory.scenes || []).filter((s) =>
      matchesFilter(`scene:${s.id}`, [s.id, s.title, s.enTitle, s.visualMetaphor, s.camera, s.narrationPreview, s.timeRange])
    );
    renderedScenes = list;
    if (!list.length) return "";
    const finalMp4Url = inventory?.project?.finalMp4Url || null;
    const cards = list
      .map((s, idx) => {
        const key = `scene:${s.id}`;
        const canPlay = Boolean(finalMp4Url && Number(s.end) > Number(s.start));
        const img = s.imageUrl
          ? `<img class="ar-media-img" loading="lazy" src="${esc(s.imageUrl)}" alt="${esc(s.title)}" data-zoom-src="${esc(s.imageUrl)}" data-zoom-title="Scene ${esc(s.sceneIndex)} · ${esc(s.title)} (${esc(s.timeRange)})">`
          : `<div class="ar-media-placeholder"><span>🎬</span><span>No preview image yet</span></div>`;
        const pBadges = (s.portraitsInScene || [])
          .map((pr) => `<span class="ar-chip">👤 ${esc(pr.name)}</span>`)
          .join("");
        const sfxBadges = (s.sfxInScene || [])
          .slice(0, 6)
          .map((sf) => `<span class="ar-chip ar-chip-foley">🔊 ${esc(sf)}</span>`)
          .join("");
        const beatsHtml =
          Array.isArray(s.beats) && s.beats.length
            ? `
              <details class="ar-beats-details">
                <summary>Narration beats (${s.beats.length})</summary>
                <div class="ar-beats-list">
                  ${s.beats
                    .map((b) => {
                      const bStart = Number(b.start);
                      const tcEl =
                        finalMp4Url && Number.isFinite(bStart)
                          ? `<button type="button" class="ar-beat-play-btn" data-scene-list-idx="${idx}" data-beat-start="${bStart}" title="Jump to ${esc(b.timecode)}">▶ ${esc(b.timecode)} (${esc(b.duration)}s)</button>`
                          : `<span class="ar-beat-tc">${esc(b.timecode)} (${esc(b.duration)}s)</span>`;
                      return `<div class="ar-beat-row">${tcEl}<span>${esc(b.text)}</span></div>`;
                    })
                    .join("")}
                </div>
              </details>
            `
            : "";
        return `
          <div class="ar-card ${cardHasCommentClass(key)}" data-card-key="${esc(key)}">
            <div class="ar-media-wrap ar-media-16x9">
              ${img}
              <span class="ar-badge-tl">Scene ${esc(s.sceneIndex)}${s.isBonus ? " · Bonus" : ""}</span>
              <span class="ar-badge-tr">${s.duration > 0 ? `${esc(s.duration.toFixed(1))}s` : esc(s.timeRange)}</span>
              <span class="ar-comment-dot">💬</span>
            </div>
            <div class="ar-card-body">
              <div class="ar-scene-title-row">
                <div class="ar-card-title">${esc(s.title)}</div>
                <button type="button" class="ar-scene-play-btn" data-scene-list-idx="${idx}" ${canPlay ? "" : 'disabled title="Final MP4 not rendered yet"'}>▶ Play Clip</button>
              </div>
              <div class="ar-card-meta">
                <span class="ar-chip ar-chip-time">${esc(s.timeRange)}${s.duration > 0 && !String(s.timeRange).includes(`${s.duration.toFixed(1)}s`) ? ` · ${esc(s.duration.toFixed(1))}s` : ""}</span>
                ${s.beatCount ? `<span class="ar-chip">${esc(s.beatCount)} beats</span>` : ""}
                ${pBadges}
                ${sfxBadges}
              </div>
              ${s.visualMetaphor ? `<div class="ar-scene-desc">${esc(s.visualMetaphor)}</div>` : ""}
              ${s.camera ? `<div class="ar-scene-camera">🎥 ${esc(s.camera)}</div>` : ""}
              ${beatsHtml}
            </div>
            ${commentBoxHtml(key, "Comment on scene image, duration, camera, labels, or narration...")}
          </div>
        `;
      })
      .join("");
    return `
      <section class="ar-section" data-section-id="scenes">
        <div class="ar-section-head">
          <div class="ar-section-title">🎬 Scenes &amp; Duration <span class="ar-section-count">${list.length}</span></div>
        </div>
        <div class="ar-grid-scenes">${cards}</div>
      </section>
    `;
  }

  function buildArmiesSection() {
    const list = (inventory.armies || []).filter((a) =>
      matchesFilter(`army:${a.id}`, [a.id, a.unitKey, a.name, a.factionLabel, a.clan, a.unitType])
    );
    if (!list.length) return "";
    const cards = list
      .map((a) => {
        const key = `army:${a.id}`;
        const media =
          a.has3dPreview && a.previewUrl
            ? `<img class="ar-media-img" loading="lazy" src="${esc(a.previewUrl)}" alt="${esc(a.name)}" data-zoom-src="${esc(a.previewUrl)}" data-zoom-title="⚔️ ${esc(a.name)} (${esc(a.factionLabel)})">`
            : `
              <div class="ar-media-placeholder" style="background:radial-gradient(circle at 50% 35%, ${esc(a.color || "#233B6D")}55, #060b16 88%);">
                <div style="font-size:28px;">${a.cavalry ? "🐎" : "⚔️"}</div>
                <div style="font-weight:800; font-size:13px;">${esc(a.name)}</div>
                <div class="ar-placeholder-hint">Clan: ${esc(a.clan)} · ${esc(a.count)} units</div>
              </div>
            `;
        return `
          <div class="ar-card ${cardHasCommentClass(key)}" data-card-key="${esc(key)}">
            <div class="ar-faction-bar" style="background:${esc(a.color || "#7C91B6")};"></div>
            <div class="ar-media-wrap ar-media-3d">
              ${media}
              <span class="ar-badge-tl">${esc(a.unitType)}</span>
              <span class="ar-badge-tr">×${esc(a.count)}</span>
              <span class="ar-comment-dot">💬</span>
            </div>
            <div class="ar-card-body">
              <div class="ar-card-title">${esc(a.name)}</div>
              <div class="ar-card-meta">
                <span class="ar-chip" style="border-color:${esc(a.color || "#7C91B6")};">${esc(a.factionLabel)}</span>
                <span class="ar-chip">clan: ${esc(a.clan)}</span>
                ${a.lineNumber ? `<span class="ar-chip">L${esc(a.lineNumber)}</span>` : ""}
              </div>
            </div>
            ${commentBoxHtml(key, "Comment on this army (count, armor color, banner, position, movement)...")}
          </div>
        `;
      })
      .join("");
    return `
      <section class="ar-section" data-section-id="armies">
        <div class="ar-section-head">
          <div class="ar-section-title">⚔️ Armies &amp; Formations <span class="ar-section-count">${list.length}</span></div>
          <button type="button" class="btn-sec ar-btn-sm ar-btn-gold ar-trigger-capture-3d">📸 Render 3D Close-ups</button>
        </div>
        <div class="ar-grid-armies">${cards}</div>
      </section>
    `;
  }

  function buildSfxSection() {
    const sfx = inventory.sfx || { audioTracks: [], catalog: [], timeline: [] };
    const tracks = (sfx.audioTracks || []).filter((t) =>
      matchesFilter(`audio:${t.id}`, [t.id, t.label, t.filePath, t.meta])
    );
    const catalog = (sfx.catalog || []).filter((c) =>
      matchesFilter(`sfx:${c.id}`, [c.id, c.label, c.category])
    );
    const timeline = (sfx.timeline || []).filter((c) =>
      matchesFilter(`sfxcue:${c.id}`, [c.id, c.sfx, c.label, c.sceneTitle, c.beatText, c.timecode])
    );

    if (!tracks.length && !catalog.length && !timeline.length) return "";

    const trackCards = tracks
      .map((t) => {
        const key = `audio:${t.id}`;
        return `
          <div class="ar-card ${cardHasCommentClass(key)}" data-card-key="${esc(key)}">
            <div class="ar-card-body">
              <div class="ar-card-title">🎵 ${esc(t.label)}</div>
              <div class="ar-card-meta">
                <span class="ar-chip">${esc(t.filePath)}</span>
                ${t.sizeMb ? `<span class="ar-chip">${esc(t.sizeMb)} MB</span>` : ""}
                ${t.meta ? `<span class="ar-chip">${esc(t.meta)}</span>` : ""}
              </div>
              <audio controls preload="none" class="ar-audio-el" src="${esc(t.url)}"></audio>
            </div>
            ${commentBoxHtml(key, "Comment on volume, track choice, pacing, or mix...")}
          </div>
        `;
      })
      .join("");

    const sfxCards = catalog
      .map((c) => {
        const key = `sfx:${c.id}`;
        const catCls = c.category === "battle_sfx" ? "ar-chip-battle" : "ar-chip-foley";
        const catTxt = c.category === "battle_sfx" ? "Battle SFX" : "Foley";
        const tcs = (c.occurrences || [])
          .slice(0, 8)
          .map((o) => `<span class="ar-chip ar-chip-time" title="Scene ${esc(o.sceneIndex || "?")}: ${esc(o.beatText || "")}">${esc(o.timecode)}</span>`)
          .join("");
        const more = (c.occurrences || []).length > 8 ? `<span class="ar-chip">+${c.occurrences.length - 8}</span>` : "";
        return `
          <div class="ar-card ${cardHasCommentClass(key)}" data-card-key="${esc(key)}">
            <div class="ar-card-body">
              <div class="ar-sfx-top">
                <div style="min-width:0;">
                  <div class="ar-card-title">${esc(c.label)}</div>
                  <div class="ar-card-meta">
                    <span class="ar-chip ${catCls}">${esc(catTxt)}</span>
                    <span class="ar-chip">${esc(c.id)}</span>
                    <span class="ar-chip">×${esc(c.count)}</span>
                    <span class="ar-chip">gain ${esc(c.avgGain)}</span>
                  </div>
                </div>
                <button type="button" class="ar-play-btn" data-play-url="${esc(c.previewUrl)}">▶ Play</button>
              </div>
              <div class="ar-tc-list">${tcs}${more}</div>
            </div>
            ${commentBoxHtml(key, "Comment on this SFX (louder/softer, replace sound, remove, timing)...")}
          </div>
        `;
      })
      .join("");

    const cueRows = timeline
      .map((c) => {
        const key = `sfxcue:${c.id}`;
        const val = commentsState.items?.[key] || "";
        return `
          <tr class="${val ? "has-comment" : ""}" data-card-key="${esc(key)}">
            <td style="font-family:monospace; color:#7dd3fc; white-space:nowrap;">${esc(c.timecode)}</td>
            <td style="white-space:nowrap;">S${esc(c.sceneIndex || "?")}</td>
            <td><strong>${esc(c.sfx)}</strong><div style="font-size:10.5px; color:var(--text-muted);">${esc(c.label)}</div></td>
            <td><button type="button" class="ar-play-btn" data-play-url="${esc(c.previewUrl)}">▶</button></td>
            <td style="white-space:nowrap; font-family:monospace; font-size:11px;">g=${esc(c.gain)} p=${esc(c.pan)}</td>
            <td style="max-width:260px; font-size:11.5px; color:var(--text-secondary);">${esc(c.beatText)}</td>
            <td><input type="text" class="ar-cue-comment-input" data-comment-key="${esc(key)}" value="${esc(val)}" placeholder="Cue comment..."></td>
          </tr>
        `;
      })
      .join("");

    const timelineHtml = timeline.length
      ? `
        <details class="ar-timeline-details">
          <summary>Chronological SFX Cue Timeline (${timeline.length} cues)</summary>
          <div class="ar-cue-table-wrap">
            <table class="ar-cue-table">
              <thead>
                <tr>
                  <th>Time</th><th>Scene</th><th>SFX</th><th>Preview</th><th>Gain / Pan</th><th>Context</th><th>Comment</th>
                </tr>
              </thead>
              <tbody>${cueRows}</tbody>
            </table>
          </div>
        </details>
      `
      : "";

    return `
      <section class="ar-section" data-section-id="sfx">
        <div class="ar-section-head">
          <div class="ar-section-title">🔊 SFX &amp; Audio <span class="ar-section-count">${catalog.length} types · ${timeline.length} cues</span></div>
        </div>
        ${trackCards ? `<div class="ar-grid-audio">${trackCards}</div>` : ""}
        ${sfxCards ? `<div class="ar-grid-sfx">${sfxCards}</div>` : ""}
        ${timelineHtml}
      </section>
    `;
  }

  function buildOtherAssetsSection() {
    const list = (inventory.otherAssets || []).filter((o) =>
      matchesFilter(`asset:${o.id}`, [o.id, o.label, o.kind, o.filePath, o.meta])
    );
    if (!list.length) return "";
    const cards = list
      .map((o) => {
        const key = `asset:${o.id}`;
        const media =
          o.mediaType === "video"
            ? `<video controls preload="metadata" class="ar-media-img" style="object-fit:contain; cursor:default;" src="${esc(o.url)}"></video>`
            : `<img class="ar-media-img" loading="lazy" src="${esc(o.url)}" alt="${esc(o.label)}" data-zoom-src="${esc(o.url)}" data-zoom-title="${esc(o.label)}">`;
        return `
          <div class="ar-card ${cardHasCommentClass(key)}" data-card-key="${esc(key)}">
            <div class="ar-media-wrap ar-media-16x9">
              ${media}
              <span class="ar-badge-tl">${esc(o.kind)}</span>
              <span class="ar-comment-dot">💬</span>
            </div>
            <div class="ar-card-body">
              <div class="ar-card-title">${esc(o.label)}</div>
              <div class="ar-card-meta">
                <span class="ar-chip">${esc(o.filePath)}</span>
                ${o.meta ? `<span class="ar-chip">${esc(o.meta)}</span>` : ""}
              </div>
            </div>
            ${commentBoxHtml(key, "Comment on this map, terrain, B-roll, thumbnail, or QA sheet...")}
          </div>
        `;
      })
      .join("");
    return `
      <section class="ar-section" data-section-id="other">
        <div class="ar-section-head">
          <div class="ar-section-title">🗺️ Maps, Terrains, B-Roll &amp; Outputs <span class="ar-section-count">${list.length}</span></div>
        </div>
        <div class="ar-grid-other">${cards}</div>
      </section>
    `;
  }

  function renderSections() {
    const container = el("ar-sections-container");
    if (!container) return;
    if (!inventory) {
      container.innerHTML = `<div class="ar-empty-state">Select a project to review its assets.</div>`;
      return;
    }

    const parts = [];
    if (activeSection === "all" || activeSection === "portraits") parts.push(buildPortraitsSection());
    if (activeSection === "all" || activeSection === "castles") parts.push(buildCastlesSection());
    if (activeSection === "all" || activeSection === "scenes") parts.push(buildScenesSection());
    if (activeSection === "all" || activeSection === "armies") parts.push(buildArmiesSection());
    if (activeSection === "all" || activeSection === "sfx") parts.push(buildSfxSection());
    if (activeSection === "all" || activeSection === "other") parts.push(buildOtherAssetsSection());

    const html = parts.filter(Boolean).join("");
    container.innerHTML =
      html ||
      `<div class="ar-empty-state">${
        commentedOnly
          ? "No commented items match the current filter."
          : searchQuery
          ? "No assets match your search query."
          : "No items found in this section for the selected project."
      }</div>`;
  }

  async function loadProjects(preferredId = null) {
    const sel = el("ar-project-select");
    if (!sel) return;
    sel.innerHTML = `<option value="">Loading projects...</option>`;
    try {
      const data = await apiJson("/api/asset-review/projects");
      projectsCache = data.projects || [];
      if (!projectsCache.length) {
        sel.innerHTML = `<option value="">No projects found</option>`;
        return;
      }
      sel.innerHTML = projectsCache
        .map((p) => {
          const tags = [];
          if (p.portrait_count) tags.push(`${p.portrait_count}p`);
          if (p.scene_count) tags.push(`${p.scene_count}s`);
          if (p.comment_count) tags.push(`💬${p.comment_count}`);
          const suffix = tags.length ? ` [${tags.join(" · ")}]` : "";
          return `<option value="${esc(p.id)}">${esc(p.title)}${suffix}</option>`;
        })
        .join("");

      const target =
        (preferredId && projectsCache.some((p) => p.id === preferredId) && preferredId) ||
        (currentProjectId && projectsCache.some((p) => p.id === currentProjectId) && currentProjectId) ||
        (projectsCache.find((p) => p.portrait_count > 0 && p.has_index_html) ||
          projectsCache.find((p) => p.has_index_html) ||
          projectsCache[0]).id;

      sel.value = target;
      await loadProjectInventory(target);
    } catch (e) {
      setBanner(`Failed to load projects: ${e.message}`, "err");
    }
  }

  async function loadProjectInventory(projectId) {
    if (!projectId) return;
    stopSfxAudio();
    currentProjectId = projectId;
    setBanner("Loading all assets for review...", "info");
    try {
      const data = await apiJson(`/api/asset-review/projects/${encodeURIComponent(projectId)}`);
      inventory = data;

      const serverComments = data.comments || { overall: "", items: {} };
      const localDraft = loadLocalDraft(projectId);
      const serverTs = serverComments.updatedAt ? Date.parse(serverComments.updatedAt) || 0 : 0;
      if (localDraft && localDraft.updatedAt && localDraft.updatedAt > serverTs && (Object.keys(localDraft.items || {}).length || localDraft.overall)) {
        commentsState = {
          overall: localDraft.overall || serverComments.overall || "",
          items: { ...(serverComments.items || {}), ...(localDraft.items || {}) },
        };
      } else {
        commentsState = {
          overall: serverComments.overall || "",
          items: { ...(serverComments.items || {}) },
        };
      }

      const overallEl = el("ar-overall-comment");
      if (overallEl) overallEl.value = commentsState.overall || "";

      renderSummaryStrip();
      renderSectionPills();
      renderSections();
      updateCommentCounters();
      setSaveStatus("Saved", "#6ee7b7");
      setBanner("", "info");
    } catch (e) {
      setBanner(`Failed to load project assets: ${e.message}`, "err");
    }
  }

  async function capture3dCloseups() {
    if (!currentProjectId) return;
    const btn = el("btn-ar-capture-3d");
    const orig = btn ? btn.textContent : "";
    if (btn) {
      btn.disabled = true;
      btn.textContent = "⏳ Rendering 3D close-ups...";
    }
    setBanner("Rendering headless 3D studio close-ups for castles & armies (this takes ~10–25s)...", "info");
    try {
      const res = await apiJson(`/api/asset-review/projects/${encodeURIComponent(currentProjectId)}/capture-3d-assets`, {
        method: "POST",
      });
      await loadProjectInventory(currentProjectId);
      const errNote = res.errors && res.errors.length ? ` (${res.errors.length} warnings)` : "";
      setBanner(
        `✅ Captured ${res.captured_castles || 0} castle and ${res.captured_armies || 0} army 3D close-up previews${errNote}!`,
        res.errors && res.errors.length ? "warn" : "ok"
      );
    } catch (e) {
      setBanner(`3D close-up capture failed: ${e.message}`, "err");
    } finally {
      if (btn) {
        btn.disabled = false;
        btn.textContent = orig || "📸 Render 3D Close-ups (Castles & Armies)";
      }
    }
  }

  async function generateEditPrompt() {
    if (!currentProjectId) return;
    if (saveTimer) {
      clearTimeout(saveTimer);
      saveTimer = null;
    }
    const cleanItems = {};
    for (const [k, v] of Object.entries(commentsState.items || {})) {
      const trimmed = String(v || "").trim();
      if (trimmed) cleanItems[k] = trimmed;
    }
    const overall = String(commentsState.overall || "").trim();
    if (!overall && !Object.keys(cleanItems).length) {
      setBanner("Please add at least one comment below an item (or in Overall Notes) first.", "warn");
      return;
    }

    setBanner("Compiling all comments into a structured batch edit prompt...", "info");
    try {
      const res = await apiJson(`/api/asset-review/projects/${encodeURIComponent(currentProjectId)}/build-edit-prompt`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ overall, items: cleanItems }),
      });
      const modal = el("ar-prompt-modal");
      const out = el("ar-prompt-output");
      const sub = el("ar-prompt-modal-sub");
      const fb = el("ar-copy-feedback");
      if (out) out.value = res.prompt || "";
      if (sub) sub.textContent = `${res.comment_count || 0} comment(s) compiled for ${currentProjectId}. Paste back into chat to apply all edits at once.`;
      if (fb) fb.textContent = "";
      if (modal) modal.style.display = "flex";
      setSaveStatus("Saved", "#6ee7b7");
      setBanner("", "info");
    } catch (e) {
      setBanner(`Failed to build edit prompt: ${e.message}`, "err");
    }
  }

  async function copyPromptToClipboard() {
    const out = el("ar-prompt-output");
    const fb = el("ar-copy-feedback");
    const text = out?.value || "";
    if (!text) return;
    let ok = false;
    if (navigator.clipboard?.writeText) {
      try {
        await navigator.clipboard.writeText(text);
        ok = true;
      } catch (_) {}
    }
    if (!ok && out) {
      out.focus();
      out.select();
      try {
        ok = document.execCommand("copy");
      } catch (_) {}
    }
    if (fb) {
      fb.textContent = ok ? "✅ Copied! Paste it back in chat." : "Press Ctrl+C to copy manually.";
      fb.style.color = ok ? "#6ee7b7" : "#fcd34d";
    }
    if (ok && typeof window.showToast === "function") {
      window.showToast("📋 Edit prompt copied to clipboard!", 3000);
    }
  }

  function downloadPromptMd() {
    const text = el("ar-prompt-output")?.value || "";
    if (!text || !currentProjectId) return;
    const blob = new Blob([text], { type: "text/markdown;charset=utf-8" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = `edit_prompt_${currentProjectId}.md`;
    document.body.appendChild(a);
    a.click();
    setTimeout(() => {
      URL.revokeObjectURL(a.href);
      a.remove();
    }, 200);
  }

  async function sendPromptToAntigravity() {
    const prompt = el("ar-prompt-output")?.value?.trim() || "";
    const fb = el("ar-copy-feedback");
    if (!prompt || !currentProjectId) return;
    if (fb) {
      fb.textContent = "Sending to Antigravity...";
      fb.style.color = "#93c5fd";
    }
    try {
      await apiJson("/api/antigravity/create-video-conversation", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          mode: "custom",
          title: `[Asset Review Edit] ${currentProjectId}`,
          prompt,
          spec: { project_id: currentProjectId, source: "asset_review" },
          tags: ["asset-review", currentProjectId],
        }),
      });
      if (fb) {
        fb.textContent = "🚀 Dispatched to Antigravity!";
        fb.style.color = "#6ee7b7";
      }
    } catch (e) {
      if (fb) {
        fb.textContent = `Could not dispatch (${e.message}) — copy & paste instead.`;
        fb.style.color = "#fcd34d";
      }
    }
  }

  async function clearAllComments() {
    if (!currentProjectId) return;
    if (countComments() === 0) return;
    if (!confirm("Clear all review comments for this project?")) return;
    commentsState = { overall: "", items: {} };
    const overallEl = el("ar-overall-comment");
    if (overallEl) overallEl.value = "";
    try {
      localStorage.removeItem(lsKey(currentProjectId));
    } catch (_) {}
    await persistCommentsToServer(false);
    renderSections();
    updateCommentCounters();
    setBanner("Cleared all review comments.", "ok");
  }

  function bindEventsOnce() {
    if (initialized) return;
    initialized = true;

    el("ar-project-select")?.addEventListener("change", (e) => loadProjectInventory(e.target.value));
    el("btn-ar-refresh")?.addEventListener("click", () => loadProjects(currentProjectId));
    el("btn-ar-capture-3d")?.addEventListener("click", capture3dCloseups);
    el("btn-ar-generate-prompt")?.addEventListener("click", generateEditPrompt);
    el("btn-ar-generate-prompt-top")?.addEventListener("click", generateEditPrompt);
    el("btn-ar-clear-comments")?.addEventListener("click", clearAllComments);

    el("ar-search")?.addEventListener("input", (e) => {
      searchQuery = (e.target.value || "").trim();
      renderSections();
    });

    el("btn-ar-filter-commented")?.addEventListener("click", () => {
      commentedOnly = !commentedOnly;
      updateCommentCounters();
      renderSections();
    });

    el("ar-overall-comment")?.addEventListener("input", (e) => {
      commentsState.overall = e.target.value || "";
      updateCommentCounters();
      scheduleSaveComments();
    });

    // Delegated handlers inside sections container
    const container = el("ar-sections-container");
    container?.addEventListener("input", (e) => {
      const target = e.target;
      const key = target?.dataset?.commentKey;
      if (!key) return;
      const val = target.value || "";
      if (val.trim()) {
        commentsState.items[key] = val;
      } else {
        delete commentsState.items[key];
      }
      const card = target.closest("[data-card-key]");
      if (card) card.classList.toggle("has-comment", Boolean(val.trim()));
      updateCommentCounters();
      scheduleSaveComments();
    });

    container?.addEventListener("click", (e) => {
      const scenePlayBtn = e.target.closest(".ar-scene-play-btn");
      if (scenePlayBtn && !scenePlayBtn.disabled) {
        const sIdx = Number(scenePlayBtn.dataset.sceneListIdx);
        const sc = renderedScenes[sIdx];
        const videoUrl = inventory?.project?.finalMp4Url || null;
        if (sc && videoUrl && typeof window.openSceneClipPlayer === "function") {
          stopSfxAudio();
          window.openSceneClipPlayer({
            videoUrl,
            title: sc.title,
            sceneIndex: sc.sceneIndex,
            start: Number(sc.start) || 0,
            end: Number(sc.end) || 0,
            beats: sc.beats || [],
            scenes: renderedScenes,
            currentIndex: sIdx,
          });
        }
        return;
      }
      const beatPlayBtn = e.target.closest(".ar-beat-play-btn");
      if (beatPlayBtn) {
        const sIdx = Number(beatPlayBtn.dataset.sceneListIdx);
        const beatStart = Number(beatPlayBtn.dataset.beatStart);
        const sc = renderedScenes[sIdx];
        const videoUrl = inventory?.project?.finalMp4Url || null;
        if (sc && videoUrl && typeof window.openSceneClipPlayer === "function") {
          stopSfxAudio();
          window.openSceneClipPlayer({
            videoUrl,
            title: sc.title,
            sceneIndex: sc.sceneIndex,
            start: Number(sc.start) || 0,
            end: Number(sc.end) || 0,
            beats: sc.beats || [],
            scenes: renderedScenes,
            currentIndex: sIdx,
            initialSeek: Number.isFinite(beatStart) ? beatStart : Number(sc.start) || 0,
          });
        }
        return;
      }
      const playBtn = e.target.closest(".ar-play-btn");
      if (playBtn && playBtn.dataset.playUrl) {
        playSfxPreview(playBtn.dataset.playUrl, playBtn);
        return;
      }
      const capBtn = e.target.closest(".ar-trigger-capture-3d");
      if (capBtn) {
        capture3dCloseups();
        return;
      }
      const img = e.target.closest("[data-zoom-src]");
      if (img) {
        openLightbox(img.dataset.zoomSrc, img.dataset.zoomTitle);
      }
    });

    // Prompt modal actions
    el("btn-ar-close-prompt")?.addEventListener("click", () => {
      const m = el("ar-prompt-modal");
      if (m) m.style.display = "none";
    });
    el("ar-prompt-modal")?.addEventListener("click", (e) => {
      if (e.target === el("ar-prompt-modal")) el("ar-prompt-modal").style.display = "none";
    });
    el("btn-ar-copy-prompt")?.addEventListener("click", copyPromptToClipboard);
    el("btn-ar-download-prompt")?.addEventListener("click", downloadPromptMd);
    el("btn-ar-send-ag")?.addEventListener("click", sendPromptToAntigravity);

    // Lightbox close
    el("btn-ar-lightbox-close")?.addEventListener("click", () => {
      const lb = el("ar-lightbox");
      if (lb) lb.style.display = "none";
    });
    el("ar-lightbox")?.addEventListener("click", (e) => {
      if (e.target === el("ar-lightbox")) el("ar-lightbox").style.display = "none";
    });
  }

  function initAssetReview(preferredProjectId = null) {
    bindEventsOnce();
    loadProjects(preferredProjectId || currentProjectId);
  }

  function openAssetReviewForProject(projectId) {
    currentProjectId = projectId || currentProjectId;
    if (typeof window.switchTab === "function") {
      window.switchTab("assetreview");
    } else {
      initAssetReview(projectId);
    }
  }

  window.initAssetReview = initAssetReview;
  window.openAssetReviewForProject = openAssetReviewForProject;
})();
