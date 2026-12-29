/* Remotion Stage Studio 控制台 (Data Journalism + Dual-Host MV Commentary + Ambient Music) */
(function () {
  const state = {
    initialized: false,
    mode: "data", // "data" | "dual"
    presets: [],
    sampleProject: null,
    voices: [],
    avatars: [],
    musicTracks: [],
    musicCategories: {},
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
      bgmMode: "ambient_library",
      bgmTrack: "",
      bgmVolume: 0.14,
      bgmLowpassHz: 2200,
      duckRampFrames: 2,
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
    dualHost: {
      source_url: "https://www.youtube.com/watch?v=jFrJtmakn-M",
      title: "顏社《K21 Cypher：饒舌歌》全陣容導覽",
      subtitle: "嘻哈小曹 × Kelly 帶你看懂 12 位饒舌歌手一鏡到底接力",
      cta_headline: "這 12 段裡面，哪一位最讓你驚豔？",
      cta_subline: "歡迎在留言區告訴嘻哈小曹和 Kelly！",
      sections: [],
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

  function setStudioMode(mode) {
    state.mode = mode === "dual" ? "dual" : "data";
    const isDual = state.mode === "dual";

    $("rc-mode-data")?.classList.toggle("active", !isDual);
    $("rc-mode-dual")?.classList.toggle("active", isDual);

    if ($("rc-data-left-steps")) $("rc-data-left-steps").style.display = isDual ? "none" : "block";
    if ($("rc-data-voice-controls")) $("rc-data-voice-controls").style.display = isDual ? "none" : "block";
    if ($("rc-data-avatar-card")) $("rc-data-avatar-card").style.display = isDual ? "none" : "block";
    if ($("rc-data-storyboard-card")) $("rc-data-storyboard-card").style.display = isDual ? "none" : "block";

    if ($("rc-dual-left-steps")) $("rc-dual-left-steps").style.display = isDual ? "block" : "none";
    if ($("rc-dual-storyboard-card")) $("rc-dual-storyboard-card").style.display = isDual ? "block" : "none";

    if ($("rc-btn-render")) $("rc-btn-render").style.display = isDual ? "none" : "block";
    if ($("rc-btn-dual-render")) $("rc-btn-dual-render").style.display = isDual ? "block" : "none";
    if ($("rc-btn-dual-thumb")) $("rc-btn-dual-thumb").style.display = isDual ? "block" : "none";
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
    const buildOpts = (defaultName) => {
      if (!state.voices.length) {
        return `<option value="${escapeHtml(defaultName)}">${escapeHtml(defaultName)} (預設)</option>`;
      }
      return state.voices
        .map((v) => {
          const name = v.name || v.voice || "";
          const label = v.display_name || name;
          const selected = name === defaultName ? "selected" : "";
          return `<option value="${escapeHtml(name)}" ${selected}>${escapeHtml(label)}</option>`;
        })
        .join("");
    };

    if ($("rc-voice-select")) $("rc-voice-select").innerHTML = buildOpts("voai_于廷");
    if ($("rc-ha-voice")) $("rc-ha-voice").innerHTML = buildOpts("voai_明達");
    if ($("rc-hb-voice")) $("rc-hb-voice").innerHTML = buildOpts("voai_若帆");
  }

  function renderMusicTrackSelect(preferredTrack = "") {
    const sel = $("rc-bgm-track");
    if (!sel) return;
    if (!state.musicTracks.length) {
      sel.innerHTML = `<option value="">尚未找到環境配樂（點擊右側「生成本地 Ambient」）</option>`;
      return;
    }
    const grouped = {};
    state.musicTracks
      .filter((t) => {
        const fn = String(t?.filename || t?.id || "").toLowerCase();
        const cat = String(t?.category || "").toLowerCase();
        return !fn.includes("tech_futuristic") && cat !== "tech_futuristic";
      })
      .forEach((t) => {
        const cat = t.category || "custom";
        if (!grouped[cat]) grouped[cat] = [];
        grouped[cat].push(t);
      });
    const prev = preferredTrack || sel.value || state.audio.bgmTrack;
    let html = `<option value="">-- 使用系統預設配樂 --</option>`;
    Object.keys(grouped)
      .sort()
      .forEach((cat) => {
        const catLabel = state.musicCategories?.[cat]?.label || cat.toUpperCase();
        html += `<optgroup label="${escapeHtml(catLabel)}">`;
        grouped[cat].forEach((t) => {
          const val = t.filename || t.id;
          const selAttr = val === prev ? "selected" : "";
          html += `<option value="${escapeHtml(val)}" ${selAttr}>${escapeHtml(t.name || val)} (${t.size_mb || "?"} MB)</option>`;
        });
        html += `</optgroup>`;
      });
    sel.innerHTML = html;
    if (prev) sel.value = prev;
  }

  function syncBgmModeUi() {
    const mode = $("rc-bgm-mode")?.value || "ambient_library";
    state.audio.bgmMode = mode;
    if ($("rc-mv-bgm-row")) {
      $("rc-mv-bgm-row").style.display = mode === "mv_instrumental" ? "grid" : "none";
    }
  }

  function renderDualHostAvatarSelects() {
    const buildAvOpts = (defaultName) => {
      if (!state.avatars.length) {
        return `<option value="${escapeHtml(defaultName)}">${escapeHtml(defaultName)}</option>`;
      }
      return state.avatars
        .map((a) => {
          const sel = a.name === defaultName ? "selected" : "";
          return `<option value="${escapeHtml(a.name)}" ${sel}>${escapeHtml(a.display_name || a.name)} (${escapeHtml(a.name)})</option>`;
        })
        .join("");
    };
    if ($("rc-ha-avatar")) $("rc-ha-avatar").innerHTML = buildAvOpts("nerd_tsao");
    if ($("rc-hb-avatar")) $("rc-hb-avatar").innerHTML = buildAvOpts("colllege_girl");
  }

  function renderAvatarsPicker() {
    renderDualHostAvatarSelects();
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
      setStatus(`已自動連動虛擬講者「${avatarObj.display_name || avatarObj.name}」的綁定聲音：${match.textContent}`, "ok");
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
          <div style="font-size:13px;color:#94a3b8;">在左側輸入主題並點擊「✨ 使用 Gemini 4 Neon 生成腳本」，或點擊上方「📊 載入範例：全球軍費真相」。</div>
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
            if (field === "narration") state.voiceDirty = true;
            if (field === "accentColor") card.style.borderLeftColor = input.value;
          }
        });
      });

      card.querySelectorAll("[data-action]").forEach((btn) => {
        btn.addEventListener("click", () => {
          const act = btn.getAttribute("data-action");
          if (act === "up" && idx > 0) {
            [state.scenes[idx - 1], state.scenes[idx]] = [state.scenes[idx], state.scenes[idx - 1]];
            renderScenesEditor();
          } else if (act === "down" && idx < state.scenes.length - 1) {
            [state.scenes[idx + 1], state.scenes[idx]] = [state.scenes[idx], state.scenes[idx + 1]];
            renderScenesEditor();
          } else if (act === "delete") {
            state.scenes.splice(idx, 1);
            renderScenesEditor();
          }
        });
      });
    });
  }

  function renderDualSectionsEditor() {
    const container = $("rc-dual-sections-list");
    const countBadge = $("rc-dual-section-count");
    const secs = state.dualHost.sections || [];
    if (countBadge) countBadge.textContent = `${secs.length} 個段落`;
    if (!container) return;

    if (!secs.length) {
      container.innerHTML = `
        <div class="rc-empty-scenes">
          <div style="font-size:28px;margin-bottom:8px;">🎤</div>
          <div style="font-weight:700;color:#e2e8f0;margin-bottom:4px;">尚未載入雙人導覽段落</div>
          <div style="font-size:13px;color:#94a3b8;">點擊上方「🎵 載入範例：顏社 K21 Cypher」載入完整 14 段原片時間軸與 30 句對談腳本。</div>
        </div>
      `;
      return;
    }

    const hostAName = $("rc-ha-name")?.value || "嘻哈小曹";
    const hostBName = $("rc-hb-name")?.value || "Kelly";

    container.innerHTML = secs
      .map((sec, sIdx) => {
        const isMv = sec.kind === "mv_and_commentary";
        const accent = sec.artist?.accent || "#F59E0B";
        const mvTimingHtml = isMv
          ? `
            <div class="rc-scene-meta-row">
              <label>原片起點 (秒)
                <input type="number" step="0.1" min="0" data-sfield="clip_start_sec" value="${sec.clip_start_sec ?? 0}" />
              </label>
              <label>原片長度 (秒)
                <input type="number" step="0.1" min="1" data-sfield="clip_dur_sec" value="${sec.clip_dur_sec ?? 6}" />
              </label>
              <label>人物定格秒數 (Photo)
                <input type="number" step="0.1" min="0" data-sfield="photo_sec" value="${sec.photo_sec ?? ""}" placeholder="無" />
              </label>
              <label>卡片色調
                <input type="color" data-afield="accent" value="${escapeHtml(accent)}" />
              </label>
            </div>
            ${
              sec.artist
                ? `<div class="rc-scene-callout-grid" style="margin-bottom:8px;">
                    <label>歌手名稱 <input type="text" data-afield="nameZh" value="${escapeHtml(sec.artist.nameZh || "")}" /></label>
                    <label>英文 / 稱號 <input type="text" data-afield="nameEn" value="${escapeHtml(sec.artist.nameEn || "")}" /></label>
                    <label>角色亮點標籤 <input type="text" data-afield="role" value="${escapeHtml(sec.artist.role || "")}" /></label>
                    <label>標籤 Badges (逗號分隔) <input type="text" data-afield="badges" value="${escapeHtml((sec.artist.badges || []).join(", "))}" /></label>
                  </div>`
                : ""
            }
          `
          : "";

        const turnsHtml = (sec.turns || [])
          .map(
            (t, tIdx) => `
              <div class="rc-turn-row" data-tidx="${tIdx}">
                <select data-tfield="speaker">
                  <option value="tsao" ${t.speaker === "tsao" ? "selected" : ""}>${escapeHtml(hostAName)}</option>
                  <option value="girl" ${t.speaker === "girl" ? "selected" : ""}>${escapeHtml(hostBName)}</option>
                </select>
                <textarea rows="2" data-tfield="text">${escapeHtml(t.text || "")}</textarea>
                <button type="button" class="btn-sec rc-mini-btn btn-danger" data-taction="del-turn" title="刪除此句">✕</button>
              </div>
            `
          )
          .join("");

        return `
          <div class="rc-scene-card" data-dsec-idx="${sIdx}" style="border-left:4px solid ${escapeHtml(accent)}">
            <div class="rc-scene-head">
              <div class="rc-scene-head-left">
                <span class="rc-scene-num">#${sIdx + 1}</span>
                <input type="text" class="rc-scene-title-input" data-sfield="label" value="${escapeHtml(sec.label || sec.id)}" />
              </div>
              <div class="rc-scene-actions">
                <button type="button" class="btn-sec rc-mini-btn" data-saction="add-turn" title="新增對話">+ 對話</button>
                <button type="button" class="btn-sec rc-mini-btn" data-saction="up">↑</button>
                <button type="button" class="btn-sec rc-mini-btn" data-saction="down">↓</button>
                <button type="button" class="btn-sec rc-mini-btn btn-danger" data-saction="delete">✕</button>
              </div>
            </div>
            ${mvTimingHtml}
            ${turnsHtml}
          </div>
        `;
      })
      .join("");

    container.querySelectorAll(".rc-scene-card").forEach((card) => {
      const sIdx = Number(card.getAttribute("data-dsec-idx"));
      const sec = state.dualHost.sections[sIdx];
      if (!sec) return;

      card.querySelectorAll("[data-sfield]").forEach((el) => {
        el.addEventListener("input", () => {
          const f = el.getAttribute("data-sfield");
          if (f === "label") sec.label = el.value;
          else if (f === "photo_sec") sec.photo_sec = el.value === "" ? null : Number(el.value);
          else sec[f] = Number(el.value);
        });
      });

      card.querySelectorAll("[data-afield]").forEach((el) => {
        el.addEventListener("input", () => {
          if (!sec.artist) return;
          const f = el.getAttribute("data-afield");
          if (f === "badges") {
            sec.artist.badges = el.value.split(",").map((x) => x.trim()).filter(Boolean);
          } else {
            sec.artist[f] = el.value;
            if (f === "accent") card.style.borderLeftColor = el.value;
          }
        });
      });

      card.querySelectorAll(".rc-turn-row").forEach((row) => {
        const tIdx = Number(row.getAttribute("data-tidx"));
        row.querySelectorAll("[data-tfield]").forEach((el) => {
          el.addEventListener("input", () => {
            sec.turns[tIdx][el.getAttribute("data-tfield")] = el.value;
          });
        });
        row.querySelector('[data-taction="del-turn"]')?.addEventListener("click", () => {
          sec.turns.splice(tIdx, 1);
          renderDualSectionsEditor();
        });
      });

      card.querySelectorAll("[data-saction]").forEach((btn) => {
        btn.addEventListener("click", () => {
          const act = btn.getAttribute("data-saction");
          if (act === "add-turn") {
            sec.turns = sec.turns || [];
            sec.turns.push({
              lineId: `custom_${Date.now()}`,
              speaker: sec.turns.length % 2 === 0 ? "girl" : "tsao",
              text: "新加入的對白內容...",
            });
            renderDualSectionsEditor();
          } else if (act === "up" && sIdx > 0) {
            [state.dualHost.sections[sIdx - 1], state.dualHost.sections[sIdx]] = [
              state.dualHost.sections[sIdx],
              state.dualHost.sections[sIdx - 1],
            ];
            renderDualSectionsEditor();
          } else if (act === "down" && sIdx < state.dualHost.sections.length - 1) {
            [state.dualHost.sections[sIdx + 1], state.dualHost.sections[sIdx]] = [
              state.dualHost.sections[sIdx],
              state.dualHost.sections[sIdx + 1],
            ];
            renderDualSectionsEditor();
          } else if (act === "delete") {
            state.dualHost.sections.splice(sIdx, 1);
            renderDualSectionsEditor();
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
      sel.innerHTML =
        `<option value="">選擇已渲染影片 (${list.length})</option>` +
        list.map((r) => `<option value="${escapeHtml(r.url)}">${escapeHtml(r.filename)} (${r.size_mb} MB)</option>`).join("");
      if (selectLatest && list.length > 0) {
        sel.value = list[0].url;
        updateVideoPreview(list[0].url, state.currentProjectId);
      }
    } catch {
      // ignore
    }
  }

  async function loadSampleMilitaryProject() {
    setStudioMode("data");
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
    setStatus("已載入「全球軍費真相」數據範例，可直接調整環境配樂、分鏡並渲染。", "ok");
  }

  async function loadSampleK21Project() {
    setStudioMode("dual");
    setStatus("正在載入「顏社 K21 Cypher」雙人導覽完整設定與所有旋鈕...", "info");
    try {
      const cfg = await fetchJson("/api/remotion-console/dual-host/sample-k21");
      state.dualHost = {
        source_url: cfg.source_url || "",
        title: cfg.title || "",
        subtitle: cfg.subtitle || "",
        cta_headline: cfg.cta_headline || "",
        cta_subline: cfg.cta_subline || "",
        sections: cfg.sections || [],
      };
      if ($("rc-dual-source-url")) $("rc-dual-source-url").value = state.dualHost.source_url;
      if ($("rc-dual-title")) $("rc-dual-title").value = state.dualHost.title;
      if ($("rc-dual-subtitle")) $("rc-dual-subtitle").value = state.dualHost.subtitle;
      if ($("rc-dual-cta-headline")) $("rc-dual-cta-headline").value = state.dualHost.cta_headline;
      if ($("rc-dual-cta-subline")) $("rc-dual-cta-subline").value = state.dualHost.cta_subline;

      const ha = cfg.host_a || {};
      const hb = cfg.host_b || {};
      if ($("rc-ha-name")) $("rc-ha-name").value = ha.name || "嘻哈小曹";
      if ($("rc-ha-subtitle")) $("rc-ha-subtitle").value = ha.subtitle || "";
      if ($("rc-ha-accent")) $("rc-ha-accent").value = ha.accent || "#F59E0B";
      if ($("rc-ha-avatar")) $("rc-ha-avatar").value = ha.avatar_name || "nerd_tsao";
      if ($("rc-ha-still-sec")) $("rc-ha-still-sec").value = ha.still_sec ?? "";
      if ($("rc-ha-voice")) $("rc-ha-voice").value = ha.voice_profile || "voai_明達";
      if ($("rc-ha-rate")) $("rc-ha-rate").value = String(ha.speech_rate || 1.08);
      if ($("rc-ha-rate-val")) $("rc-ha-rate-val").textContent = `${Number(ha.speech_rate || 1.08).toFixed(2)}x`;

      if ($("rc-hb-name")) $("rc-hb-name").value = hb.name || "Kelly";
      if ($("rc-hb-subtitle")) $("rc-hb-subtitle").value = hb.subtitle || "";
      if ($("rc-hb-accent")) $("rc-hb-accent").value = hb.accent || "#FB7185";
      if ($("rc-hb-avatar")) $("rc-hb-avatar").value = hb.avatar_name || "colllege_girl";
      if ($("rc-hb-still-sec")) $("rc-hb-still-sec").value = hb.still_sec ?? 3.5;
      if ($("rc-hb-voice")) $("rc-hb-voice").value = hb.voice_profile || "voai_若帆";
      if ($("rc-hb-rate")) $("rc-hb-rate").value = String(hb.speech_rate || 1.08);
      if ($("rc-hb-rate-val")) $("rc-hb-rate-val").textContent = `${Number(hb.speech_rate || 1.08).toFixed(2)}x`;

      const ls = cfg.lipsync || {};
      if ($("rc-dual-lipsync-scope")) $("rc-dual-lipsync-scope").value = ls.scope || "intro_outro";
      if ($("rc-dual-lipsync-engine")) $("rc-dual-lipsync-engine").value = ls.engine || "kling_pro";
      if ($("rc-dual-idle-mode")) $("rc-dual-idle-mode").value = ls.idle_mode || "still_photo";

      const ct = cfg.cuts || {};
      if ($("rc-dual-cut-mode")) $("rc-dual-cut-mode").value = ct.mode || "razor_hard";
      if ($("rc-dual-head-trim")) $("rc-dual-head-trim").value = String(ct.mv_head_trim_frames ?? 7);
      if ($("rc-dual-tail-trim")) $("rc-dual-tail-trim").value = String(ct.mv_tail_trim_frames ?? 9);
      if ($("rc-dual-comm-lead")) $("rc-dual-comm-lead").value = String(ct.commentary_lead_frames ?? 0);
      if ($("rc-dual-turn-gap")) $("rc-dual-turn-gap").value = String(ct.inter_turn_gap_frames ?? 3);
      if ($("rc-dual-mv-vol")) $("rc-dual-mv-vol").value = String(ct.mv_volume ?? 0.95);
      if ($("rc-dual-mv-vol-val")) $("rc-dual-mv-vol-val").textContent = `${Math.round((ct.mv_volume ?? 0.95) * 100)}%`;
      if ($("rc-dual-whoosh")) $("rc-dual-whoosh").checked = Boolean(ct.include_whoosh);

      const st = cfg.soundtrack || {};
      if ($("rc-bgm-mode")) $("rc-bgm-mode").value = st.bgm_mode || "ambient_library";
      if ($("rc-bgm-lowpass")) $("rc-bgm-lowpass").value = String(st.bgm_lowpass_hz ?? 2200);
      if ($("rc-bgm-volume")) $("rc-bgm-volume").value = String(st.bgm_volume ?? 0.14);
      if ($("rc-bgm-volume-val")) $("rc-bgm-volume-val").textContent = `${Math.round((st.bgm_volume ?? 0.14) * 100)}%`;
      if ($("rc-bgm-duck-ramp")) $("rc-bgm-duck-ramp").value = String(st.duck_ramp_frames ?? 2);
      if ($("rc-mv-bgm-start")) $("rc-mv-bgm-start").value = String(st.mv_bgm_start_sec ?? 22.0);
      if ($("rc-mv-bgm-dur")) $("rc-mv-bgm-dur").value = String(st.mv_bgm_dur_sec ?? 18.0);
      state.audio.bgmTrack = st.bgm_track || "";
      renderMusicTrackSelect(state.audio.bgmTrack);
      syncBgmModeUi();

      renderDualSectionsEditor();
      if (cfg.sample_video_url) {
        updateVideoPreview(cfg.sample_video_url, state.currentProjectId);
      }
      setStatus("已載入「顏社 K21 Cypher」雙人導覽完整範本！所有配樂、靜態定格、口型與硬切旋鈕皆可微調。", "ok");
    } catch (e) {
      setStatus(`載入 K21 範例失敗：${e.message}`, "err");
    }
  }

  async function previewSelectedMusicTrack() {
    const track = $("rc-bgm-track")?.value;
    const audio = $("rc-bgm-audio-preview");
    if (!track) return setStatus("請先選擇一首環境配樂曲目", "warn");
    if (!audio) return;
    audio.src = `/api/music/audio/${encodeURI(track)}?t=${Date.now()}`;
    audio.style.display = "block";
    audio.play().catch(() => {});
    setStatus(`正在試聽環境配樂：${track}`, "info");
  }

  async function generateLocalAmbientTracks() {
    const btn = $("rc-btn-gen-ambient");
    if (btn) btn.disabled = true;
    setStatus("正在使用 tools/generate_ambient_music.py 合成 5 首免費環境音軌...", "info");
    try {
      const data = await fetchJson("/api/remotion-console/generate-ambient", { method: "POST" });
      state.musicTracks = data.tracks || [];
      state.musicCategories = data.categories || state.musicCategories;
      const preferred = data.generated?.[0] || "ambient/Calm_Ambient_Pad.mp3";
      renderMusicTrackSelect(preferred);
      setStatus(`本地 Ambient 音軌已就緒（共 ${state.musicTracks.length} 首曲目可選）！`, "ok");
    } catch (e) {
      setStatus(`生成環境音軌失敗：${e.message}`, "err");
    } finally {
      if (btn) btn.disabled = false;
    }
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

  function previewVoiceBySelect(selectId) {
    const voiceName = $(selectId)?.value;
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
    setStatus("正在使用現有 TTS 引擎合成逐幕旁白並對齊環境配樂與字幕...", "info");
    try {
      const bgmMode = $("rc-bgm-mode")?.value || "ambient_library";
      const includeBgm = Boolean($("rc-include-bgm")?.checked) && bgmMode !== "none";
      const bgmTrack = $("rc-bgm-track")?.value || "";
      const bgmLowpass = Number($("rc-bgm-lowpass")?.value || 0);

      const res = await fetchJson("/api/remotion-console/generate-voice", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          scenes: state.scenes,
          voice_profile: $("rc-voice-select")?.value || "voai_于廷",
          speech_rate: Number($("rc-speech-rate")?.value || 1.05),
          include_bgm: includeBgm,
          bgm_volume: Number($("rc-bgm-volume")?.value || 0.14),
          bgm_track: bgmTrack || null,
          bgm_lowpass_hz: bgmLowpass,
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
    state.audio.bgmVolume = Number($("rc-bgm-volume")?.value || 0.14);

    const bgmMode = $("rc-bgm-mode")?.value || "ambient_library";
    const includeBgm = Boolean($("rc-include-bgm")?.checked) && bgmMode !== "none";
    const bgmTrack = $("rc-bgm-track")?.value || "";
    const bgmLowpass = Number($("rc-bgm-lowpass")?.value || 0);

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
            bgmSrc: includeBgm ? state.audio.bgmSrc : null,
            bgmTrack: includeBgm && bgmTrack ? bgmTrack : null,
            bgmLowpassHz: bgmLowpass,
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
      pollRenderJob(res.job_id, "rc-btn-render");
    } catch (e) {
      setStatus(`啟動渲染失敗：${e.message}`, "err");
      if (btn) btn.disabled = false;
    }
  }

  function collectDualHostPayload() {
    const haStillRaw = $("rc-ha-still-sec")?.value;
    const hbStillRaw = $("rc-hb-still-sec")?.value;
    return {
      source_url: ($("rc-dual-source-url")?.value || "").trim(),
      title: ($("rc-dual-title")?.value || "").trim(),
      subtitle: ($("rc-dual-subtitle")?.value || "").trim(),
      cta_headline: ($("rc-dual-cta-headline")?.value || "").trim(),
      cta_subline: ($("rc-dual-cta-subline")?.value || "").trim(),
      host_a: {
        name: ($("rc-ha-name")?.value || "嘻哈小曹").trim(),
        subtitle: ($("rc-ha-subtitle")?.value || "").trim(),
        accent: $("rc-ha-accent")?.value || "#F59E0B",
        avatar_name: $("rc-ha-avatar")?.value || "nerd_tsao",
        still_sec: haStillRaw !== "" && haStillRaw !== undefined ? Number(haStillRaw) : null,
        voice_profile: $("rc-ha-voice")?.value || "voai_明達",
        speech_rate: Number($("rc-ha-rate")?.value || 1.08),
      },
      host_b: {
        name: ($("rc-hb-name")?.value || "Kelly").trim(),
        subtitle: ($("rc-hb-subtitle")?.value || "").trim(),
        accent: $("rc-hb-accent")?.value || "#FB7185",
        avatar_name: $("rc-hb-avatar")?.value || "colllege_girl",
        still_sec: hbStillRaw !== "" && hbStillRaw !== undefined ? Number(hbStillRaw) : null,
        voice_profile: $("rc-hb-voice")?.value || "voai_若帆",
        speech_rate: Number($("rc-hb-rate")?.value || 1.08),
      },
      lipsync: {
        scope: $("rc-dual-lipsync-scope")?.value || "intro_outro",
        engine: $("rc-dual-lipsync-engine")?.value || "kling_pro",
        idle_mode: $("rc-dual-idle-mode")?.value || "still_photo",
      },
      cuts: {
        mode: $("rc-dual-cut-mode")?.value || "razor_hard",
        mv_head_trim_frames: Number($("rc-dual-head-trim")?.value || 7),
        mv_tail_trim_frames: Number($("rc-dual-tail-trim")?.value || 9),
        commentary_lead_frames: Number($("rc-dual-comm-lead")?.value || 0),
        inter_turn_gap_frames: Number($("rc-dual-turn-gap")?.value || 3),
        mv_volume: Number($("rc-dual-mv-vol")?.value || 0.95),
        include_whoosh: Boolean($("rc-dual-whoosh")?.checked),
      },
      soundtrack: {
        bgm_mode: $("rc-bgm-mode")?.value || "ambient_library",
        bgm_track: $("rc-bgm-track")?.value || "",
        bgm_volume: Number($("rc-bgm-volume")?.value || 0.14),
        bgm_lowpass_hz: Number($("rc-bgm-lowpass")?.value || 2200),
        duck_ramp_frames: Number($("rc-bgm-duck-ramp")?.value || 2),
        mv_bgm_start_sec: Number($("rc-mv-bgm-start")?.value || 22.0),
        mv_bgm_dur_sec: Number($("rc-mv-bgm-dur")?.value || 18.0),
      },
      sections: state.dualHost.sections || [],
    };
  }

  async function renderDualHostVideo() {
    if (!(state.dualHost.sections || []).length) {
      return setStatus("請先載入或新增雙人導覽分鏡段落", "warn");
    }
    const btn = $("rc-btn-dual-render");
    const bar = $("rc-render-progress-fill");
    const txt = $("rc-render-progress-text");
    if (btn) btn.disabled = true;
    if (bar) bar.style.width = "3%";
    if (txt) txt.textContent = "正在啟動雙人原片導覽與環境配樂渲染管線...";

    const payload = collectDualHostPayload();
    setStatus("已送出雙人原片導覽 1080p 渲染任務（含配樂混音、口型與硬切設定）...", "info");
    try {
      const res = await fetchJson("/api/remotion-console/dual-host/render", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      state.currentJobId = res.job_id;
      pollRenderJob(res.job_id, "rc-btn-dual-render");
    } catch (e) {
      setStatus(`啟動雙人導覽渲染失敗：${e.message}`, "err");
      if (btn) btn.disabled = false;
    }
  }

  function openAntigravityFromStageStudio() {
    if (typeof window.openAntigravityConfirmModalForRemotion !== "function") {
      return setStatus("找不到共用確認視窗模組 (openAntigravityConfirmModalForRemotion)", "err");
    }

    if (state.mode === "dual") {
      if (!(state.dualHost.sections || []).length) {
        return setStatus("請先載入或新增雙人導覽分鏡段落", "warn");
      }
      const payload = collectDualHostPayload();
      const ha = payload.host_a || {};
      const hb = payload.host_b || {};
      const ls = payload.lipsync || {};
      const ct = payload.cuts || {};
      const st = payload.soundtrack || {};
      const trackLabel = st.bgm_mode === "none" ? "無配樂" : (st.bgm_track || st.bgm_mode);
      const maskHtml = `
        <span style="display:inline-flex; align-items:center; gap:5px; background:rgba(139, 92, 246, 0.22); border:1px solid #8b5cf6; color:#ddd6fe; padding:3px 9px; border-radius:5px; font-size:12px; font-weight:800;">
          👄 選擇性對嘴 (${escapeHtml(ls.engine || "kling_pro")} / ${escapeHtml(ls.scope || "intro_outro")})
        </span>
        <div style="font-size:11px; color:#94a3b8; margin-top:3px; font-weight:500;">
          Idle: ${escapeHtml(ls.idle_mode || "still_photo")} · Host B 定格 ${hb.still_sec ?? "--"}s
        </div>`;

      window.openAntigravityConfirmModalForRemotion({
        mode: "remotion_dual_host",
        title: payload.title || "Dual-Host YouTube Footage Commentary",
        durationLabel: `共 ${payload.sections.length} 個段落（依原片 + TTS 對齊）`,
        voiceLabel: `${ha.name || "Host A"} (${ha.voice_profile || ""}) / ${hb.name || "Host B"} (${hb.voice_profile || ""})`,
        avatarLabel: `${ha.avatar_name || "nerd_tsao"} × ${hb.avatar_name || "colllege_girl"}`,
        placementLabel: `雙主持同框 + 原片切換 (1080p 30fps)`,
        maskHtml,
        languageLabel: "Traditional Chinese (繁體中文)",
        remotionStyleLabel: `Dual-Host MV Guide (${ct.mode || "razor_hard"})`,
        extraLabel: `配樂: ${trackLabel} (${Math.round((st.bgm_volume ?? 0.14) * 100)}%) · 原片 ${Math.round((ct.mv_volume ?? 0.95) * 100)}%`,
        spec: payload,
        onStatus: (msg, tone) => setStatus(msg, tone || "ok"),
      });
      return;
    }

    // Data Journalism mode
    if (!state.scenes.length) {
      return setStatus("請先生成或載入分鏡，再送往 Antigravity", "warn");
    }
    const bgmMode = $("rc-bgm-mode")?.value || "ambient_library";
    const includeBgm = Boolean($("rc-include-bgm")?.checked) && bgmMode !== "none";
    const bgmTrack = $("rc-bgm-track")?.value || "";
    const bgmLowpass = Number($("rc-bgm-lowpass")?.value || 0);
    const bgmVol = Number($("rc-bgm-volume")?.value || 0.14);
    const title = ($("rc-title")?.value || $("rc-topic")?.value || "Remotion 數據專題").trim();
    const topic = ($("rc-topic")?.value || title).trim();
    const voiceProfile = $("rc-voice-select")?.value || "voai_于廷";
    const avatarEnabled = Boolean($("rc-avatar-enabled")?.checked);

    const spec = {
      title,
      topic,
      duration_minutes: Number($("rc-duration")?.value || 3),
      language: $("rc-language")?.value || "Traditional Chinese",
      style_preset_id: state.selectedPresetId,
      style: state.style,
      scenes: state.scenes,
      voice_profile: voiceProfile,
      speech_rate: Number($("rc-speech-rate")?.value || 1.05),
      audio: {
        bgmMode,
        bgmTrack: includeBgm && bgmTrack ? bgmTrack : null,
        bgmLowpassHz: bgmLowpass,
        bgmVolume: bgmVol,
      },
      avatar: {
        ...state.avatar,
        enabled: avatarEnabled,
        placement: $("rc-avatar-placement")?.value || state.avatar.placement,
        shape: $("rc-avatar-shape")?.value || state.avatar.shape,
        sizePct: Number($("rc-avatar-size")?.value || state.avatar.sizePct || 22),
      },
    };

    window.openAntigravityConfirmModalForRemotion({
      mode: "remotion_data_journalism",
      title,
      durationLabel: `約 ${spec.duration_minutes} 分鐘 (${state.scenes.length} 個分鏡)`,
      voiceLabel: `${voiceProfile} (${spec.speech_rate.toFixed(2)}x)`,
      avatarLabel: avatarEnabled ? (state.avatar.display_name || state.avatar.name || "已啟用講者") : "未啟用講者 (純圖表)",
      placementLabel: avatarEnabled ? spec.avatar.placement : null,
      maskHtml: null,
      languageLabel: spec.language,
      remotionStyleLabel: state.style.referenceLabel || state.selectedPresetId,
      extraLabel: `環境配樂: ${spec.audio.bgmTrack || (includeBgm ? "預設配樂" : "無")} (${Math.round(bgmVol * 100)}%)`,
      spec,
      onStatus: (msg, tone) => setStatus(msg, tone || "ok"),
    });
  }

  async function generateDualHostThumbnail() {
    const btn = $("rc-btn-dual-thumb");
    if (btn) btn.disabled = true;
    setStatus("正在渲染 YouTube 嘻哈風格縮圖並整理原片出處與章節時間軸...", "info");
    try {
      const payload = collectDualHostPayload();
      const res = await fetchJson("/api/remotion-console/dual-host/thumbnail", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          source_url: payload.source_url,
          title: payload.title,
          host_a: payload.host_a,
          host_b: payload.host_b,
        }),
      });
      if ($("rc-dual-thumb-card")) $("rc-dual-thumb-card").style.display = "block";
      if ($("rc-dual-thumb-img") && res.thumbnail_png_url) {
        $("rc-dual-thumb-img").src = `${res.thumbnail_png_url}?t=${Date.now()}`;
      }
      if ($("rc-dual-thumb-dl") && res.thumbnail_jpg_url) {
        $("rc-dual-thumb-dl").href = res.thumbnail_jpg_url;
      }
      if ($("rc-dual-yt-title")) $("rc-dual-yt-title").value = res.youtube_title || "";
      if ($("rc-dual-yt-desc")) $("rc-dual-yt-desc").value = res.youtube_description || "";
      setStatus("YouTube 縮圖與含原片出處的章節文案已生成完成！", "ok");
    } catch (e) {
      setStatus(`縮圖生成失敗：${e.message}`, "err");
    } finally {
      if (btn) btn.disabled = false;
    }
  }

  function pollRenderJob(jobId, buttonId = "rc-btn-render") {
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
          if ($(buttonId)) $(buttonId).disabled = false;
          const finalUrl = j.mp4_url || j.project_video_url;
          updateVideoPreview(finalUrl, j.project_id);
          refreshRenderHistory(false).then(() => {
            const sel = $("rc-render-history-select");
            if (sel && finalUrl) sel.value = finalUrl;
          });
          if (typeof window.loadProjects === "function") window.loadProjects();
          if (j.project_id && typeof window.selectProject === "function") window.selectProject(j.project_id);
          setStatus(`1080p Remotion 影片渲染完成（${j.project_id}）！可直接預覽或點擊「上傳至 YouTube」。`, "ok");
        } else if (j.status === "failed") {
          clearInterval(state.pollTimer);
          state.pollTimer = null;
          if ($(buttonId)) $(buttonId).disabled = false;
          setStatus(`渲染失敗：${j.error || j.message}`, "err");
        }
      } catch (e) {
        clearInterval(state.pollTimer);
        state.pollTimer = null;
        if ($(buttonId)) $(buttonId).disabled = false;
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

  function addBlankDualSection() {
    const idx = (state.dualHost.sections || []).length + 1;
    state.dualHost.sections.push({
      id: `sec_${idx}_${Date.now()}`,
      kind: "mv_and_commentary",
      label: `新片段 #${idx}`,
      clip_start_sec: 0,
      clip_dur_sec: 6,
      photo_sec: 2,
      artist: {
        indexLabel: `${String(idx).padStart(2, "0")}`,
        nameZh: `新人物 ${idx}`,
        nameEn: "Artist",
        role: "焦點人物介紹",
        badges: ["重點亮點"],
        photoSrc: "",
        accent: "#F59E0B",
      },
      turns: [
        { lineId: `turn_${Date.now()}_a`, speaker: "girl", text: "這一段的畫面跟節奏好特別喔！" },
        { lineId: `turn_${Date.now()}_b`, speaker: "tsao", text: "沒錯，這裡的編曲跟歌詞細節很有意思。" },
      ],
    });
    renderDualSectionsEditor();
  }

  function bindEvents() {
    $("rc-mode-data")?.addEventListener("click", () => setStudioMode("data"));
    $("rc-mode-dual")?.addEventListener("click", () => {
      setStudioMode("dual");
      if (!(state.dualHost.sections || []).length) loadSampleK21Project();
    });

    $("rc-btn-load-sample")?.addEventListener("click", loadSampleMilitaryProject);
    $("rc-btn-load-k21")?.addEventListener("click", loadSampleK21Project);
    $("rc-btn-analyze-ref")?.addEventListener("click", analyzeReferenceUrl);
    $("rc-btn-gen-script")?.addEventListener("click", generateScriptWithGeminiNeon);

    $("rc-btn-preview-voice")?.addEventListener("click", () => previewVoiceBySelect("rc-voice-select"));
    $("rc-ha-preview-voice")?.addEventListener("click", () => previewVoiceBySelect("rc-ha-voice"));
    $("rc-hb-preview-voice")?.addEventListener("click", () => previewVoiceBySelect("rc-hb-voice"));

    $("rc-btn-preview-bgm")?.addEventListener("click", previewSelectedMusicTrack);
    $("rc-btn-gen-ambient")?.addEventListener("click", generateLocalAmbientTracks);
    $("rc-bgm-mode")?.addEventListener("change", syncBgmModeUi);
    $("rc-bgm-track")?.addEventListener("change", (e) => {
      state.audio.bgmTrack = e.target.value;
    });

    $("rc-btn-gen-voice")?.addEventListener("click", generateVoiceTrack);
    $("rc-btn-render")?.addEventListener("click", renderRemotionVideo);
    $("rc-btn-dual-render")?.addEventListener("click", renderDualHostVideo);
    $("rc-btn-create-antigravity")?.addEventListener("click", openAntigravityFromStageStudio);
    $("rc-btn-dual-thumb")?.addEventListener("click", generateDualHostThumbnail);
    $("rc-btn-yt-upload")?.addEventListener("click", openCreatorYouTubeUpload);
    $("rc-btn-yt-upload-top")?.addEventListener("click", openCreatorYouTubeUpload);
    $("rc-btn-add-scene")?.addEventListener("click", addBlankScene);
    $("rc-btn-add-dual-section")?.addEventListener("click", addBlankDualSection);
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
    $("rc-ha-rate")?.addEventListener("input", (e) => {
      if ($("rc-ha-rate-val")) $("rc-ha-rate-val").textContent = `${Number(e.target.value).toFixed(2)}x`;
    });
    $("rc-hb-rate")?.addEventListener("input", (e) => {
      if ($("rc-hb-rate-val")) $("rc-hb-rate-val").textContent = `${Number(e.target.value).toFixed(2)}x`;
    });
    $("rc-dual-mv-vol")?.addEventListener("input", (e) => {
      if ($("rc-dual-mv-vol-val")) $("rc-dual-mv-vol-val").textContent = `${Math.round(Number(e.target.value) * 100)}%`;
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
      const [presetData, voicesData, avatarsData, musicData] = await Promise.all([
        fetchJson("/api/remotion-console/presets"),
        fetchJson("/api/voices").catch(() => []),
        fetchJson("/api/avatars").catch(() => []),
        fetchJson("/api/remotion-console/music-tracks").catch(() => ({ tracks: [], categories: {} })),
      ]);
      state.presets = presetData.style_presets || [];
      state.sampleProject = presetData.sample_project || null;
      state.voices = Array.isArray(voicesData)
        ? voicesData
        : Array.isArray(voicesData?.voices) ? voicesData.voices : [];
      state.avatars = Array.isArray(avatarsData)
        ? avatarsData
        : Array.isArray(avatarsData?.avatars) ? avatarsData.avatars : [];
      state.musicTracks = musicData.tracks || [];
      state.musicCategories = musicData.categories || {};

      renderStylePresets();
      renderVoicesSelect();
      renderAvatarsPicker();
      renderMusicTrackSelect();
      syncStyleInputs();
      syncBgmModeUi();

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
