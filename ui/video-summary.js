const byId = id => document.getElementById(id);
const base = '/api/video-summary';
let project = new URL(location.href).searchParams.get('project');
let draft;
let pollTimer;
let busy = false;
let previewTab = 'clip';
let previewMobile360 = false;
let previewActiveStep = 0;
let previewSceneIndex = 0;
let avatarRows = [];
let justGenerated = false;
const BULLET_MAX_CHARS = 14;

function countCjkUnits(text) {
  let units = 0;
  for (const ch of String(text || '')) {
    const code = ch.charCodeAt(0);
    if (code > 0x2e7f) units += 1;
    else if (/\s/.test(ch)) units += 0.35;
    else units += 0.55;
  }
  return Math.round(units * 10) / 10;
}

function trimBulletCjk(text, maxUnits = BULLET_MAX_CHARS) {
  const clean = String(text || '').replace(/\s+/g, ' ').trim();
  if (!clean || countCjkUnits(clean) <= maxUnits) return clean;
  let out = '';
  let acc = 0;
  for (const ch of clean) {
    const code = ch.charCodeAt(0);
    const w = code > 0x2e7f ? 1 : /\s/.test(ch) ? 0.35 : 0.55;
    if (acc + w > maxUnits) break;
    out += ch;
    acc += w;
  }
  return out.replace(/[，、。；：,:;.\-\s]+$/, '');
}

function renderDurationDriftBadge(el, actualMinutes, targetMinutes, sourceLabel) {
  if (!el) return;
  if (!Number.isFinite(actualMinutes) || actualMinutes <= 0) {
    el.hidden = true;
    return;
  }
  const roundedActual = Math.max(1, Math.round(actualMinutes));
  const templateRef = Number(targetMinutes) > 0 ? Number(targetMinutes) : 5;
  const driftFromTemplate = Math.abs(actualMinutes - 5);
  const driftFromTarget = Math.abs(actualMinutes - templateRef);
  if (driftFromTemplate >= 1.5 || driftFromTarget >= 1.5) {
    el.hidden = false;
    el.className = 'duration-drift-badge';
    el.textContent = `⚠️ ${sourceLabel} ${actualMinutes.toFixed(1)} min — drifts from "5分鐘瞭解:" / target ${templateRef} min. Auto-sync title prefix to "${roundedActual}分鐘瞭解:" before publishing.`;
  } else {
    el.hidden = false;
    el.className = 'duration-drift-badge ok';
    el.textContent = `✅ ${sourceLabel} ${actualMinutes.toFixed(1)} min — matches "5分鐘瞭解:" template.`;
  }
}

async function request(url, options) {
  const response = await fetch(url, options);
  const data = await response.json();
  if (!response.ok) throw new Error(typeof data.detail === 'string' ? data.detail : JSON.stringify(data.detail));
  return data;
}

function status(message) {
  byId('status').textContent = message;
}
function setBusy(active) {
  busy = active;
  if (byId('render')) byId('render').disabled = active;
  if (byId('gen-ag-prompt')) byId('gen-ag-prompt').disabled = active;
}
function appendOptions(select, rows) {
  for (const [id, label] of rows) select.add(new Option(label, id));
}
function esc(text) {
  return String(text || '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
}
function fmtTime(sec) {
  const s = Math.max(0, Math.round(Number(sec) || 0));
  const m = Math.floor(s / 60);
  const r = s % 60;
  return String(m).padStart(2, '0') + ':' + String(r).padStart(2, '0');
}
function renderScriptReview() {
  const section = byId('script-review');
  const list = byId('script-list');
  const meta = byId('script-meta');
  if (!section || !list || !draft?.scenes?.length) {
    if (section) section.hidden = true;
    return;
  }
  const kindLabels = Object.fromEntries(kinds);
  const totalWords = draft.scenes.reduce((sum, sc) => sum + (sc.narration || '').trim().length, 0);
  const estMin = Math.max(0.5, totalWords / 240);
  meta.textContent = `${draft.scenes.length} scenes · ~${estMin.toFixed(1)} min estimated narration · Review or edit below before creating the video`;
  renderDurationDriftBadge(
    byId('script-duration-sync'),
    estMin,
    Number(byId('minutes')?.value) || 5,
    'Estimated script',
  );
  list.innerHTML = draft.scenes.map((sc, i) => {
    const keys = (sc.steps || []).filter(Boolean);
    const keyHtml = keys.length
      ? `<div class="script-keys">${keys.map(k => `<span class="script-key-pill">• ${esc(k)}</span>`).join('')}</div>`
      : '';
    const narration = (sc.narration || '').trim();
    const bodyText = narration
      ? esc(narration)
      : (sc.kind === 'interview'
          ? '<em style="color:#94a3b8">(Original interview clip audio — no voiceover narration)</em>'
          : '<em style="color:#94a3b8">(No narration text)</em>');
    return `<div class="script-item">
      <div class="script-item-head">
        <span class="script-item-title">Scene ${i + 1}: ${esc(sc.title || 'Untitled')}</span>
        <span class="script-time">${esc(kindLabels[sc.kind] || sc.kind)} · ${fmtTime(sc.start)} – ${fmtTime(sc.end)}</span>
      </div>
      ${keyHtml}
      <p class="script-narration">${bodyText}</p>
    </div>`;
  }).join('');
  section.hidden = false;
}

const FRAMEWORKS = {
  editorial_split: {
    bg: 'radial-gradient(circle at 18% 20%, #1d1638 0%, #0d111a 52%, #080b12 100%)',
    bar: 'linear-gradient(90deg, #7C5CFF 0%, #76B900 55%, #FFD044 100%)',
    titleColor: '#FFFFFF',
    cardBg: 'rgba(20, 26, 40, 0.88)',
    cardColor: '#EEF2F8',
    cardBorder: 'none',
    accents: ['#FFD044', '#76B900', '#A78BFA'],
    badgeBg: 'rgba(118, 185, 0, 0.18)',
    badgeColor: '#B8F255',
    chipBg: 'linear-gradient(135deg, #7C5CFF, #5B3FD6)',
    frameBorder: '2px solid rgba(124, 92, 255, 0.8)',
    creditColor: '#A5B4CF',
    layout: 'split',
  },
  broadcast_studio: {
    bg: 'linear-gradient(135deg, #09111F 0%, #0F1E36 52%, #08101D 100%)',
    bar: 'linear-gradient(90deg, #0EA5E9 0%, #38BDF8 55%, #F59E0B 100%)',
    titleColor: '#FFFFFF',
    cardBg: 'rgba(15, 23, 42, 0.84)',
    cardColor: '#E2E8F0',
    cardBorder: 'none',
    accents: ['#38BDF8', '#F59E0B', '#A78BFA'],
    badgeBg: 'rgba(56, 189, 248, 0.16)',
    badgeColor: '#7DD3FC',
    chipBg: 'linear-gradient(135deg, #0284C7, #0369A1)',
    frameBorder: '2px solid rgba(56, 189, 248, 0.8)',
    creditColor: '#94A3B8',
    layout: 'reverse',
  },
  cinema_lower_deck: {
    bg: 'radial-gradient(circle at 50% 18%, #1B1D2A 0%, #0D1017 58%, #07090E 100%)',
    bar: 'linear-gradient(90deg, #7C5CFF 0%, #76B900 55%, #FFD044 100%)',
    titleColor: '#FFFFFF',
    cardBg: 'rgba(20, 26, 40, 0.88)',
    cardColor: '#EEF2F8',
    cardBorder: 'none',
    accents: ['#FFD044', '#76B900', '#A78BFA'],
    badgeBg: 'rgba(255, 208, 68, 0.16)',
    badgeColor: '#FFD044',
    chipBg: '#334155',
    frameBorder: '2px solid rgba(255, 208, 68, 0.72)',
    creditColor: '#A5B4CF',
    layout: 'deck',
  },
  paper_editorial: {
    bg: 'radial-gradient(circle at 20% 15%, #FFFDF8 0%, #F4EFE6 60%, #EAE2D3 100%)',
    bar: 'linear-gradient(90deg, #D97706 0%, #DC2626 55%, #1E293B 100%)',
    titleColor: '#0F172A',
    cardBg: 'rgba(255, 255, 255, 0.94)',
    cardColor: '#1E293B',
    cardBorder: '1px solid rgba(15, 23, 42, 0.12)',
    accents: ['#D97706', '#DC2626', '#2563EB'],
    badgeBg: 'rgba(217, 119, 6, 0.14)',
    badgeColor: '#B45309',
    chipBg: '#1E293B',
    frameBorder: '2px solid rgba(30, 41, 59, 0.25)',
    creditColor: '#475569',
    layout: 'reverse',
  },
};

function sampleScene() {
  if (draft?.scenes?.length) {
    previewSceneIndex = Math.max(0, Math.min(previewSceneIndex, draft.scenes.length - 1));
    const sc = draft.scenes[previewSceneIndex];
    const steps = (sc.steps || []).filter(Boolean);
    return {
      title: sc.title || '核心重點摘要',
      steps: steps.length
        ? steps.slice(0, 3)
        : [trimBulletCjk(sc.narration || '關鍵重點精簡呈現', BULLET_MAX_CHARS)],
      chapterNum: sc.chapterNum || `${String(previewSceneIndex + 1).padStart(2, '0')}/${String(draft.scenes.length).padStart(2, '0')}`,
      caption: (sc.narration || '這裡會顯示拉高至 8.9% 安全區的同步大字幕。').slice(0, 26),
      kind: sc.kind || 'clip',
    };
  }
  return {
    title: 'AI 挖出全球加密數學漏洞',
    steps: [
      '密碼學底層驚現數學漏洞',
      '主動通報 NSA 聯手防禦',
      '加速升級新世代加密標準',
    ],
    chapterNum: '01/07',
    caption: '這裡會顯示拉高至底邊 8.9% 的同步大字幕。',
    kind: 'clip',
  };
}

function accentBadgeTextColor(accent) {
  const low = String(accent || '').toLowerCase();
  if (['#ffd044', '#facc15', '#76b900', '#38bdf8', '#f59e0b'].includes(low)) return '#0B0F17';
  return '#FFFFFF';
}

function syncPreviewScale() {
  const stage = byId('style-preview');
  const canvas = stage?.querySelector('.pv-canvas');
  if (!stage || !canvas) return;
  const w = stage.clientWidth || 360;
  canvas.style.transform = `scale(${w / 1920})`;
}

const previewResizeObserver = typeof ResizeObserver === 'function'
  ? new ResizeObserver(() => syncPreviewScale())
  : null;

function renderPreview() {
  const stage = byId('style-preview');
  const viewport = byId('preview-viewport');
  if (!stage) return;
  if (previewResizeObserver) previewResizeObserver.observe(stage);
  if (viewport) viewport.classList.toggle('mobile-360', previewMobile360);
  const mobileBtn = byId('pv-mobile-toggle');
  if (mobileBtn) {
    mobileBtn.classList.toggle('active', previewMobile360);
    mobileBtn.setAttribute('aria-pressed', previewMobile360 ? 'true' : 'false');
    mobileBtn.textContent = previewMobile360 ? '🖥️ Exit 360px' : '📱 360px Mobile';
  }

  const fwId = byId('framework').value || 'editorial_split';
  const fw = FRAMEWORKS[fwId] || FRAMEWORKS.editorial_split;
  const scene = sampleScene();
  const presenterOn = byId('presenter_enabled').checked;
  const presenterSec = Math.max(1, Number(byId('presenter_seconds').value) || 10);
  const avatarOpt = byId('avatar').selectedOptions[0];
  const avatarLabel = avatarOpt && avatarOpt.value ? avatarOpt.textContent : 'Virtual Presenter';

  byId('pv-tab-clip').classList.toggle('active', previewTab === 'clip');
  byId('pv-tab-quote')?.classList.toggle('active', previewTab === 'quote');
  byId('pv-tab-presenter').classList.toggle('active', previewTab === 'presenter');
  byId('pv-tab-presenter').textContent = presenterOn
    ? `Opening Presenter (0–${presenterSec}s)`
    : 'Opening Presenter (Off)';

  const sceneNav = byId('pv-scene-nav');
  if (sceneNav) {
    sceneNav.hidden = !(draft?.scenes?.length > 1);
    if (!sceneNav.hidden) {
      byId('pv-scene-label').textContent = `Scene ${previewSceneIndex + 1}/${draft.scenes.length}`;
      byId('pv-scene-prev').disabled = previewSceneIndex <= 0;
      byId('pv-scene-next').disabled = previewSceneIndex >= draft.scenes.length - 1;
    }
  }

  const stepControls = byId('pv-step-controls');
  if (stepControls) {
    stepControls.style.visibility = previewTab === 'clip' ? 'visible' : 'hidden';
    const maxIdx = Math.max(0, scene.steps.length - 1);
    if (previewActiveStep > maxIdx) previewActiveStep = 0;
    for (const btn of stepControls.querySelectorAll('button[data-step]')) {
      const idx = Number(btn.dataset.step);
      btn.hidden = idx >= scene.steps.length;
      btn.classList.toggle('active', idx === previewActiveStep);
    }
  }

  const phoneTitleEl = byId('pv-phone-title');
  if (phoneTitleEl) {
    const targetMin = Number(byId('minutes')?.value) || 5;
    phoneTitleEl.textContent = `${Math.round(targetMin)}分鐘瞭解：${scene.title}`;
  }

  const scrubOverlay = `
    <div class="pv-yt-scrub">
      <span class="pv-yt-scrub-label">01:24 / 08:58</span>
      <span class="pv-yt-scrub-label">[ ⛶ ]</span>
      <div class="pv-yt-scrub-bar"><i></i></div>
    </div>`;

  const subtitleBar = (isQuote = false) => `
    <div style="position:absolute;left:48px;right:48px;bottom:96px;display:flex;justify-content:center;text-align:center;">
      <span style="background:rgba(8,11,18,0.94);border:2px solid rgba(255,255,255,0.22);border-radius:14px;padding:12px 28px;font-size:58px;font-weight:800;line-height:1.28;color:${isQuote ? '#FFF5C0' : '#FFFFFF'};text-shadow:0 2px 10px rgba(0,0,0,0.95);box-shadow:0 8px 28px rgba(0,0,0,0.55);max-width:100%;">
        ${esc(scene.caption)}
      </span>
    </div>`;

  let canvasInner = '';
  const isPaper = fwId === 'paper_editorial';
  const isBroadcast = fwId === 'broadcast_studio';
  const isDeck = fw.layout === 'deck';

  if (previewTab === 'presenter') {
    canvasInner = `
      <div style="position:absolute;inset:0;background:radial-gradient(circle at 50% 30%,#2d2357 0%,#0f172a 70%);display:flex;flex-direction:column;align-items:center;justify-content:center;gap:28px;">
        <div style="position:absolute;left:54px;top:44px;display:flex;flex-direction:column;gap:12px;max-width:1040px;">
          <span style="align-self:flex-start;background:linear-gradient(135deg,#7C5CFF,#5B3FD6);color:#fff;font-size:30px;font-weight:800;padding:8px 22px;border-radius:999px;">
            ${presenterOn ? `虛擬講者導讀 · FIRST ${presenterSec}s` : 'VIRTUAL PRESENTER DISABLED'}
          </span>
          <div style="background:rgba(11,15,23,.85);border-left:8px solid #FFD044;padding:16px 28px;border-radius:12px;color:#FFD044;font-weight:900;font-size:52px;line-height:1.2;">
            ${esc(scene.title)}
          </div>
        </div>
        <div style="width:260px;height:260px;border-radius:50%;background:linear-gradient(135deg,#7c5cff,#38bdf8);display:flex;align-items:center;justify-content:center;font-size:112px;box-shadow:0 24px 64px rgba(0,0,0,.55);">🎭</div>
        <div style="font-size:40px;font-weight:800;color:#e2e8f0;">${esc(avatarLabel)}</div>
        ${subtitleBar(false)}
      </div>`;
  } else if (previewTab === 'quote') {
    canvasInner = `
      <div style="position:absolute;inset:0;background:radial-gradient(circle at 50% 24%,#1E1B2E 0%,#0D111A 58%,#07090F 100%);">
        <div style="position:absolute;top:0;left:0;right:0;height:6px;background:linear-gradient(90deg,#DC2626 0%,#F59E0B 55%,#FACC15 100%);"></div>
        <div style="position:absolute;top:16px;left:44px;right:44px;height:56px;display:flex;align-items:center;justify-content:center;gap:14px;">
          <span style="background:#DC2626;color:#fff;font-weight:900;font-size:30px;padding:5px 18px;border-radius:999px;flex-shrink:0;">● ${esc(scene.chapterNum)}</span>
          <span style="font-size:38px;font-weight:900;color:#fff;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">${esc(scene.title)}</span>
        </div>
        <div style="position:absolute;top:80px;left:0;right:0;display:flex;justify-content:center;">
          <div style="width:86%;aspect-ratio:16/9;border-radius:16px;border:3px solid rgba(220,38,38,.85);background:linear-gradient(135deg,#1e293b,#090d16);box-shadow:0 24px 64px rgba(0,0,0,.7);position:relative;overflow:hidden;display:flex;align-items:center;justify-content:center;flex-direction:column;gap:14px;">
            <span style="font-size:44px;font-weight:900;color:#e2e8f0;background:rgba(15,23,42,.72);padding:12px 32px;border-radius:999px;border:2px solid rgba(255,255,255,.18);">86% Width Interview Frame</span>
            <span style="font-size:30px;color:#94a3b8;font-weight:700;">Tightened horizontal &amp; vertical margins</span>
            <div style="position:absolute;left:0;right:0;bottom:0;height:22%;background:linear-gradient(180deg,rgba(8,11,18,0),rgba(8,11,18,.68));"></div>
          </div>
        </div>
        ${subtitleBar(true)}
      </div>`;
  } else {
    const cardsHtml = scene.steps.slice(0, isDeck ? 2 : 3).map((step, i) => {
      const accent = fw.accents[i % fw.accents.length];
      const isActive = i === previewActiveStep;
      const bg = isPaper
        ? isActive ? '#FFFFFF' : 'rgba(255,255,255,0.88)'
        : isBroadcast
          ? isActive ? 'rgba(15,28,52,0.96)' : 'rgba(15,23,42,0.78)'
          : isActive ? 'rgba(26,34,52,0.96)' : 'rgba(20,26,40,0.82)';
      const border = isActive
        ? `2px solid ${accent}CC`
        : isPaper ? '1px solid rgba(15,23,42,0.08)' : '1px solid rgba(255,255,255,0.08)';
      const shadow = isActive
        ? isPaper ? `0 0 22px ${accent}3A, 0 10px 26px rgba(15,23,42,0.16)` : `0 0 24px ${accent}48, 0 12px 32px rgba(0,0,0,0.42)`
        : 'none';
      const colonIdx = step.indexOf('：');
      const lead = colonIdx > 0 ? step.slice(0, colonIdx) : '';
      const body = colonIdx > 0 ? step.slice(colonIdx + 1) : step;
      return `<div style="flex:${isDeck ? '1 1 0' : 'none'};min-width:0;display:flex;align-items:center;gap:16px;background:${bg};border:${border};border-left:8px solid ${accent};border-radius:14px;padding:${isDeck ? '18px 22px' : '20px 22px'};box-shadow:${shadow};opacity:${isActive ? 1 : 0.4};transform:scale(${isActive ? 1.02 : 0.985});transition:opacity .2s,transform .2s;">
        <div style="min-width:46px;height:46px;border-radius:50%;background:${isActive ? accent : `${accent}26`};color:${isActive ? accentBadgeTextColor(accent) : accent};font-weight:900;font-size:28px;display:flex;align-items:center;justify-content:center;flex-shrink:0;">${i + 1}</div>
        <div style="font-size:${isDeck ? 38 : 44}px;line-height:1.24;color:${isPaper ? '#0F172A' : '#F8FAFC'};font-weight:800;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;word-break:break-word;">
          ${lead ? `<span style="color:${accent};font-weight:900;">${esc(lead)}：</span>` : ''}${esc(body)}
        </div>
      </div>`;
    }).join('');

    const videoBox = `
      <div style="flex:${isDeck ? 'none' : '0 0 46%'};width:${isDeck ? '54%' : 'auto'};display:flex;flex-direction:column;">
        <div style="width:100%;aspect-ratio:16/9;border-radius:${isDeck ? 16 : 18}px;border:${isDeck ? '3px solid rgba(255,208,68,.72)' : fw.frameBorder.replace('2px', '3px')};background:linear-gradient(135deg,#1e293b,#0f172a);display:flex;flex-direction:column;align-items:center;justify-content:center;gap:12px;box-shadow:0 22px 60px rgba(0,0,0,.55);">
          <span style="font-size:32px;font-weight:800;color:#cbd5e1;background:rgba(15,23,42,.75);padding:10px 24px;border-radius:999px;border:1px solid rgba(255,255,255,.15);">720p Reference Frame</span>
          <span style="font-size:26px;color:#94a3b8;font-weight:700;">${isDeck ? '54% width · micro-labels dropped' : '46% width · micro-labels dropped'}</span>
        </div>
      </div>`;

    const textBox = `
      <div style="flex:1 1 52%;min-width:0;display:flex;flex-direction:column;gap:16px;width:${isDeck ? '100%' : 'auto'};">
        ${isDeck ? '' : `<div style="display:flex;gap:12px;align-items:center;">
          <span style="background:${fw.chipBg};color:#fff;font-size:30px;font-weight:800;padding:6px 18px;border-radius:999px;">${esc(scene.chapterNum)}</span>
          <span style="background:${fw.badgeBg};color:${fw.badgeColor};font-size:30px;font-weight:800;padding:5px 16px;border-radius:999px;">重點解析</span>
        </div>`}
        <div style="font-size:${isDeck ? 48 : 64}px;font-weight:900;line-height:1.16;color:${fw.titleColor};${isDeck ? 'text-align:center;' : ''}display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;">${esc(scene.title)}</div>
        <div style="display:flex;flex-direction:${isDeck ? 'row' : 'column'};gap:${isDeck ? 20 : 18}px;margin-top:6px;">${cardsHtml}</div>
      </div>`;

    canvasInner = `
      <div style="position:absolute;inset:0;background:${fw.bg};">
        <div style="position:absolute;top:0;left:0;right:0;height:6px;background:${fw.bar};"></div>
        <div style="position:absolute;top:${isDeck ? 28 : 30}px;left:${isDeck ? 56 : 48}px;right:${isDeck ? 56 : 48}px;bottom:${isDeck ? 206 : 212}px;display:flex;flex-direction:${isDeck ? 'column' : fw.layout === 'reverse' ? 'row-reverse' : 'row'};gap:${isDeck ? 16 : 40}px;align-items:center;justify-content:${isDeck ? 'space-between' : 'flex-start'};">
          ${isDeck ? videoBox + textBox : textBox + videoBox}
        </div>
        ${subtitleBar(false)}
      </div>`;
  }

  stage.innerHTML = `<div class="pv-canvas">${canvasInner}</div>
    <div style="position:absolute;left:0;right:0;bottom:0;height:3px;background:rgba(255,255,255,.14);pointer-events:none;">
      <i style="display:block;width:36%;height:100%;background:linear-gradient(90deg,#7c5cff,#76b900,#ffd044);"></i>
    </div>
    ${scrubOverlay}`;
  syncPreviewScale();

  const note = byId('preview-note');
  if (note) {
    const overBullets = scene.steps.filter(s => countCjkUnits(s) > BULLET_MAX_CHARS);
    if (previewTab === 'clip' && overBullets.length > 0) {
      note.className = 'hint pv-warning';
      note.textContent = `⚠️ ${overBullets.length} bullet(s) exceed ${BULLET_MAX_CHARS} CJK chars (${overBullets.map(s => `${countCjkUnits(s)}字`).join(', ')}). Trim to keywords for crisp 360px phone readability.`;
    } else {
      note.className = 'hint';
      note.textContent = previewMobile360
        ? '360px mobile preview active: check whether headline, active 44px bullet, and subtitle clear the red scrub bar & fullscreen icon.'
        : 'Preview renders at exact 1920×1080 proportions: 44px bullet cards (10–14 char cap, progressive focus), 86% dark quote clip, no micro-labels, and subtitle raised 8.9% (96px).';
    }
  }
}

function syncMusicUI() {
  const mode = byId('music_mode').value;
  byId('music-track-wrap').hidden = mode !== 'manual';
  byId('music-hint').textContent =
    mode === 'auto'
      ? 'Automatically picks a mood-matched ambient track from your workspace library.'
      : mode === 'manual'
        ? 'Uses the selected ambient track looped softly under narration.'
        : 'No background music will be added.';
}

function syncPresenterUI() {
  const on = byId('presenter_enabled').checked;
  byId('presenter_seconds').disabled = !on;
  renderPreview();
}

function selectFramework(fwId) {
  byId('framework').value = fwId;
  for (const btn of byId('framework-list').querySelectorAll('.fw-option')) {
    btn.classList.toggle('active', btn.dataset.fw === fwId);
  }
  renderPreview();
}

async function catalogs() {
  const results = await Promise.allSettled(['/api/avatars', '/api/voices', '/api/music/tracks'].map(url => request(url)));
  const [avatars, voices, music] = results.map(result => result.value);
  avatarRows = avatars?.avatars || [];
  appendOptions(byId('avatar'), avatarRows.map(a => [a.name, a.display_name || a.name]));
  appendOptions(byId('voice'), (voices || []).map(v => [v.name, v.display_name || v.name]));
  appendOptions(byId('music'), (music?.tracks || []).map(t => [t.id, t.name || t.id]));
  byId('avatar').addEventListener('change', () => {
    const selected = avatarRows.find(a => a.name === byId('avatar').value);
    byId('voice').options[0].textContent = selected?.voice_profile
      ? 'Use linked voice (' + selected.voice_profile + ')'
      : 'Use default voice';
    renderPreview();
  });
}

const kinds = [
  ['clip', 'Source clip + narration'],
  ['interview', 'Original interview audio'],
  ['photo', 'Source still'],
  ['diagram', 'Diagram'],
  ['presenter', 'Avatar presenter'],
];

function sceneEditor() {
  byId('scenes').replaceChildren();
  draft.scenes.forEach((scene, index) => {
    const card = document.createElement('article');
    const heading = document.createElement('h3');
    heading.textContent = 'Scene ' + (index + 1);
    card.append(heading);
    const grid = document.createElement('div');
    grid.className = 'scene-grid';
    card.append(grid);

    function field(key, label, type, options, container = grid) {
      const caption = document.createElement('label');
      caption.textContent = label;
      const input = document.createElement(type === 'select' || type === 'textarea' ? type : 'input');
      if (type === 'select') appendOptions(input, options);
      if (type === 'number') { input.type = 'number'; input.min = '0'; input.step = 'any'; }
      input.value = key === 'steps' ? (scene.steps || []).join('\n') : (scene[key] ?? '');
      input.oninput = () => {
        scene[key] = key === 'steps'
          ? input.value.split('\n').map(s => s.trim()).filter(Boolean)
          : type === 'number' ? input.valueAsNumber : input.value;
        renderScriptReview();
        if (index === 0) renderPreview();
      };
      caption.append(input);
      container.append(caption);
    }

    field('title', 'Title', 'text');
    field('kind', 'Media and audio', 'select', kinds);
    field('start', 'In (seconds)', 'number');
    field('end', 'Out (seconds)', 'number');
    field('framing', 'Frame fit', 'select', [['cover', 'Fill small frame'], ['contain', 'Fit whole image']]);
    field('credit', 'Source label', 'text');
    field('narration', 'Narration', 'textarea', null, card);
    field('steps', 'Key messages (10–14 Traditional Chinese chars max, keywords only, one per line)', 'textarea', null, card);

    const chipsWrap = document.createElement('div');
    chipsWrap.className = 'pv-bullet-chips';
    const stepsInput = card.querySelectorAll('textarea')[1];
    function renderBulletChips() {
      const lines = (scene.steps || []).filter(Boolean);
      chipsWrap.replaceChildren();
      let hasOver = false;
      lines.forEach((line, bi) => {
        const units = countCjkUnits(line);
        const over = units > BULLET_MAX_CHARS;
        if (over) hasOver = true;
        const chip = document.createElement('span');
        chip.className = 'pv-bullet-chip' + (over ? ' over' : '');
        chip.textContent = over
          ? `⚠️ #${bi + 1}: ${units}/${BULLET_MAX_CHARS}字`
          : `#${bi + 1}: ${units}/${BULLET_MAX_CHARS}字 ✓`;
        chipsWrap.append(chip);
      });
      if (hasOver) {
        const trimBtn = document.createElement('button');
        trimBtn.type = 'button';
        trimBtn.className = 'pv-bullet-trim-btn';
        trimBtn.textContent = `✂️ Trim >${BULLET_MAX_CHARS}字`;
        trimBtn.onclick = () => {
          scene.steps = (scene.steps || []).map(s => trimBulletCjk(s, BULLET_MAX_CHARS)).filter(Boolean);
          if (stepsInput) stepsInput.value = scene.steps.join('\n');
          renderBulletChips();
          renderScriptReview();
          if (index === previewSceneIndex) renderPreview();
        };
        chipsWrap.append(trimBtn);
      }
    }
    if (stepsInput) {
      const prevOnInput = stepsInput.oninput;
      stepsInput.oninput = () => {
        prevOnInput();
        renderBulletChips();
        if (index === previewSceneIndex) renderPreview();
      };
    }
    renderBulletChips();
    card.append(chipsWrap);

    const actions = document.createElement('div');
    actions.className = 'row';
    actions.style.marginTop = '8px';
    for (const [label, action, disabled] of [
      ['Preview source', () => { const player = byId('source'); player.currentTime = scene.start; player.play().catch(() => {}); }, false],
      ['Up', () => move(index, index - 1), index === 0],
      ['Down', () => move(index, index + 1), index === draft.scenes.length - 1],
      ['Duplicate', () => { draft.scenes.splice(index + 1, 0, structuredClone(scene)); sceneEditor(); }, false],
      ['Remove', () => { draft.scenes.splice(index, 1); sceneEditor(); }, draft.scenes.length === 1],
    ]) {
      const button = document.createElement('button');
      button.type = 'button';
      button.textContent = label;
      button.onclick = action;
      button.disabled = disabled;
      actions.append(button);
    }
    card.append(actions);
    byId('scenes').append(card);
  });
  renderScriptReview();
  renderPreview();
}

function move(index, to) {
  draft.scenes.splice(to, 0, draft.scenes.splice(index, 1)[0]);
  sceneEditor();
}

function applyDraftToControls(d) {
  byId('presenter_enabled').checked = Boolean(d.presenter_enabled);
  byId('presenter_seconds').value = d.presenter_seconds ?? 10;
  byId('avatar').value = d.avatar || '';
  byId('voice').value = d.voice || '';
  byId('speed').value = d.speed ?? 1;
  byId('music_mode').value = d.music_mode || (d.music ? 'manual' : 'auto');
  byId('music').value = d.music || '';
  byId('music_db').value = d.music_db ?? -27;
  byId('music_lowpass_hz').value = String(d.music_lowpass_hz ?? 2200);
  selectFramework(d.framework || 'editorial_split');
  byId('avatar').dispatchEvent(new Event('change'));
  syncMusicUI();
  syncPresenterUI();
}

function readControlsIntoDraft() {
  draft.presenter_enabled = byId('presenter_enabled').checked;
  draft.presenter_seconds = Number(byId('presenter_seconds').value) || 0;
  draft.avatar = byId('avatar').value;
  draft.voice = byId('voice').value;
  draft.speed = Number(byId('speed').value) || 1;
  draft.music_mode = byId('music_mode').value;
  draft.music = byId('music').value;
  draft.music_db = Number(byId('music_db').value);
  draft.music_lowpass_hz = Number(byId('music_lowpass_hz').value) || 0;
  draft.framework = byId('framework').value || 'editorial_split';
}

async function refresh() {
  try {
    const state = await request(base + '/' + project);
    const extraMusic = state.selected_music ? ` · Music: ${state.selected_music}` : '';
    status((state.detail || '') + extraMusic);
    setBusy(['processing', 'rendering'].includes(state.status));
    if (state.draft && !draft) {
      draft = state.draft;
      applyDraftToControls(draft);
      byId('source').src = base + '/' + project + '/media/source.mp4';
      byId('studio').hidden = false;
      sceneEditor();
      if (justGenerated) {
        justGenerated = false;
        byId('script-review')?.scrollIntoView({behavior: 'smooth', block: 'start'});
      }
    }
    if (state.status === 'complete') {
      const url = base + '/' + project + '/media/summary.mp4';
      const resultVideo = byId('result');
      resultVideo.src = url + '?t=' + Date.now();
      resultVideo.onloadedmetadata = () => {
        renderDurationDriftBadge(
          byId('output-duration-sync'),
          resultVideo.duration / 60,
          Number(byId('minutes')?.value) || 5,
          'Rendered video',
        );
      };
      if (state.rendered_duration_seconds) {
        renderDurationDriftBadge(
          byId('output-duration-sync'),
          Number(state.rendered_duration_seconds) / 60,
          Number(byId('minutes')?.value) || 5,
          'Rendered video',
        );
      }
      byId('download').href = url;
      byId('output').hidden = false;
    }
    if (busy) pollTimer = setTimeout(refresh, 2000);
  } catch (error) {
    setBusy(false);
    status(error.message);
  }
}

const FRAMEWORK_LABELS = {
  editorial_split: 'Editorial Split (Dark Studio — Key messages left, small video frame right)',
  broadcast_studio: 'Broadcast Studio (News Desk — Small video monitor left, key brief right)',
  cinema_lower_deck: 'Cinema Deck (Centered compact video top, key takeaway strip below)',
  paper_editorial: 'Paper Editorial (Light Vox — Matte video left, bold ink takeaways right)',
};

async function generateAntigravityPrompt() {
  const url = (byId('source_url')?.value || '').trim();
  const fileInput = byId('source_file');
  const file = fileInput?.files?.[0] || null;
  if (!url && !file) {
    status('Please enter a YouTube URL or choose a video file first.');
    return;
  }
  const presenterOn = byId('presenter_enabled').checked;
  const avatar = byId('avatar').value;
  if (presenterOn && !avatar) {
    status('Please select an avatar when Virtual Presenter is enabled.');
    return;
  }
  const data = new FormData();
  data.set('url', url);
  if (file) data.set('file', file);
  data.set('language', byId('language').value);
  data.set('minutes', byId('minutes').value || '10');
  data.set('presenter_enabled', presenterOn ? 'true' : 'false');
  data.set('presenter_seconds', byId('presenter_seconds').value || '10');
  data.set('avatar', avatar);
  data.set('voice', byId('voice').value);
  data.set('speed', byId('speed').value || '1');
  data.set('music_mode', byId('music_mode').value);
  data.set('music', byId('music').value);
  data.set('music_db', byId('music_db').value || '-27');
  data.set('music_lowpass_hz', byId('music_lowpass_hz').value || '2200');
  const fwId = byId('framework').value || 'editorial_split';
  data.set('framework', fwId);
  data.set('framework_label', FRAMEWORK_LABELS[fwId] || fwId);
  data.set('notes', (byId('ag_notes')?.value || '').trim());

  setBusy(true);
  status('Saving spec and generating Antigravity prompt…');
  try {
    const res = await request(base + '/antigravity-spec', {method: 'POST', body: data});
    byId('ag-spec-info').textContent = `Spec saved: ${res.spec_rel} — Copy and paste this prompt into Antigravity:`;
    byId('ag-prompt-output').value = res.prompt;
    byId('ag-prompt-wrap').hidden = false;
    byId('copy-ag-prompt').hidden = false;
    status('Antigravity prompt ready! Paste it into Antigravity to draft the script and produce the video.');
    byId('ag-prompt-wrap').scrollIntoView({behavior: 'smooth', block: 'nearest'});
  } catch (error) {
    status(error.message);
  } finally {
    setBusy(false);
  }
}

byId('import').onsubmit = event => {
  event.preventDefault();
  generateAntigravityPrompt();
};
byId('gen-ag-prompt').onclick = generateAntigravityPrompt;
byId('copy-ag-prompt').onclick = async () => {
  const txt = byId('ag-prompt-output')?.value || '';
  if (!txt) return;
  try {
    await navigator.clipboard.writeText(txt);
    status('Antigravity prompt copied to clipboard!');
  } catch {
    byId('ag-prompt-output').select();
    status('Press Ctrl+C to copy the selected prompt.');
  }
};

byId('add').onclick = () => {
  draft.scenes.push({
    title: 'New scene',
    kind: 'clip',
    start: 0,
    end: 1,
    narration: '',
    credit: '',
    framing: 'cover',
    steps: [],
  });
  sceneEditor();
};

async function submit(render) {
  try {
    readControlsIntoDraft();
    await request(base + '/' + project + (render ? '/render' : '/draft'), {
      method: render ? 'POST' : 'PUT',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify(draft),
    });
    if (render) {
      byId('output').hidden = true;
      await refresh();
    } else {
      status('Draft saved');
    }
  } catch (error) {
    status(error.message);
  }
}

byId('save').onclick = () => submit(false);
byId('render').onclick = () => submit(true);
byId('copy-script').onclick = async () => {
  if (!draft?.scenes?.length) return;
  const text = draft.scenes.map((sc, i) => {
    const keys = (sc.steps || []).filter(Boolean).map(k => `  - ${k}`).join('\n');
    return `[Scene ${i + 1}] ${sc.title} (${fmtTime(sc.start)} - ${fmtTime(sc.end)})\n${keys ? keys + '\n' : ''}${sc.narration || ''}`;
  }).join('\n\n');
  try {
    await navigator.clipboard.writeText(text);
    status('Script copied to clipboard');
  } catch {
    status('Could not access clipboard');
  }
};
byId('jump-render').onclick = () => byId('customize')?.scrollIntoView({behavior: 'smooth', block: 'start'});
byId('presenter_enabled').addEventListener('change', syncPresenterUI);
byId('presenter_seconds').addEventListener('input', renderPreview);
byId('minutes')?.addEventListener('input', () => { renderScriptReview(); renderPreview(); });
byId('music_mode').addEventListener('change', syncMusicUI);
byId('pv-tab-clip').onclick = () => { previewTab = 'clip'; renderPreview(); };
byId('pv-tab-quote')?.addEventListener('click', () => { previewTab = 'quote'; renderPreview(); });
byId('pv-tab-presenter').onclick = () => { previewTab = 'presenter'; renderPreview(); };
byId('pv-mobile-toggle')?.addEventListener('click', () => {
  previewMobile360 = !previewMobile360;
  renderPreview();
});
byId('pv-scene-prev')?.addEventListener('click', () => {
  if (previewSceneIndex > 0) {
    previewSceneIndex -= 1;
    renderPreview();
  }
});
byId('pv-scene-next')?.addEventListener('click', () => {
  if (draft?.scenes?.length && previewSceneIndex < draft.scenes.length - 1) {
    previewSceneIndex += 1;
    renderPreview();
  }
});
for (const btn of byId('pv-step-controls')?.querySelectorAll('button[data-step]') || []) {
  btn.onclick = () => {
    previewActiveStep = Number(btn.dataset.step) || 0;
    renderPreview();
  };
}
for (const btn of byId('framework-list').querySelectorAll('.fw-option')) {
  btn.onclick = () => selectFramework(btn.dataset.fw);
}

syncMusicUI();
syncPresenterUI();
catalogs().then(() => {
  if (project) refresh();
  else renderPreview();
}).catch(error => status(error.message));
