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
let voiceRows = [];
const voicePreviewCache = new Map();
let currentPreviewVoice = '';
let voicePreviewReqId = 0;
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
    el.textContent = `⚠️ ${sourceLabel} ${actualMinutes.toFixed(1)} min — drifts from target ${templateRef} min. Auto-sync description duration mentions to ${roundedActual} min before publishing (do not add "X分鐘瞭解:" prefix to title).`;
  } else {
    el.hidden = false;
    el.className = 'duration-drift-badge ok';
    el.textContent = `✅ ${sourceLabel} ${actualMinutes.toFixed(1)} min — matches target ${templateRef} min.`;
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
    barHeight: 6,
    titleColor: '#FFFFFF',
    titleShadow: '0 4px 20px rgba(0,0,0,0.45)',
    cardActiveBg: 'rgba(26, 34, 52, 0.96)',
    cardInactiveBg: 'rgba(20, 26, 40, 0.82)',
    cardColor: '#F8FAFC',
    cardActiveBorder: '',
    cardInactiveBorder: '1px solid rgba(255, 255, 255, 0.08)',
    cardActiveShadow: '',
    cardInactiveShadow: 'none',
    accents: ['#FFD044', '#76B900', '#A78BFA'],
    badgeBg: 'rgba(118, 185, 0, 0.16)',
    badgeColor: '#B8F255',
    badgeBorder: '1.5px solid rgba(118, 185, 0, 0.65)',
    chipBg: 'linear-gradient(135deg, #7C5CFF, #5B3FD6)',
    chipColor: '#FFFFFF',
    chipBorder: 'none',
    frameBorderColor: 'rgba(124, 92, 255, 0.78)',
    frameRadius: 18,
    frameShadow: '0 22px 60px rgba(0,0,0,0.65)',
    creditColor: '#CBD5E1',
    progressBar: 'linear-gradient(90deg, #7C5CFF 0%, #76B900 60%, #FFD044 100%)',
    layout: 'split',
    decor: 'none',
  },
  broadcast_studio: {
    bg: 'linear-gradient(135deg, #09111F 0%, #0F1E36 52%, #08101D 100%)',
    bar: 'linear-gradient(90deg, #0EA5E9 0%, #38BDF8 55%, #F59E0B 100%)',
    barHeight: 6,
    titleColor: '#FFFFFF',
    titleShadow: '0 4px 20px rgba(0,0,0,0.45)',
    cardActiveBg: 'rgba(15, 28, 52, 0.96)',
    cardInactiveBg: 'rgba(15, 23, 42, 0.78)',
    cardColor: '#F8FAFC',
    cardActiveBorder: '',
    cardInactiveBorder: '1px solid rgba(255, 255, 255, 0.08)',
    cardActiveShadow: '',
    cardInactiveShadow: 'none',
    accents: ['#38BDF8', '#F59E0B', '#A78BFA'],
    badgeBg: 'rgba(56, 189, 248, 0.16)',
    badgeColor: '#7DD3FC',
    badgeBorder: '1.5px solid rgba(56, 189, 248, 0.6)',
    chipBg: 'linear-gradient(135deg, #0284C7, #0369A1)',
    chipColor: '#FFFFFF',
    chipBorder: 'none',
    frameBorderColor: 'rgba(56, 189, 248, 0.78)',
    frameRadius: 18,
    frameShadow: '0 22px 60px rgba(0,0,0,0.65)',
    creditColor: '#CBD5E1',
    progressBar: 'linear-gradient(90deg, #7C5CFF 0%, #76B900 60%, #FFD044 100%)',
    layout: 'reverse',
    decor: 'none',
  },
  cinema_lower_deck: {
    bg: 'radial-gradient(circle at 50% 18%, #1B1D2A 0%, #0D1017 58%, #07090E 100%)',
    bar: 'linear-gradient(90deg, #7C5CFF 0%, #76B900 55%, #FFD044 100%)',
    barHeight: 6,
    titleColor: '#FFFFFF',
    titleShadow: '0 4px 20px rgba(0,0,0,0.45)',
    cardActiveBg: 'rgba(26, 34, 52, 0.96)',
    cardInactiveBg: 'rgba(20, 26, 40, 0.82)',
    cardColor: '#F8FAFC',
    cardActiveBorder: '',
    cardInactiveBorder: '1px solid rgba(255, 255, 255, 0.08)',
    cardActiveShadow: '',
    cardInactiveShadow: 'none',
    accents: ['#FFD044', '#76B900', '#A78BFA'],
    badgeBg: 'rgba(255, 208, 68, 0.16)',
    badgeColor: '#FFD044',
    badgeBorder: '1.5px solid rgba(255, 208, 68, 0.65)',
    chipBg: '#334155',
    chipColor: '#FFFFFF',
    chipBorder: 'none',
    frameBorderColor: 'rgba(255, 208, 68, 0.72)',
    frameRadius: 16,
    frameShadow: '0 22px 60px rgba(0,0,0,0.65)',
    creditColor: '#CBD5E1',
    progressBar: 'linear-gradient(90deg, #7C5CFF 0%, #76B900 60%, #FFD044 100%)',
    layout: 'deck',
    decor: 'none',
  },
  paper_editorial: {
    bg: 'radial-gradient(circle at 20% 15%, #FFFDF8 0%, #F4EFE6 60%, #EAE2D3 100%)',
    bar: 'linear-gradient(90deg, #D97706 0%, #DC2626 55%, #1E293B 100%)',
    barHeight: 6,
    titleColor: '#0F172A',
    titleShadow: 'none',
    cardActiveBg: '#FFFFFF',
    cardInactiveBg: 'rgba(255, 255, 255, 0.88)',
    cardColor: '#0F172A',
    cardActiveBorder: '',
    cardInactiveBorder: '1px solid rgba(15, 23, 42, 0.08)',
    cardActiveShadow: '',
    cardInactiveShadow: '0 3px 10px rgba(15, 23, 42, 0.05)',
    accents: ['#D97706', '#DC2626', '#2563EB'],
    badgeBg: 'rgba(217, 119, 6, 0.14)',
    badgeColor: '#B45309',
    badgeBorder: '2px solid rgba(217, 119, 6, 0.6)',
    chipBg: '#1E293B',
    chipColor: '#FFFFFF',
    chipBorder: 'none',
    frameBorderColor: 'rgba(30, 41, 59, 0.25)',
    frameRadius: 18,
    frameShadow: '0 18px 42px rgba(15,23,42,0.18)',
    creditColor: '#334155',
    progressBar: 'linear-gradient(90deg, #7C5CFF 0%, #76B900 60%, #FFD044 100%)',
    layout: 'reverse',
    decor: 'none',
  },
  mint_pop: {
    bg: 'radial-gradient(circle at 22% 18%, #9FE9E4 0%, #84DAD4 56%, #72CEC8 100%)',
    bar: 'linear-gradient(90deg, #F5E628 0%, #19E6E6 55%, #1B3168 100%)',
    barHeight: 6,
    titleColor: '#1B3168',
    titleShadow: '0 2px 0 rgba(255,255,255,0.55)',
    cardActiveBg: '#FFFFFF',
    cardInactiveBg: 'rgba(255,255,255,0.88)',
    cardColor: '#1B3168',
    cardActiveBorder: '2.5px solid #1B3168',
    cardInactiveBorder: '1.5px solid rgba(27,49,104,0.22)',
    cardActiveShadow: '6px 6px 0 rgba(27,49,104,0.18), 0 10px 24px rgba(27,49,104,0.14)',
    cardInactiveShadow: 'none',
    accents: ['#1B3168', '#00889C', '#B45309'],
    badgeBg: '#FFFFFF',
    badgeColor: '#1B3168',
    badgeBorder: '2px solid #1B3168',
    chipBg: '#F5E628',
    chipColor: '#1B3168',
    chipBorder: '2px solid #1B3168',
    frameBorderColor: '#1B3168',
    frameRadius: 20,
    frameShadow: '10px 10px 0 #F5E628, 0 20px 44px rgba(27,49,104,0.25)',
    creditColor: '#1B3168',
    progressBar: 'linear-gradient(90deg, #1B3168 0%, #00B8D4 55%, #F5E628 100%)',
    layout: 'split',
    decor: 'mint_pop',
  },
  sky_social: {
    bg: 'linear-gradient(135deg, #47A4F5 0%, #3893E9 55%, #2A81D8 100%)',
    bar: 'linear-gradient(90deg, #FFFFFF 0%, #F7E82B 50%, #FFFFFF 100%)',
    barHeight: 6,
    titleColor: '#FFFFFF',
    titleShadow: '0 3px 14px rgba(13,56,114,0.32)',
    cardActiveBg: '#FFFFFF',
    cardInactiveBg: 'rgba(255,255,255,0.88)',
    cardColor: '#0F172A',
    cardActiveBorder: '2.5px solid #FFFFFF',
    cardInactiveBorder: '1px solid rgba(255,255,255,0.55)',
    cardActiveShadow: '0 0 22px rgba(255,255,255,0.35), 0 12px 30px rgba(13,56,114,0.28)',
    cardInactiveShadow: 'none',
    accents: ['#1D6FD8', '#0284C7', '#D97706'],
    badgeBg: 'rgba(255,255,255,0.2)',
    badgeColor: '#FFFFFF',
    badgeBorder: '2px solid rgba(255,255,255,0.78)',
    chipBg: '#FFFFFF',
    chipColor: '#2B82D9',
    chipBorder: 'none',
    frameBorderColor: '#FFFFFF',
    frameRadius: 18,
    frameShadow: '0 22px 52px rgba(13,56,114,0.38)',
    creditColor: '#FFFFFF',
    progressBar: 'linear-gradient(90deg, #FFFFFF 0%, #F7E82B 60%, #93C5FD 100%)',
    layout: 'split',
    decor: 'sky_social',
  },
  gallery_red: {
    bg: '#F7F7F5',
    bar: '#EE4B3E',
    barHeight: 10,
    titleColor: '#1A1A1A',
    titleShadow: 'none',
    cardActiveBg: '#FFFFFF',
    cardInactiveBg: 'rgba(255,255,255,0.85)',
    cardColor: '#1A1A1A',
    cardActiveBorder: '2px solid #EE4B3E',
    cardInactiveBorder: '1px solid rgba(26,26,26,0.12)',
    cardActiveShadow: '0 10px 28px rgba(238,75,62,0.16), 0 4px 14px rgba(0,0,0,0.06)',
    cardInactiveShadow: 'none',
    accents: ['#EE4B3E', '#1A1A1A', '#D93829'],
    badgeBg: '#FFFFFF',
    badgeColor: '#EE4B3E',
    badgeBorder: '2px solid #EE4B3E',
    chipBg: '#EE4B3E',
    chipColor: '#FFFFFF',
    chipBorder: 'none',
    frameBorderColor: 'rgba(26,26,26,0.16)',
    frameRadius: 6,
    frameShadow: '0 22px 54px rgba(0,0,0,0.14)',
    creditColor: '#475569',
    progressBar: 'linear-gradient(90deg, #EE4B3E 0%, #1A1A1A 100%)',
    layout: 'reverse',
    decor: 'gallery_red',
  },
  poster_yellow: {
    bg: 'linear-gradient(135deg, #FFC414 0%, #FFB800 58%, #F4A900 100%)',
    bar: 'transparent',
    barHeight: 0,
    titleColor: '#111111',
    titleShadow: 'none',
    cardActiveBg: '#FFFFFF',
    cardInactiveBg: 'rgba(255,255,255,0.86)',
    cardColor: '#111111',
    cardActiveBorder: '2.5px solid #111111',
    cardInactiveBorder: '2px solid rgba(17,17,17,0.28)',
    cardActiveShadow: '7px 7px 0 #111111',
    cardInactiveShadow: 'none',
    accents: ['#111111', '#C2410C', '#1D4ED8'],
    badgeBg: '#FFFFFF',
    badgeColor: '#111111',
    badgeBorder: '2.5px solid #111111',
    chipBg: '#111111',
    chipColor: '#FFB800',
    chipBorder: 'none',
    frameBorderColor: '#111111',
    frameRadius: 14,
    frameShadow: '10px 10px 0 #111111',
    creditColor: '#111111',
    progressBar: 'linear-gradient(90deg, #111111 0%, #FFFFFF 100%)',
    layout: 'reverse',
    decor: 'poster_yellow',
  },
};

function renderFrameworkDecor(decor) {
  if (decor === 'mint_pop') {
    return `<svg viewBox="0 0 1920 1080" style="position:absolute;inset:0;width:100%;height:100%;pointer-events:none;" aria-hidden="true">
      <circle cx="1760" cy="830" r="96" fill="none" stroke="rgba(255,255,255,0.42)" stroke-width="6" />
      <circle cx="130" cy="900" r="58" fill="rgba(255,255,255,0.24)" />
      <circle cx="965" cy="92" r="24" fill="rgba(255,255,255,0.34)" />
      <path d="M1820 56 L1828 84 L1856 92 L1828 100 L1820 128 L1812 100 L1784 92 L1812 84 Z" fill="#F5E628" />
      <path d="M960 44 L966 64 L986 70 L966 76 L960 96 L954 76 L934 70 L954 64 Z" fill="#F5E628" opacity="0.92" />
      <path d="M1840 778 L1847 802 L1871 809 L1847 816 L1840 840 L1833 816 L1809 809 L1833 802 Z" fill="#F5E628" />
      <path d="M110 832 L117 854 L139 861 L117 868 L110 890 L103 868 L81 861 L103 854 Z" fill="#F5E628" opacity="0.9" />
    </svg>`;
  }
  if (decor === 'sky_social') {
    return `<div style="position:absolute;inset:0;pointer-events:none;" aria-hidden="true">
      <div style="position:absolute;inset:16px;border:2px solid rgba(255,255,255,0.45);border-radius:14px;"></div>
      <div style="position:absolute;top:0;left:50%;transform:translateX(-50%);width:240px;height:10px;background:#F7E82B;border-radius:0 0 8px 8px;"></div>
      <div style="position:absolute;top:40px;right:44px;width:14px;height:14px;border-radius:50%;background:rgba(255,255,255,0.58);"></div>
      <div style="position:absolute;top:64px;right:68px;width:8px;height:8px;border-radius:50%;background:rgba(255,255,255,0.44);"></div>
      <div style="position:absolute;bottom:42px;left:46px;width:12px;height:12px;border-radius:50%;background:rgba(255,255,255,0.5);"></div>
      <div style="position:absolute;bottom:64px;left:70px;width:7px;height:7px;border-radius:50%;background:rgba(255,255,255,0.4);"></div>
    </div>`;
  }
  if (decor === 'gallery_red') {
    return `<div style="position:absolute;inset:0;pointer-events:none;" aria-hidden="true">
      <div style="position:absolute;top:0;left:0;bottom:0;width:10px;background:#EE4B3E;"></div>
      <div style="position:absolute;top:0;right:0;bottom:0;width:10px;background:#EE4B3E;"></div>
      <div style="position:absolute;right:36px;bottom:30px;width:68px;height:68px;border-radius:50%;background:#EE4B3E;border:3px dashed #FFFFFF;box-shadow:0 4px 12px rgba(238,75,62,0.28);opacity:0.9;"></div>
      <div style="position:absolute;right:56px;bottom:50px;width:28px;height:28px;border-radius:50%;border:2.5px solid rgba(255,255,255,0.85);"></div>
    </div>`;
  }
  if (decor === 'poster_yellow') {
    let dots = '';
    for (let r = 0; r < 3; r++) {
      for (let c = 0; c < 4; c++) {
        dots += `<circle cx="${62 + c * 22}" cy="${958 + r * 22}" r="4.5" fill="rgba(17,17,17,0.16)" />`;
      }
    }
    return `<svg viewBox="0 0 1920 1080" style="position:absolute;inset:0;width:100%;height:100%;pointer-events:none;" aria-hidden="true">
      <path d="M40 18 H1826 L1902 94 V1040 Q1902 1062 1880 1062 H40 Q18 1062 18 1040 V40 Q18 18 40 18 Z" fill="none" stroke="#111111" stroke-width="8" stroke-linejoin="round" />
      <path d="M1826 18 L1902 94 H1842 Q1826 94 1826 78 Z" fill="#FFFFFF" stroke="#111111" stroke-width="8" stroke-linejoin="round" />
      ${dots}
    </svg>`;
  }
  return '';
}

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

function accentBadgeTextColor(accent, fwId) {
  const low = String(accent || '').toLowerCase();
  if (fwId === 'poster_yellow' && low === '#111111') return '#FFB800';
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
    phoneTitleEl.textContent = scene.title;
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
  const isDeck = fw.layout === 'deck';
  const hasFramedPerimeter = fwId === 'poster_yellow' || fwId === 'gallery_red' || fwId === 'sky_social';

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
      const bg = isActive ? fw.cardActiveBg : fw.cardInactiveBg;
      const border = isActive
        ? (fw.cardActiveBorder || `2px solid ${accent}CC`)
        : fw.cardInactiveBorder;
      const shadow = isActive
        ? (fw.cardActiveShadow || (isPaper ? `0 0 22px ${accent}3A, 0 10px 26px rgba(15,23,42,0.16)` : `0 0 24px ${accent}48, 0 12px 32px rgba(0,0,0,0.42)`))
        : fw.cardInactiveShadow;
      const colonIdx = step.indexOf('：');
      const lead = colonIdx > 0 ? step.slice(0, colonIdx) : '';
      const body = colonIdx > 0 ? step.slice(colonIdx + 1) : step;
      return `<div style="flex:${isDeck ? '1 1 0' : 'none'};min-width:0;display:flex;align-items:center;gap:16px;background:${bg};border:${border};border-left:8px solid ${accent};border-radius:14px;padding:${isDeck ? '18px 22px' : '20px 22px'};box-shadow:${shadow};opacity:${isActive ? 1 : 0.4};transform:scale(${isActive ? 1.02 : 0.985});transition:opacity .2s,transform .2s;">
        <div style="min-width:46px;height:46px;border-radius:50%;background:${isActive ? accent : `${accent}26`};color:${isActive ? accentBadgeTextColor(accent, fwId) : accent};font-weight:900;font-size:28px;display:flex;align-items:center;justify-content:center;flex-shrink:0;">${i + 1}</div>
        <div style="font-size:${isDeck ? 38 : 44}px;line-height:1.24;color:${fw.cardColor};font-weight:800;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;word-break:break-word;">
          ${lead ? `<span style="color:${accent};font-weight:900;">${esc(lead)}：</span>` : ''}${esc(body)}
        </div>
      </div>`;
    }).join('');

    const videoBox = `
      <div style="flex:${isDeck ? 'none' : '0 0 46%'};width:${isDeck ? '54%' : 'auto'};display:flex;flex-direction:column;">
        <div style="width:100%;aspect-ratio:16/9;border-radius:${fw.frameRadius}px;border:3px solid ${fw.frameBorderColor};background:linear-gradient(135deg,#1e293b,#0f172a);display:flex;flex-direction:column;align-items:center;justify-content:center;gap:12px;box-shadow:${fw.frameShadow};">
          <span style="font-size:32px;font-weight:800;color:#cbd5e1;background:rgba(15,23,42,.75);padding:10px 24px;border-radius:999px;border:1px solid rgba(255,255,255,.15);">720p Reference Frame</span>
          <span style="font-size:26px;color:#94a3b8;font-weight:700;">${isDeck ? '54% width · micro-labels dropped' : '46% width · micro-labels dropped'}</span>
        </div>
      </div>`;

    const textBox = `
      <div style="flex:1 1 52%;min-width:0;display:flex;flex-direction:column;gap:16px;width:${isDeck ? '100%' : 'auto'};">
        ${isDeck ? '' : `<div style="display:flex;gap:12px;align-items:center;">
          <span style="background:${fw.chipBg};color:${fw.chipColor};border:${fw.chipBorder};font-size:30px;font-weight:800;padding:6px 18px;border-radius:999px;">${esc(scene.chapterNum)}</span>
          <span style="background:${fw.badgeBg};color:${fw.badgeColor};border:${fw.badgeBorder};font-size:30px;font-weight:800;padding:5px 16px;border-radius:999px;">重點解析</span>
        </div>`}
        <div style="font-size:${isDeck ? 48 : 64}px;font-weight:900;line-height:1.16;color:${fw.titleColor};text-shadow:${fw.titleShadow};${isDeck ? 'text-align:center;' : ''}display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;">${esc(scene.title)}</div>
        <div style="display:flex;flex-direction:${isDeck ? 'row' : 'column'};gap:${isDeck ? 20 : 18}px;margin-top:6px;">${cardsHtml}</div>
      </div>`;

    const topBarHtml = fw.barHeight > 0
      ? `<div style="position:absolute;top:0;left:0;right:0;height:${fw.barHeight}px;background:${fw.bar};"></div>`
      : '';
    const padTop = isDeck ? 28 : hasFramedPerimeter ? 38 : 30;
    const padX = isDeck ? 56 : fwId === 'poster_yellow' ? 60 : hasFramedPerimeter ? 56 : 48;
    const padBottom = isDeck ? 206 : 212;

    canvasInner = `
      <div style="position:absolute;inset:0;background:${fw.bg};">
        ${renderFrameworkDecor(fw.decor)}
        ${topBarHtml}
        <div style="position:absolute;top:${padTop}px;left:${padX}px;right:${padX}px;bottom:${padBottom}px;display:flex;flex-direction:${isDeck ? 'column' : fw.layout === 'reverse' ? 'row-reverse' : 'row'};gap:${isDeck ? 16 : 40}px;align-items:center;justify-content:${isDeck ? 'space-between' : 'flex-start'};">
          ${isDeck ? videoBox + textBox : textBox + videoBox}
        </div>
        ${subtitleBar(false)}
      </div>`;
  }

  stage.innerHTML = `<div class="pv-canvas">${canvasInner}</div>
    <div style="position:absolute;left:0;right:0;bottom:0;height:3px;background:rgba(255,255,255,.14);pointer-events:none;">
      <i style="display:block;width:36%;height:100%;background:${fw.progressBar};"></i>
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
  const cat = byId('music_category')?.value || 'auto';
  if (byId('music-category-wrap')) byId('music-category-wrap').hidden = mode === 'none';
  byId('music-track-wrap').hidden = mode !== 'manual';
  byId('music-hint').textContent =
    mode === 'auto'
      ? (cat === 'battle'
          ? 'Auto-picks a driving track from the Battle category for battle video summaries.'
          : cat !== 'auto'
            ? `Auto-picks a track from the ${cat} category in your workspace library.`
            : 'Automatically picks a mood-matched ambient track from your workspace library (battle topics use Battle).')
      : mode === 'manual'
        ? 'Uses the selected ambient track looped softly under narration.'
        : 'No background music will be added.';
}

let musicTracks = [];
let musicCategories = {};
const MUSIC_CAT_LABELS = {
  battle: '⚔️ Battle',
  happy: '😊 Happy',
  chill: '🌿 Chill',
  heavy: '⚡ Heavy',
  mysterious: '🌌 Mysterious',
};
const MUSIC_CAT_ALIASES = {
  battle: 'battle', war: 'battle', warfare: 'battle', combat: 'battle', siege: 'battle',
  happy: 'happy', uplifting_inspirational: 'happy', conclusion: 'happy', hook: 'happy',
  chill: 'chill', calm_focus: 'chill', cinematic_documentary: 'chill', documentary_cinematic: 'chill', ambient: 'chill', explanation: 'chill',
  heavy: 'heavy', dramatic_tension: 'heavy', serious: 'heavy',
  mysterious: 'mysterious', mystery_cosmic: 'mysterious', revelation: 'mysterious',
};

function getTrackCategory(track) {
  return MUSIC_CAT_ALIASES[String(track?.category || '').toLowerCase()] || 'chill';
}

function renderMusicOptions(preferredValue = '') {
  const sel = byId('music');
  if (!sel) return;
  const prev = preferredValue || sel.value;
  const selectedCat = byId('music_category')?.value || 'auto';
  const cleanTracks = (musicTracks || []).filter(t => {
    const fn = String(t?.filename || t?.id || '').toLowerCase();
    const cat = String(t?.category || '').toLowerCase();
    return !fn.includes('tech_futuristic') && cat !== 'tech_futuristic';
  });
  const filtered = selectedCat !== 'auto'
    ? cleanTracks.filter(t => getTrackCategory(t) === selectedCat)
    : cleanTracks;
  const pool = filtered.length ? filtered : cleanTracks;

  sel.replaceChildren();
  const noneOpt = document.createElement('option');
  noneOpt.value = '';
  noneOpt.textContent = 'None';
  sel.append(noneOpt);

  const order = ['battle', 'happy', 'chill', 'heavy', 'mysterious'];
  order.forEach(catKey => {
    const items = pool.filter(t => getTrackCategory(t) === catKey);
    if (!items.length) return;
    const group = document.createElement('optgroup');
    group.label = MUSIC_CAT_LABELS[catKey] || musicCategories?.[catKey]?.label || catKey;
    items.forEach(t => {
      const opt = document.createElement('option');
      opt.value = t.id || t.filename;
      opt.textContent = t.name || t.id;
      group.append(opt);
    });
    sel.append(group);
  });

  if (prev && Array.from(sel.options).some(o => o.value === prev)) {
    sel.value = prev;
  }
}

function syncPresenterUI() {
  const on = byId('presenter_enabled').checked;
  byId('presenter_seconds').disabled = !on;
  renderPreview();
}

function selectFramework(fwId) {
  byId('framework').value = fwId;
  for (const btn of byId('framework-list').querySelectorAll('.fw-option')) {
    const active = btn.dataset.fw === fwId;
    btn.classList.toggle('active', active);
    btn.setAttribute('aria-checked', active ? 'true' : 'false');
  }
  renderPreview();
}

function getVoiceSpeed() {
  const raw = Number(byId('speed')?.value);
  if (!Number.isFinite(raw) || raw <= 0) return 1;
  return Math.min(2, Math.max(0.5, raw));
}

function resolvePreviewVoice() {
  const voiceSelect = byId('voice');
  const explicitName = voiceSelect?.value || '';
  if (explicitName) {
    const optLabel = voiceSelect.selectedOptions?.[0]?.textContent?.trim();
    const row = voiceRows.find(v => v.name === explicitName);
    return {name: explicitName, label: optLabel || row?.display_name || explicitName};
  }
  const avatarName = byId('avatar')?.value || '';
  const linkedName = avatarRows.find(a => a.name === avatarName)?.voice_profile || '';
  if (linkedName) {
    const row = voiceRows.find(v => v.name === linkedName);
    return {name: linkedName, label: row?.display_name || linkedName};
  }
  const fallback = voiceRows.find(v => v.is_default) || voiceRows[0];
  if (fallback?.name) {
    return {name: fallback.name, label: fallback.display_name || fallback.name};
  }
  return null;
}

function applyPreviewSpeed(audio) {
  const rate = getVoiceSpeed();
  if (audio) {
    audio.defaultPlaybackRate = rate;
    audio.playbackRate = rate;
    audio.preservesPitch = true;
    audio.mozPreservesPitch = true;
    audio.webkitPreservesPitch = true;
  }
  return rate;
}

function setVoicePreviewStatus(message, isError = false) {
  const wrap = byId('voice-preview-wrap');
  const statusEl = byId('voice-preview-status');
  if (wrap) wrap.hidden = false;
  if (statusEl) {
    statusEl.textContent = message;
    statusEl.classList.toggle('error', Boolean(isError));
  }
}

function syncPreviewVoiceButton(mode) {
  const btn = byId('preview-voice');
  if (!btn) return;
  if (mode === 'loading') {
    btn.disabled = true;
    btn.textContent = 'Loading…';
    btn.classList.remove('playing');
  } else if (mode === 'playing') {
    btn.disabled = false;
    btn.textContent = '⏹ Stop';
    btn.classList.add('playing');
  } else {
    btn.disabled = false;
    btn.textContent = '▶ Preview';
    btn.classList.remove('playing');
  }
}

function stopVoicePreview() {
  const audio = byId('voice-preview-audio');
  if (audio) {
    audio.pause();
    audio.currentTime = 0;
  }
  syncPreviewVoiceButton('idle');
}

async function previewSelectedVoice() {
  const audio = byId('voice-preview-audio');
  if (audio && !audio.paused && !audio.ended) {
    stopVoicePreview();
    setVoicePreviewStatus('Stopped — adjust Speed and click Preview to compare.');
    return;
  }
  const resolved = resolvePreviewVoice();
  if (!resolved) {
    setVoicePreviewStatus('No TTS voice available to preview.', true);
    return;
  }
  const reqId = ++voicePreviewReqId;
  try {
    let objectUrl = voicePreviewCache.get(resolved.name);
    if (!objectUrl) {
      syncPreviewVoiceButton('loading');
      setVoicePreviewStatus(`Loading preview for ${resolved.label}…`);
      const res = await fetch(`/api/voices/${encodeURIComponent(resolved.name)}/test_sample`);
      if (!res.ok) {
        let msg = `Failed to load voice preview (${res.status})`;
        try {
          const errData = await res.json();
          if (errData?.detail) msg = typeof errData.detail === 'string' ? errData.detail : JSON.stringify(errData.detail);
        } catch {}
        throw new Error(msg);
      }
      const blob = await res.blob();
      objectUrl = URL.createObjectURL(blob);
      voicePreviewCache.set(resolved.name, objectUrl);
    }
    if (reqId !== voicePreviewReqId) return;
    if (byId('voice-preview-wrap')) byId('voice-preview-wrap').hidden = false;
    if (audio) {
      if (currentPreviewVoice !== resolved.name || !audio.src) {
        currentPreviewVoice = resolved.name;
        audio.defaultPlaybackRate = getVoiceSpeed();
        audio.src = objectUrl;
      } else {
        audio.currentTime = 0;
      }
      const rate = applyPreviewSpeed(audio);
      await audio.play();
      if (reqId !== voicePreviewReqId) return;
      applyPreviewSpeed(audio);
      syncPreviewVoiceButton('playing');
      setVoicePreviewStatus(`Previewing ${resolved.label} at ${rate.toFixed(2)}× — adjust Speed live to compare.`);
    }
  } catch (error) {
    if (reqId !== voicePreviewReqId) return;
    syncPreviewVoiceButton('idle');
    setVoicePreviewStatus(error?.message || 'Could not play voice preview.', true);
  }
}

async function catalogs() {
  const results = await Promise.allSettled(['/api/avatars', '/api/voices', '/api/music/tracks'].map(url => request(url)));
  const [avatars, voices, music] = results.map(result => result.value);
  avatarRows = avatars?.avatars || [];
  voiceRows = voices || [];
  musicTracks = music?.tracks || [];
  musicCategories = music?.categories || {};
  appendOptions(byId('avatar'), avatarRows.map(a => [a.name, a.display_name || a.name]));
  appendOptions(byId('voice'), voiceRows.map(v => [v.name, v.display_name || v.name]));
  renderMusicOptions();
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
  applyPreviewSpeed(byId('voice-preview-audio'));
  byId('music_mode').value = d.music_mode || (d.music ? 'manual' : 'auto');
  if (byId('music_category')) byId('music_category').value = d.music_category || 'auto';
  renderMusicOptions(d.music || '');
  byId('music').value = d.music || '';
  byId('music_db').value = d.music_db ?? -21;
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
  draft.music_category = byId('music_category')?.value || 'auto';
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
  mint_pop: 'Mint Pop (Pastel Aqua — Yellow pill, crisp navy outline cards & pop-art offset shadow video frame)',
  sky_social: 'Sky Social (SaaS Blue — White hairline frame, top yellow accent ribbon, white pill & crisp blue cards)',
  gallery_red: 'Gallery Minimal (First Take — Gallery off-white with vermilion perimeter frame, sharp video mat left & ink cards)',
  poster_yellow: 'Poster Yellow (Graphic Note — Golden-yellow black-bordered dog-ear note frame, black-on-yellow pill & bold offset shadow cards)',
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
  data.set('music_category', byId('music_category')?.value || 'auto');
  data.set('music', byId('music').value);
  data.set('music_db', byId('music_db').value || '-21');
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
byId('music_category')?.addEventListener('change', () => { renderMusicOptions(); syncMusicUI(); });

const voicePreviewAudio = byId('voice-preview-audio');
byId('preview-voice')?.addEventListener('click', previewSelectedVoice);
voicePreviewAudio?.addEventListener('loadedmetadata', () => applyPreviewSpeed(voicePreviewAudio));
voicePreviewAudio?.addEventListener('play', () => {
  applyPreviewSpeed(voicePreviewAudio);
  syncPreviewVoiceButton('playing');
});
voicePreviewAudio?.addEventListener('pause', () => {
  if (!voicePreviewAudio.ended) syncPreviewVoiceButton('idle');
});
voicePreviewAudio?.addEventListener('ended', () => {
  syncPreviewVoiceButton('idle');
  const resolved = resolvePreviewVoice();
  const label = resolved?.label || 'voice';
  setVoicePreviewStatus(`Finished (${label} at ${getVoiceSpeed().toFixed(2)}×) — adjust Speed and click Preview again.`);
});
function onPreviewSpeedChange() {
  const rate = applyPreviewSpeed(voicePreviewAudio);
  const wrap = byId('voice-preview-wrap');
  if (wrap && !wrap.hidden) {
    if (voicePreviewAudio && !voicePreviewAudio.paused && !voicePreviewAudio.ended) {
      const resolved = resolvePreviewVoice();
      setVoicePreviewStatus(`Previewing ${resolved?.label || 'voice'} at ${rate.toFixed(2)}× — adjust Speed live to compare.`);
    } else {
      setVoicePreviewStatus(`Speed set to ${rate.toFixed(2)}× — click Preview to listen.`);
    }
  }
}
byId('speed')?.addEventListener('input', onPreviewSpeedChange);
byId('speed')?.addEventListener('change', onPreviewSpeedChange);
function onPreviewVoiceSourceChange() {
  const resolved = resolvePreviewVoice();
  if (currentPreviewVoice && resolved?.name !== currentPreviewVoice) {
    voicePreviewReqId += 1;
    stopVoicePreview();
    currentPreviewVoice = '';
    const wrap = byId('voice-preview-wrap');
    if (wrap && !wrap.hidden) {
      setVoicePreviewStatus(`Voice changed — click Preview to listen at ${getVoiceSpeed().toFixed(2)}×.`);
    }
  }
}
byId('voice')?.addEventListener('change', onPreviewVoiceSourceChange);
byId('avatar')?.addEventListener('change', () => {
  if (!byId('voice')?.value) onPreviewVoiceSourceChange();
});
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
