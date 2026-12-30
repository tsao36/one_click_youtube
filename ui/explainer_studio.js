/**
 * Explainer Stage Studio — Storyboard Review Gate & One-Click 1080p Render Controller.
 * Connects #tab-explainerstudio to /api/explainer/studio/*.
 */
(function () {
  "use strict";

  let initialized = false;
  let projectsCache = [];
  let currentProjectId = null;
  let currentStoryboard = null;
  let currentFinalMp4Url = null;
  let renderPollTimer = null;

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

  function setBanner(msg, kind = "info") {
    const b = el("es-status-banner");
    if (!b) return;
    if (!msg) {
      b.style.display = "none";
      b.textContent = "";
      return;
    }
    b.style.display = "block";
    b.textContent = msg;
    const styles = {
      ok: ["rgba(16,185,129,0.5)", "rgba(16,185,129,0.14)", "#d1fae5"],
      warn: ["rgba(245,158,11,0.5)", "rgba(245,158,11,0.14)", "#fef3c7"],
      err: ["rgba(239,68,68,0.55)", "rgba(239,68,68,0.14)", "#fee2e2"],
      info: ["rgba(56,189,248,0.45)", "rgba(14,116,144,0.16)", "#e0f2fe"],
    };
    const [bc, bg, col] = styles[kind] || styles.info;
    b.style.borderColor = bc;
    b.style.background = bg;
    b.style.color = col;
  }

  function updateStatusPill(status) {
    const pill = el("es-status-pill");
    if (!pill) return;
    if (status === "approved") {
      pill.textContent = "🟢 分鏡已核准 (Approved)";
      pill.style.background = "rgba(16, 185, 129, 0.18)";
      pill.style.borderColor = "rgba(16, 185, 129, 0.55)";
      pill.style.color = "#6ee7b7";
    } else {
      pill.textContent = "🟡 分鏡待審查 (Draft for Review)";
      pill.style.background = "rgba(245, 158, 11, 0.18)";
      pill.style.borderColor = "rgba(245, 158, 11, 0.55)";
      pill.style.color = "#fcd34d";
    }
  }

  async function loadStudioProjects(preferredId = null) {
    const sel = el("es-project-select");
    if (!sel) return;
    sel.innerHTML = `<option value="">載入 Explainer 專案中...</option>`;
    try {
      const data = await apiJson("/api/explainer/studio/projects");
      projectsCache = data.projects || [];
      if (!projectsCache.length) {
        sel.innerHTML = `<option value="">尚無 Explainer Video 專案</option>`;
        renderEmptyWall("請先至 Explainer Video 建立或產出一個 3D 解說影片專案。");
        return;
      }
      sel.innerHTML = projectsCache
        .map((p) => {
          const badge = p.has_storyboard
            ? p.storyboard_status === "approved"
              ? "🟢 已核准"
              : `🟡 ${p.scene_count} 幕分鏡`
            : "⚪ 待建分鏡";
          return `<option value="${esc(p.id)}">${esc(p.title)} [${badge}]</option>`;
        })
        .join("");

      const target =
        (preferredId && projectsCache.some((p) => p.id === preferredId) && preferredId) ||
        (currentProjectId && projectsCache.some((p) => p.id === currentProjectId) && currentProjectId) ||
        (projectsCache.find((p) => p.has_storyboard) || projectsCache[0]).id;

      sel.value = target;
      await loadProjectStoryboard(target);
    } catch (e) {
      setBanner(`載入專案失敗：${e.message}`, "err");
    }
  }

  function renderEmptyWall(text) {
    const grid = el("es-storyboard-grid");
    if (grid) {
      grid.innerHTML = `<div style="grid-column:1/-1; text-align:center; padding:42px 20px; color:#94a3b8; border:1px dashed rgba(148,163,184,0.3); border-radius:12px;">${esc(text)}</div>`;
    }
  }

  async function loadProjectStoryboard(projectId) {
    if (!projectId) return;
    currentProjectId = projectId;
    setBanner("載入分鏡圖與 3D 場景資料中...", "info");
    try {
      const data = await apiJson(`/api/explainer/studio/projects/${encodeURIComponent(projectId)}/storyboard`);
      currentStoryboard = data.storyboard || { scenes: [] };
      currentFinalMp4Url = data.finalMp4Url || null;
      updateStatusPill(currentStoryboard.status || "draft_for_review");

      const notesEl = el("es-director-notes");
      if (notesEl) notesEl.value = currentStoryboard.directorNotes || "";

      const metaEl = el("es-project-meta");
      if (metaEl) {
        const parts = [
          `ID: ${projectId}`,
          currentStoryboard.styleId ? `Style: ${currentStoryboard.styleId}` : null,
          `${(currentStoryboard.scenes || []).length} Scenes`,
          data.hasIndexHtml ? "✓ 3D index.html" : "✗ 缺 index.html",
          data.hasMasterAudio ? "✓ -14 LUFS 音軌" : "⚪ 尚無混音",
          data.hasFinalMp4 ? "✓ 已有 MP4 成片" : "⚪ 尚未算圖",
        ].filter(Boolean);
        metaEl.textContent = parts.join(" · ");
      }

      renderStoryboardWall();
      setBanner("", "info");
    } catch (e) {
      setBanner(`載入分鏡失敗：${e.message}`, "err");
    }
  }

  function renderStoryboardWall() {
    const grid = el("es-storyboard-grid");
    if (!grid || !currentStoryboard) return;
    const scenes = currentStoryboard.scenes || [];
    if (!scenes.length) {
      renderEmptyWall("此專案尚無分鏡資料，請點擊「📸 擷取全部分鏡預覽圖」自動從時間軸建立。");
      return;
    }

    grid.innerHTML = scenes
      .map((sc, idx) => {
        const beatTag =
          Array.isArray(sc.beatRange) && sc.beatRange.length
            ? `${sc.beatRange[0]}–${sc.beatRange[sc.beatRange.length - 1]}`
            : `Act ${sc.actIndex ?? idx}`;
        const imgBlock = sc.previewUrl
          ? `<img src="${esc(sc.previewUrl)}" alt="${esc(sc.title)}" class="es-scene-img" data-zoom-src="${esc(sc.previewUrl)}" data-zoom-title="${esc(sc.title)}" style="width:100%; aspect-ratio:16/9; object-fit:cover; display:block; cursor:zoom-in; background:#040a14;">`
          : `<div style="width:100%; aspect-ratio:16/9; display:flex; align-items:center; justify-content:center; background:#071122; color:#64748b; font-size:13px;">尚無預覽圖 · 請點擊重擷</div>`;

        const canPlay = Boolean(currentFinalMp4Url && Number(sc.end) > Number(sc.start));
        const timeRangeLabel = sc.timeRange || "";
        const durLabel = Number(sc.duration) > 0 ? `${Number(sc.duration).toFixed(1)}s` : "";
        return `
          <div class="es-scene-card" data-scene-idx="${idx}" style="background:rgba(10,19,36,0.92); border:1px solid rgba(56,189,248,0.28); border-radius:12px; overflow:hidden; display:flex; flex-direction:column;">
            <div style="position:relative;">
              ${imgBlock}
              <div style="position:absolute; top:10px; left:10px; background:rgba(4,10,20,0.86); border:1px solid rgba(56,189,248,0.55); color:#7dd3fc; font-size:11.5px; font-weight:800; padding:3px 9px; border-radius:999px;">
                Scene ${esc(sc.sceneIndex)} · ${esc(beatTag)}
              </div>
              <button type="button" class="btn-sec es-btn-recapture-one" data-scene-num="${esc(sc.sceneIndex)}" style="position:absolute; top:10px; right:10px; font-size:11.5px; padding:4px 9px; background:rgba(6,15,30,0.88); border-color:rgba(99,245,189,0.5); color:#6ee7b7;">
                🔄 重擷此幕
              </button>
            </div>
            <div style="padding:12px 14px; display:flex; flex-direction:column; gap:8px; flex:1;">
              <div class="es-play-row">
                <button type="button" class="es-btn-play-clip" data-scene-idx="${idx}" ${canPlay ? "" : 'disabled title="尚無完整 MP4 成片或時間軸資訊"'}>
                  ▶ 播放此幕${timeRangeLabel ? ` ${esc(timeRangeLabel)}` : ""}
                </button>
                ${durLabel ? `<span class="es-scene-dur-meta">${esc(durLabel)}</span>` : ""}
              </div>
              <div style="display:flex; gap:8px; align-items:center;">
                <input type="text" class="es-in-title" value="${esc(sc.title || "")}" placeholder="分鏡標題" style="flex:1; font-size:13.5px; font-weight:700; padding:6px 10px;">
                <label style="display:flex; align-items:center; gap:4px; font-size:11.5px; color:#94a3b8; white-space:nowrap;">
                  t=
                  <input type="number" step="0.5" min="0" class="es-in-time" value="${esc(sc.previewTime ?? 0)}" style="width:68px; font-size:12px; padding:5px 6px;">s
                </label>
              </div>
              <div>
                <div style="font-size:11px; color:#7dd3fc; font-weight:700; margin-bottom:3px;">3D 視覺隱喻 (Visual Metaphor)</div>
                <textarea class="es-in-metaphor" rows="2" style="width:100%; box-sizing:border-box; font-size:12px; line-height:1.45; padding:6px 8px; resize:vertical;">${esc(sc.visualMetaphor || "")}</textarea>
              </div>
              <div>
                <div style="font-size:11px; color:#94a3b8; font-weight:700; margin-bottom:3px;">🎥 鏡頭運鏡 (Camera)</div>
                <input type="text" class="es-in-camera" value="${esc(typeof sc.camera === "object" && sc.camera !== null ? (sc.camera.movement || JSON.stringify(sc.camera)) : (sc.camera || ""))}" style="width:100%; box-sizing:border-box; font-size:12px; padding:5px 8px;">
              </div>
              <div>
                <div style="font-size:11px; color:#fcd34d; font-weight:700; margin-bottom:3px;">💬 此幕修改意見 (選填，將傳給 Antigravity)</div>
                <input type="text" class="es-in-revise" value="${esc(sc.revisionNote || "")}" placeholder="例如：左側改成頭戴式耳機、拉遠鏡頭顯示 2.4GHz 標籤..." style="width:100%; box-sizing:border-box; font-size:12px; padding:5px 8px; border-color:rgba(245,158,11,0.35);">
              </div>
            </div>
          </div>
        `;
      })
      .join("");

    // Bind zoom & per-scene recapture
    grid.querySelectorAll(".es-scene-img").forEach((img) => {
      img.addEventListener("click", () => {
        openLightbox(img.dataset.zoomSrc, img.dataset.zoomTitle);
      });
    });
    grid.querySelectorAll(".es-btn-recapture-one").forEach((btn) => {
      btn.addEventListener("click", () => {
        const sNum = Number(btn.dataset.sceneNum);
        captureStoryboard(sNum);
      });
    });
    grid.querySelectorAll(".es-btn-play-clip").forEach((btn) => {
      btn.addEventListener("click", () => {
        if (btn.disabled || !currentFinalMp4Url || typeof window.openSceneClipPlayer !== "function") return;
        const sIdx = Number(btn.dataset.sceneIdx);
        const sc = scenes[sIdx];
        if (!sc) return;
        window.openSceneClipPlayer({
          videoUrl: currentFinalMp4Url,
          title: sc.title || `Scene ${sc.sceneIndex}`,
          sceneIndex: sc.sceneIndex,
          start: Number(sc.start) || 0,
          end: Number(sc.end) || 0,
          beats: sc.beats || [],
          scenes,
          currentIndex: sIdx,
        });
      });
    });
  }

  function collectStoryboardPayload() {
    const grid = el("es-storyboard-grid");
    const scenes = (currentStoryboard?.scenes || []).map((orig, idx) => {
      const card = grid?.querySelector(`.es-scene-card[data-scene-idx="${idx}"]`);
      if (!card) return orig;
      return {
        sceneIndex: Number(orig.sceneIndex ?? idx + 1),
        id: orig.id || `scene_${idx + 1}`,
        actIndex: Number(orig.actIndex ?? idx),
        title: card.querySelector(".es-in-title")?.value?.trim() || orig.title || "",
        beatRange: Array.isArray(orig.beatRange) ? orig.beatRange : [],
        previewTime: Number(card.querySelector(".es-in-time")?.value ?? orig.previewTime ?? 0),
        camera: card.querySelector(".es-in-camera")?.value?.trim() || "",
        visualMetaphor: card.querySelector(".es-in-metaphor")?.value?.trim() || "",
        previewImage: orig.previewImage || `storyboard/scene_${String(idx + 1).padStart(2, "0")}.png`,
        revisionNote: card.querySelector(".es-in-revise")?.value?.trim() || "",
      };
    });
    return {
      status: currentStoryboard?.status || "draft_for_review",
      directorNotes: el("es-director-notes")?.value?.trim() || "",
      scenes,
    };
  }

  async function saveStoryboard(silent = false) {
    if (!currentProjectId) return false;
    const payload = collectStoryboardPayload();
    try {
      await apiJson(`/api/explainer/studio/projects/${encodeURIComponent(currentProjectId)}/storyboard`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      if (!silent) setBanner("✅ 分鏡設定已儲存至 storyboard.json。", "ok");
      return true;
    } catch (e) {
      setBanner(`儲存分鏡失敗：${e.message}`, "err");
      return false;
    }
  }

  async function captureStoryboard(sceneIndex = null) {
    if (!currentProjectId) return;
    await saveStoryboard(true);
    setBanner(
      sceneIndex ? `📸 正在重新擷取 Scene ${sceneIndex} 預覽圖...` : "📸 正在擷取全部分鏡預覽圖 (~5 秒)...",
      "info"
    );
    try {
      const res = await apiJson(
        `/api/explainer/studio/projects/${encodeURIComponent(currentProjectId)}/storyboard/capture`,
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ scene_index: sceneIndex, aspect: "16:9" }),
        }
      );
      await loadProjectStoryboard(currentProjectId);
      setBanner(`✅ 已完成擷取 ${res.captured} 張 1920×1080 分鏡預覽圖！`, "ok");
    } catch (e) {
      setBanner(`擷取分鏡圖失敗：${e.message}`, "err");
    }
  }

  async function sendRevisionToAntigravity() {
    if (!currentProjectId) return;
    await saveStoryboard(true);
    const payload = collectStoryboardPayload();
    const sceneNotes = {};
    for (const sc of payload.scenes) {
      if (sc.revisionNote) sceneNotes[String(sc.sceneIndex)] = sc.revisionNote;
    }
    const overall = el("es-revise-feedback")?.value?.trim() || "";
    if (!overall && !Object.keys(sceneNotes).length) {
      setBanner("請先在上方「整體修改意見」或任一分鏡卡片的「💬 此幕修改意見」填寫需求。", "warn");
      return;
    }
    const feedback = overall || "請依照下方各分鏡指定修改意見更新 3D 場景與分鏡圖。";
    setBanner("✨ 正在將分鏡修改需求派送給 Antigravity...", "info");
    try {
      await apiJson(`/api/explainer/studio/projects/${encodeURIComponent(currentProjectId)}/storyboard/revise`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ feedback, scene_notes: sceneNotes, model: "pro" }),
      });
      setBanner("🚀 已將分鏡修改需求送交 Antigravity！修改完成後點擊「📸 擷取全部分鏡預覽圖」即可即時檢視。", "ok");
    } catch (e) {
      setBanner(`送出修改需求失敗：${e.message}`, "err");
    }
  }

  async function approveAndRenderFullVideo() {
    if (!currentProjectId) return;
    await saveStoryboard(true);
    if (!confirm("確定所有分鏡圖都已審核滿意，要核准並開始背景渲染完整 1080p MP4 成片嗎？")) return;
    setBanner("🚀 已核准分鏡！正在啟動完整 1080p MP4 渲染工作...", "info");
    try {
      const res = await apiJson(
        `/api/explainer/studio/projects/${encodeURIComponent(currentProjectId)}/storyboard/approve-render`,
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ aspect: "16:9", fps: 30 }),
        }
      );
      updateStatusPill("approved");
      pollRenderJob(res.job_id);
    } catch (e) {
      setBanner(`啟動全片渲染失敗：${e.message}`, "err");
    }
  }

  function pollRenderJob(jobId) {
    if (renderPollTimer) clearInterval(renderPollTimer);
    renderPollTimer = setInterval(async () => {
      try {
        const job = await apiJson(`/api/explainer/jobs/${encodeURIComponent(jobId)}`);
        if (job.status === "completed") {
          clearInterval(renderPollTimer);
          renderPollTimer = null;
          setBanner("🎉 完整 1080p 3D 成片渲染完成！可至 Player & YouTube 檢視並上傳。", "ok");
          loadStudioProjects(currentProjectId);
        } else if (job.status === "failed") {
          clearInterval(renderPollTimer);
          renderPollTimer = null;
          setBanner(`❌ 全片渲染失敗：${job.error || "Unknown error"}`, "err");
        } else {
          setBanner(`⏳ 渲染進行中 (${job.status})：${job.note || "處理中..."}`, "info");
        }
      } catch (e) {
        clearInterval(renderPollTimer);
        renderPollTimer = null;
      }
    }, 4000);
  }

  function openLightbox(src, title) {
    const lb = el("es-lightbox");
    const img = el("es-lightbox-img");
    const cap = el("es-lightbox-title");
    if (!lb || !img) return;
    img.src = src;
    if (cap) cap.textContent = title || "";
    lb.style.display = "flex";
  }

  function initExplainerStageStudio() {
    if (!initialized) {
      initialized = true;
      el("es-project-select")?.addEventListener("change", (e) => loadProjectStoryboard(e.target.value));
      el("btn-es-refresh")?.addEventListener("click", () => loadStudioProjects(currentProjectId));
      el("btn-es-save")?.addEventListener("click", () => saveStoryboard(false));
      el("btn-es-capture-all")?.addEventListener("click", () => captureStoryboard(null));
      el("btn-es-open-asset-review")?.addEventListener("click", () => {
        if (typeof window.openAssetReviewForProject === "function") {
          window.openAssetReviewForProject(currentProjectId);
        } else if (typeof window.switchTab === "function") {
          window.switchTab("assetreview");
        }
      });
      el("btn-es-revise")?.addEventListener("click", () => sendRevisionToAntigravity());
      el("btn-es-approve-render")?.addEventListener("click", () => approveAndRenderFullVideo());
      el("es-lightbox-close")?.addEventListener("click", () => {
        const lb = el("es-lightbox");
        if (lb) lb.style.display = "none";
      });
      el("es-lightbox")?.addEventListener("click", (e) => {
        if (e.target === el("es-lightbox")) el("es-lightbox").style.display = "none";
      });
    }
    loadStudioProjects(currentProjectId);
  }

  window.initExplainerStageStudio = initExplainerStageStudio;
})();
