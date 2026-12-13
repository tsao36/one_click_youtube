/* Remotion Studio 控制台 (Creator Control Center) */
(function () {
  const state = {
    initialized: false,
    presets: [],
    sampleProject: null,
    voices: [],
    avatars: [],
    selectedPresetId: "jinleidian_dark",
    style: {
      bg: "#080B10",
      surface: "#111722",
      primaryAccent: "#F97316",
      secondaryAccent: "#3B82F6",
      dangerAccent: "#EF4444",
      emeraldAccent: "#10B981",
      referenceLabel: "進壘點・暗黑數據戰情室",
    },
    scenes: [],
    subtitles: [],
    audio: {
      narrationSrc: "",
      narrationUrl: "",
      bgmSrc: "military-spending/bgm.mp3",
      bgmVolume: 0.16,
      whooshSrc: "military-spending/whoosh.mp3",
      totalDurationSec: 0,
    },
    avatar: {
      enabled: false,
      name: "",
      display_name: "",
      placement: "fullscreen_to_pip",
      sizePct: 22,
      shape: "circle",
      fullscreenSec: 6,
      pipSec: 8,
    },
    currentProjectId: null,
    currentJobId: null,
    pollTimer: null,
    voiceDirty: true,
  };

  const ARCHETYPES = [
    { value: "world_map", label: "世界熱力地圖 (World Map)" },
    { value: "kpi_dashboard", label: "三欄 KPI 儀表板 (KPI Cards)" },
    { value: "bar_ranking", label: "橫向數據排行 (Bar Ranking)" },
    { value: "cliff_distribution", label: "極端斷崖對比 (Cliff Chart)" },
    { value: "iceberg_ledger", label: "冰山帳本拆解 (Iceberg Ledger)" },
    { value: "step_architecture", label: "三步驟架構流 (Step Architecture)" },
    { value: "synthesis_matrix", label: "三維度結論矩陣 (Synthesis Matrix)" },
  ];

  const $ = (id) => document.getElementById(id);

  function setStatus(msg, tone = "info") {
    const el = $("rc-status-banner");
    if (!el) return;
    const colors = {
      info: { bg: "rgba(59,130,246,0.12)", border: "rgba(59,130,246,0.4)", text: "#93C5FD" },
      ok: { bg: "rgba(16,185,129,0.12)", border: "rgba(16,185,129,0.45)", text: "#6EE7B7" },
      warn: { bg: "rgba(245,158,11,0.12)", border: "rgba(245,158,11,0.45)", text: "#FCD34D" },
      err: { bg: "rgba(239,68,68,0.14)", border: "rgba(239,68,68,0.5)", text: "#FCA5A5" },
    };
    const c = colors[tone] || colors.info;
    el.style.background = c.bg;
    el.style.borderColor = c.border;
    el.style.color = c.text;
    el.textContent = msg;
  }

  function escapeHtml(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  async function fetchJson(url, opts) {
    if (typeof window.apiJson === "function") {
      return window.apiJson(url, opts);
    }
    const res = await fetch(url, opts);
    const data = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(data.detail || `HTTP ${res.status}`);
    return data;
  }

  function syncStyleInputs() {
    if ($("rc-color-bg")) $("rc-color-bg").value = state.style.bg || "#080B10";
    if ($("rc-color-primary")) $("rc-color-primary").value = state.style.primaryAccent || "#F97316";
    if ($("rc-color-secondary")) $("rc-color-secondary").value = state.style.secondaryAccent || "#3B82F6";
    if ($("rc-color-danger")) $("rc-color-danger").value = state.style.dangerAccent || "#EF4444";
    if ($("rc-style-label-badge")) {
      $("rc-style-label-badge").textContent = state.style.referenceLabel || "自訂風格";
    }
  }

  function renderStylePresets() {
    const grid = $("rc-style-preset-grid");
    if (!grid) return;
    grid.innerHTML = state.presets
      .map((p) => {
        const active = p.id === state.selectedPresetId;
        const st = p.style || {};
        return `
          <button type="button" class="rc-preset-card ${active ? "active" : ""}" data-preset-id="${escapeHtml(p.id)}">
            <div class="rc-preset-swatches">
              <span style="background:${st.bg};border:1px solid #334155"></span>
              <span style="background:${st.primaryAccent}"></span>
              <span style="background:${st.secondaryAccent}"></span>
              <span style="background:${st.dangerAccent}"></span>
            </div>
            <div class="rc-preset-name">${escapeHtml(p.name)}</div>
            <div class="rc-preset-desc">${escapeHtml(p.description)}</div>
          </button>
        `;
      })
      .join("");

    grid.querySelectorAll(".rc-preset-card").forEach((btn) => {
      btn.addEventListener("click", () => {
        const id = btn.getAttribute("data-preset-id");
        const found = state.presets.find((x) => x.id === id);
        if (!found) return;
        state.selectedPresetId = found.id;
        state.style = { ...state.style, ...found.style };
        if (found.reference_url && $("rc-ref-url")) {
          $("rc-ref-url").value = found.reference_url;
        }
        syncStyleInputs();
        renderStylePresets();
        setStatus(`已套用參考風格：${found.name}`, "ok");
      });
    });
  }

  function renderVoicesSelect() {
    const sel = $("rc-voice-select");
    if (!sel) return;
    if (!state.voices.length) {
      sel.innerHTML = `<option value="voai_于廷">VoAI - 于廷 (預設)</option>`;
      return;
    }
    sel.innerHTML = state.voices
      .map((v) => {
        const name = v.name || v.voice || "";
        const label = v.display_name || name;
        const selected = name === "voai_于廷" ? "selected" : "";
        return `<option value="${escapeHtml(name)}" ${selected}>${escapeHtml(label)}</option>`;
      })
      .join("");
  }

  function renderAvatarsPicker() {
    const grid = $("rc-avatar-grid");
    if (!grid) return;
    if (!state.avatars.length) {
      grid.innerHTML = `<div style="font-size:12px;color:#94a3b8;">尚未建立虛擬講者，可前往「Virtual Presenters」分頁新增。</div>`;
      return;
    }
    grid.innerHTML = state.avatars
      .map((a) => {
        const active = state.avatar.name === a.name;
        const img = a.image_url
          ? `<img src="${escapeHtml(a.image_url)}" alt="${escapeHtml(a.display_name || a.name)}" />`
          : `<div class="rc-avatar-placeholder">👤</div>`;
        return `
          <button type="button" class="rc-avatar-chip ${active ? "active" : ""}" data-avatar-name="${escapeHtml(a.name)}">
            ${img}
            <span>${escapeHtml(a.display_name || a.name)}</span>
          </button>
        `;
      })
      .join("");

    grid.querySelectorAll(".rc-avatar-chip").forEach((btn) => {
      btn.addEventListener("click", () => {
        const nm = btn.getAttribute("data-avatar-name");
        const found = state.avatars.find((x) => x.name === nm);
        state.avatar.name = nm || "";
        state.avatar.display_name = found?.display_name || nm || "";
        state.avatar.voice_profile = found?.voice_profile || "";
        if (!state.avatar.enabled && $("rc-avatar-enabled")) {
          state.avatar.enabled = true;
          $("rc-avatar-enabled").checked = true;
        }
        syncAvatarVoiceProfile(found);
        renderAvatarsPicker();
      });
    });
  }

  function syncAvatarVoiceProfile(avatarObj) {
    if (!avatarObj || !avatarObj.voice_profile) return;
    const targetVoice = avatarObj.voice_profile;
    const sel = $("rc-voice-select");
    if (!sel) return;
    const match = Array.from(sel.options).find(
      (opt) => opt.value === targetVoice || opt.value.toLowerCase() === targetVoice.toLowerCase()
    );
    if (match) {
      if (sel.value !== match.value) {
        sel.value = match.value;
        state.voiceDirty = true;
      }
      setStatus(
        `已自動連動虛擬講者「${avatarObj.display_name || avatarObj.name}」的綁定聲音：${match.textContent}`,
        "ok"
      );
    }
  }

  function renderScenesEditor() {
    const container = $("rc-scenes-list");
    const countBadge = $("rc-scene-count");
    if (countBadge) countBadge.textContent = `${state.scenes.length} 個分鏡`;
    if (!container) return;

    if (!state.scenes.length) {
      container.innerHTML = `
        <div class="rc-empty-scenes">
          <div style="font-size:28px;margin-bottom:8px;">🎬</div>
          <div style="font-weight:700;color:#e2e8f0;margin-bottom:4px;">尚未建立分鏡腳本</div>
          <div style="font-size:13px;color:#94a3b8;">在左側輸入主題並點擊「✨ 使用 Gemini Neon 生成腳本」，或點擊上方「📊 載入範例：全球軍費真相」。</div>
        </div>
      `;
      return;
    }

    container.innerHTML = state.scenes
      .map((sc, idx) => {
        const archOpts = ARCHETYPES.map(
          (a) => `<option value="${a.value}" ${sc.archetype === a.value ? "selected" : ""}>${a.label}</option>`
        ).join("");
        const durSec = sc.durationInFrames ? `${(sc.durationInFrames / 30).toFixed(1)}s` : "自動";
        return `
          <div class="rc-scene-card" data-scene-idx="${idx}" style="border-left: 4px solid ${escapeHtml(sc.accentColor || state.style.primaryAccent)}">
            <div class="rc-scene-head">
              <div class="rc-scene-head-left">
                <span class="rc-scene-num">#${idx + 1}</span>
                <input type="text" class="rc-scene-title-input" data-field="title" value="${escapeHtml(sc.title || "")}" placeholder="分鏡洞察主標題" />
              </div>
              <div class="rc-scene-actions">
                <span class="rc-dur-pill">${durSec}</span>
                <button type="button" class="btn-sec rc-mini-btn" data-action="up" title="上移">↑</button>
                <button type="button" class="btn-sec rc-mini-btn" data-action="down" title="下移">↓</button>
                <button type="button" class="btn-sec rc-mini-btn btn-danger" data-action="delete" title="刪除">✕</button>
              </div>
            </div>

            <div class="rc-scene-meta-row">
              <label>視覺版型
                <select data-field="archetype">${archOpts}</select>
              </label>
              <label>來源眉標 (Eyebrow)
                <input type="text" data-field="eyebrow" value="${escapeHtml(sc.eyebrow || "")}" />
              </label>
              <label>濾鏡標籤
                <input type="text" data-field="badgeText" value="${escapeHtml(sc.badgeText || "")}" />
              </label>
              <label>重點色
                <input type="color" data-field="accentColor" value="${escapeHtml(sc.accentColor || state.style.primaryAccent)}" />
              </label>
            </div>

            <label class="rc-scene-narration-label">旁白文稿（將用於 TTS 配音與字幕）
              <textarea rows="3" data-field="narration">${escapeHtml(sc.narration || "")}</textarea>
            </label>

            <details class="rc-scene-data-details">
              <summary>進階數據欄位（Callout / KPIs / Bars / Steps JSON）</summary>
              <div class="rc-scene-callout-grid">
                <label>底部重點結論標題
                  <input type="text" data-field="calloutTitle" value="${escapeHtml(sc.calloutTitle || "")}" />
                </label>
                <label>補充說明
                  <input type="text" data-field="calloutBody" value="${escapeHtml(sc.calloutBody || "")}" />
                </label>
              </div>
              <label style="display:block;margin-top:8px;font-size:12px;color:#94a3b8;">圖表數據 JSON（kpis / bars / steps）
                <textarea rows="4" class="rc-json-box" data-field="dataJson">${escapeHtml(
                  JSON.stringify({ kpis: sc.kpis || [], bars: sc.bars || [], steps: sc.steps || [] }, null, 2)
                )}</textarea>
              </label>
            </details>
          </div>
        `;
      })
      .join("");

    container.querySelectorAll(".rc-scene-card").forEach((card) => {
      const idx = Number(card.getAttribute("data-scene-idx"));
      card.querySelectorAll("[data-field]").forEach((input) => {
        input.addEventListener("input", () => {
          const field = input.getAttribute("data-field");
          if (!state.scenes[idx]) return;
          if (field === "dataJson") {
            try {
              const parsed = JSON.parse(input.value);
              if (Array.isArray(parsed.kpis)) state.scenes[idx].kpis = parsed.kpis;
              if (Array.isArray(parsed.bars)) state.scenes[idx].bars = parsed.bars;
              if (Array.isArray(parsed.steps)) state.scenes[idx].steps = parsed.steps;
              input.style.borderColor = "#334155";
            } catch {
              input.style.borderColor = "#EF4444";
            }
          } else {
            state.scenes[idx][field] = input.value;
            if (field === "narration") {
              state.voiceDirty = true;
            }
            if (field === "accentColor") {
              card.style.borderLeftColor = input.value;
            }
          }
        });
      });

      card.querySelectorAll("[data-action]").forEach((btn) => {
        btn.addEventListener("click", () => {
          const act = btn.getAttribute("data-action");
          if (act === "up" && idx > 0) {
            const tmp = state.scenes[idx - 1];
            state.scenes[idx - 1] = state.scenes[idx];
            state.scenes[idx] = tmp;
            renderScenesEditor();
          } else if (act === "down" && idx < state.scenes.length - 1) {
            const tmp = state.scenes[idx + 1];
            state.scenes[idx + 1] = state.scenes[idx];
            state.scenes[idx] = tmp;
            renderScenesEditor();
          } else if (act === "delete") {
            state.scenes.splice(idx, 1);
            renderScenesEditor();
          }
        });
      });
    });
  }

  function updateVideoPreview(url, projectId) {
    const vid = $("rc-video-preview");
    const empty = $("rc-video-empty");
    const pidBadge = $("rc-project-id-badge");
    if (vid && url) {
      vid.src = `${url}?t=${Date.now()}`;
      vid.style.display = "block";
      vid.load();
      if (empty) empty.style.display = "none";
    }
    if (projectId) {
      state.currentProjectId = projectId;
      if (pidBadge) pidBadge.textContent = `Project: ${projectId}`;
    }
  }

  async function refreshRenderHistory(selectLatest = false) {
    const sel = $("rc-render-history-select");
    if (!sel) return;
    try {
      const data = await fetchJson("/api/remotion-console/renders");
      const list = Array.isArray(data?.renders) ? data.renders : [];
      sel.innerHTML = `<option value="">選擇已渲染影片 (${list.length})</option>` + list
        .map((r) => `<option value="${escapeHtml(r.url)}">${escapeHtml(r.filename)} (${r.size_mb} MB)</option>`)
        .join("");
      if (selectLatest && list.length > 0) {
        sel.value = list[0].url;
        updateVideoPreview(list[0].url, state.currentProjectId);
      }
    } catch {
      // ignore
    }
  }

  async function loadSampleMilitaryProject() {
    if (!state.sampleProject) return;
    const sp = state.sampleProject;
    if ($("rc-topic")) $("rc-topic").value = sp.topic;
    if ($("rc-title")) $("rc-title").value = sp.title;
    if ($("rc-duration")) $("rc-duration").value = String(sp.duration_minutes || 5);
    if ($("rc-ref-url")) $("rc-ref-url").value = sp.reference_url || "";
    state.selectedPresetId = sp.style_preset_id || "jinleidian_dark";
    const foundPreset = state.presets.find((p) => p.id === state.selectedPresetId);
    if (foundPreset) state.style = { ...foundPreset.style };
    state.scenes = JSON.parse(JSON.stringify(sp.scenes || []));
    syncStyleInputs();
    renderStylePresets();
    renderScenesEditor();
    if (sp.sample_video_url) {
      updateVideoPreview(sp.sample_video_url, state.currentProjectId);
    }
    setStatus("已載入「全球軍費真相」完整範例與已渲染影片，可直接編輯分鏡、重新配音渲染，或一鍵上傳 YouTube。", "ok");
  }

  async function analyzeReferenceUrl() {
    const url = ($("rc-ref-url")?.value || "").trim();
    if (!url) return setStatus("請先輸入 YouTube 參考影片連結", "warn");
    const btn = $("rc-btn-analyze-ref");
    if (btn) btn.disabled = true;
    setStatus("正在使用 yt-dlp + Gemini 4 Neon 分析參考影片風格...", "info");
    try {
      const res = await fetchJson("/api/remotion-console/analyze-reference", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ url }),
      });
      if (res.style) {
        state.style = { ...state.style, ...res.style };
        syncStyleInputs();
      }
      const box = $("rc-ref-analysis-result");
      if (box) {
        box.style.display = "block";
        box.innerHTML = `
          <div style="font-weight:700;color:#f8fafc;margin-bottom:4px;">✓ ${escapeHtml(res.meta?.title || res.style?.referenceLabel || "參考影片分析完成")}</div>
          <div style="font-size:12px;color:#cbd5e1;line-height:1.5;">${escapeHtml(res.summary || "")}</div>
        `;
      }
      setStatus("參考影片風格 DNA 已萃取並套用至色票！", "ok");
    } catch (e) {
      setStatus(`分析參考影片失敗：${e.message}`, "err");
    } finally {
      if (btn) btn.disabled = false;
    }
  }

  async function generateScriptWithGeminiNeon() {
    const topic = ($("rc-topic")?.value || "").trim();
    if (!topic) return setStatus("請先輸入影片主題再生成腳本", "warn");
    const btn = $("rc-btn-gen-script");
    if (btn) btn.disabled = true;
    setStatus("正在使用 Gemini 4 Neon 生成高密度數據腳本與視覺分鏡...", "info");
    try {
      const res = await fetchJson("/api/remotion-console/generate-script", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          topic,
          title: ($("rc-title")?.value || "").trim(),
          duration_minutes: Number($("rc-duration")?.value || 3),
          language: $("rc-language")?.value || "Traditional Chinese",
          user_notes: ($("rc-notes")?.value || "").trim(),
          reference_style: state.style,
          llm_provider: "gemini-4-neon",
        }),
      });
      if (res.title && $("rc-title")) $("rc-title").value = res.title;
      state.scenes = res.scenes || [];
      state.subtitles = [];
      state.audio.narrationSrc = "";
      state.currentProjectId = null;
      if ($("rc-project-id-badge")) $("rc-project-id-badge").textContent = "Project: 新專案（待渲染）";
      state.voiceDirty = true;
      renderScenesEditor();
      setStatus(`Gemini 4 Neon 已生成 ${state.scenes.length} 個視覺分鏡！您可以直接微調文字與圖表數據。`, "ok");
    } catch (e) {
      setStatus(`Gemini Neon 腳本生成失敗：${e.message}`, "err");
    } finally {
      if (btn) btn.disabled = false;
    }
  }

  async function previewSelectedVoice() {
    const voiceName = $("rc-voice-select")?.value;
    if (!voiceName) return;
    const audio = $("rc-audio-preview");
    if (!audio) return;
    audio.src = `/api/voices/${encodeURIComponent(voiceName)}/test_sample?t=${Date.now()}`;
    audio.style.display = "block";
    audio.play().catch(() => {});
    setStatus(`正在試聽聲音：${voiceName}`, "info");
  }

  async function generateVoiceTrack() {
    if (!state.scenes.length) return setStatus("請先生成或載入分鏡，再合成旁白配音", "warn");
    const btn = $("rc-btn-gen-voice");
    if (btn) btn.disabled = true;
    setStatus("正在使用現有 TTS 引擎合成逐幕旁白並對齊字幕時間軸...", "info");
    try {
      const res = await fetchJson("/api/remotion-console/generate-voice", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          scenes: state.scenes,
          voice_profile: $("rc-voice-select")?.value || "voai_于廷",
          speech_rate: Number($("rc-speech-rate")?.value || 1.05),
          include_bgm: Boolean($("rc-include-bgm")?.checked),
          bgm_volume: Number($("rc-bgm-volume")?.value || 0.16),
        }),
      });
      state.scenes = res.scenes || state.scenes;
      state.subtitles = res.subtitles || [];
      state.audio.narrationSrc = res.narration_public_path || "";
      state.audio.narrationUrl = res.narration_url || "";
      state.audio.bgmSrc = res.bgm_public_path || "";
      state.audio.whooshSrc = res.whoosh_public_path || "";
      state.audio.totalDurationSec = res.total_duration_sec || 0;
      state.voiceDirty = false;
      renderScenesEditor();

      const audioEl = $("rc-audio-preview");
      if (audioEl && state.audio.narrationUrl) {
        audioEl.src = `${state.audio.narrationUrl}?t=${Date.now()}`;
        audioEl.style.display = "block";
      }
      setStatus(`旁白配音完成（總長 ${state.audio.totalDurationSec} 秒，共 ${state.subtitles.length} 句同步字幕）！`, "ok");
      return true;
    } catch (e) {
      setStatus(`旁白生成失敗：${e.message}`, "err");
      return false;
    } finally {
      if (btn) btn.disabled = false;
    }
  }

  async function renderRemotionVideo() {
    if (!state.scenes.length) return setStatus("請先準備分鏡再開始渲染", "warn");
    const btn = $("rc-btn-render");
    const bar = $("rc-render-progress-fill");
    const txt = $("rc-render-progress-text");
    if (btn) btn.disabled = true;

    // Auto-generate TTS narration & synced subtitles if missing or script changed
    if (state.voiceDirty || !state.audio.narrationSrc || !state.subtitles.length) {
      if (bar) bar.style.width = "2%";
      if (txt) txt.textContent = "步驟 1/2：正在自動合成 TTS 旁白與同步字幕...";
      const ok = await generateVoiceTrack();
      if (!ok) {
        if (btn) btn.disabled = false;
        if (txt) txt.textContent = "旁白合成失敗，已中止渲染";
        return;
      }
    }

    if (bar) bar.style.width = "6%";
    if (txt) txt.textContent = "步驟 2/2：正在啟動 Remotion 1080p 渲染...";

    state.avatar.enabled = Boolean($("rc-avatar-enabled")?.checked);
    state.avatar.placement = $("rc-avatar-placement")?.value || "fullscreen_to_pip";
    state.avatar.shape = $("rc-avatar-shape")?.value || "circle";
    state.avatar.sizePct = Number($("rc-avatar-size")?.value || 22);
    state.avatar.fullscreenSec = Number($("rc-avatar-fullscreen-sec")?.value || 6);
    state.avatar.pipSec = Number($("rc-avatar-pip-sec")?.value || 8);
    state.audio.bgmVolume = Number($("rc-bgm-volume")?.value || 0.16);

    setStatus("已送出 1080p Remotion 渲染任務，請稍候...", "info");
    try {
      const res = await fetchJson("/api/remotion-console/render", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          title: ($("rc-title")?.value || $("rc-topic")?.value || "Remotion 數據專題").trim(),
          topic: ($("rc-topic")?.value || "").trim(),
          style: state.style,
          scenes: state.scenes,
          subtitles: state.subtitles,
          audio: {
            narrationSrc: state.audio.narrationSrc || null,
            bgmSrc: $("rc-include-bgm")?.checked ? state.audio.bgmSrc : null,
            bgmVolume: state.audio.bgmVolume,
            whooshSrc: state.audio.whooshSrc || null,
          },
          avatar: state.avatar,
          voice_profile: $("rc-voice-select")?.value || "",
          project_id: state.currentProjectId,
        }),
      });
      state.currentJobId = res.job_id;
      state.currentProjectId = res.project_id;
      pollRenderJob(res.job_id);
    } catch (e) {
      setStatus(`啟動渲染失敗：${e.message}`, "err");
      if (btn) btn.disabled = false;
    }
  }

  function pollRenderJob(jobId) {
    if (state.pollTimer) clearInterval(state.pollTimer);
    state.pollTimer = setInterval(async () => {
      try {
        const j = await fetchJson(`/api/remotion-console/jobs/${jobId}`);
        const bar = $("rc-render-progress-fill");
        const txt = $("rc-render-progress-text");
        if (bar) bar.style.width = `${j.progress || 0}%`;
        if (txt) txt.textContent = j.message || `${j.progress || 0}%`;

        if (j.status === "completed") {
          clearInterval(state.pollTimer);
          state.pollTimer = null;
          if ($("rc-btn-render")) $("rc-btn-render").disabled = false;
          const finalUrl = j.mp4_url || j.project_video_url;
          updateVideoPreview(finalUrl, j.project_id);
          refreshRenderHistory(false).then(() => {
            const sel = $("rc-render-history-select");
            if (sel && finalUrl) sel.value = finalUrl;
          });
          if (typeof window.loadProjects === "function") {
            window.loadProjects();
          }
          if (j.project_id && typeof window.selectProject === "function") {
            window.selectProject(j.project_id);
          }
          setStatus(`1080p Remotion 影片渲染完成（${j.project_id}）！可直接預覽或點擊「上傳至 YouTube」。`, "ok");
        } else if (j.status === "failed") {
          clearInterval(state.pollTimer);
          state.pollTimer = null;
          if ($("rc-btn-render")) $("rc-btn-render").disabled = false;
          setStatus(`渲染失敗：${j.error || j.message}`, "err");
        }
      } catch (e) {
        clearInterval(state.pollTimer);
        state.pollTimer = null;
        if ($("rc-btn-render")) $("rc-btn-render").disabled = false;
        setStatus(`查詢渲染進度失敗：${e.message}`, "err");
      }
    }, 1500);
  }

  async function openCreatorYouTubeUpload() {
    try {
      let pid = state.currentProjectId;
      if (!pid) {
        setStatus("正在將已渲染的 Remotion 影片註冊至專案庫以開啟 YouTube 上傳視窗...", "info");
        const reg = await fetchJson("/api/remotion-console/register-sample-project", { method: "POST" });
        pid = reg.project_id;
        state.currentProjectId = pid;
        if ($("rc-project-id-badge")) $("rc-project-id-badge").textContent = `Project: ${pid}`;
      }
      if (typeof window.openYouTubeUploadModal === "function") {
        window.openYouTubeUploadModal(pid);
      } else {
        setStatus("找不到 YouTube 上傳模組 (openYouTubeUploadModal)", "err");
      }
    } catch (e) {
      setStatus(`無法開啟 YouTube 上傳：${e.message}`, "err");
    }
  }

  function addBlankScene() {
    const idx = state.scenes.length + 1;
    state.scenes.push({
      id: `scene_${Date.now()}`,
      chapterLabel: `0${idx} // NEW SECTION`,
      eyebrow: `DATA BRIEFING 0${idx}`,
      title: `新分鏡重點標題 ${idx}`,
      badgeText: "數據視角",
      accentColor: state.style.primaryAccent,
      archetype: "bar_ranking",
      narration: "",
      bars: [
        { label: "項目 A", value: 100, displayValue: "100", highlight: true, note: "重點" },
        { label: "項目 B", value: 60, displayValue: "60", note: "對照" },
      ],
      kpis: [],
      steps: [],
      calloutTitle: "",
      calloutBody: "",
    });
    renderScenesEditor();
  }

  function bindEvents() {
    $("rc-btn-load-sample")?.addEventListener("click", loadSampleMilitaryProject);
    $("rc-btn-analyze-ref")?.addEventListener("click", analyzeReferenceUrl);
    $("rc-btn-gen-script")?.addEventListener("click", generateScriptWithGeminiNeon);
    $("rc-btn-preview-voice")?.addEventListener("click", previewSelectedVoice);
    $("rc-btn-gen-voice")?.addEventListener("click", generateVoiceTrack);
    $("rc-btn-render")?.addEventListener("click", renderRemotionVideo);
    $("rc-btn-yt-upload")?.addEventListener("click", openCreatorYouTubeUpload);
    $("rc-btn-yt-upload-top")?.addEventListener("click", openCreatorYouTubeUpload);
    $("rc-btn-add-scene")?.addEventListener("click", addBlankScene);
    $("rc-render-history-select")?.addEventListener("change", (e) => {
      if (e.target.value) updateVideoPreview(e.target.value, state.currentProjectId);
    });

    $("rc-color-bg")?.addEventListener("input", (e) => { state.style.bg = e.target.value; });
    $("rc-color-primary")?.addEventListener("input", (e) => { state.style.primaryAccent = e.target.value; });
    $("rc-color-secondary")?.addEventListener("input", (e) => { state.style.secondaryAccent = e.target.value; });
    $("rc-color-danger")?.addEventListener("input", (e) => { state.style.dangerAccent = e.target.value; });

    $("rc-voice-select")?.addEventListener("change", () => { state.voiceDirty = true; });
    $("rc-speech-rate")?.addEventListener("input", (e) => {
      state.voiceDirty = true;
      if ($("rc-speech-rate-val")) $("rc-speech-rate-val").textContent = `${Number(e.target.value).toFixed(2)}x`;
    });
    $("rc-bgm-volume")?.addEventListener("input", (e) => {
      if ($("rc-bgm-volume-val")) $("rc-bgm-volume-val").textContent = `${Math.round(Number(e.target.value) * 100)}%`;
    });
    $("rc-avatar-size")?.addEventListener("input", (e) => {
      if ($("rc-avatar-size-val")) $("rc-avatar-size-val").textContent = `${e.target.value}%`;
    });
    $("rc-avatar-fullscreen-sec")?.addEventListener("input", (e) => {
      if ($("rc-avatar-fs-val")) $("rc-avatar-fs-val").textContent = `${e.target.value}s`;
    });
    $("rc-avatar-pip-sec")?.addEventListener("input", (e) => {
      if ($("rc-avatar-pip-val")) $("rc-avatar-pip-val").textContent = `${e.target.value}s`;
    });
    $("rc-avatar-enabled")?.addEventListener("change", (e) => {
      state.avatar.enabled = e.target.checked;
      if (state.avatar.enabled && state.avatar.name) {
        const found = state.avatars.find((x) => x.name === state.avatar.name);
        syncAvatarVoiceProfile(found);
      }
    });
  }

  async function initRemotionConsole() {
    if (!state.initialized) {
      state.initialized = true;
      bindEvents();
    }
    try {
      const [presetData, voicesData, avatarsData] = await Promise.all([
        fetchJson("/api/remotion-console/presets"),
        fetchJson("/api/voices").catch(() => []),
        fetchJson("/api/avatars").catch(() => []),
      ]);
      state.presets = presetData.style_presets || [];
      state.sampleProject = presetData.sample_project || null;
      state.voices = Array.isArray(voicesData)
        ? voicesData
        : (Array.isArray(voicesData?.voices) ? voicesData.voices : []);
      state.avatars = Array.isArray(avatarsData)
        ? avatarsData
        : (Array.isArray(avatarsData?.avatars) ? avatarsData.avatars : []);

      renderStylePresets();
      renderVoicesSelect();
      renderAvatarsPicker();
      syncStyleInputs();

      if (!state.scenes.length && state.sampleProject) {
        await loadSampleMilitaryProject();
      }
      await refreshRenderHistory(true);
    } catch (e) {
      setStatus(`初始化 Remotion 控制台失敗：${e.message}`, "err");
    }
  }

  window.initRemotionConsole = initRemotionConsole;
})();
