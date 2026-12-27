import React from 'react';
import {
  AbsoluteFill,
  Audio,
  Composition,
  Img,
  OffthreadVideo,
  Sequence,
  interpolate,
  spring,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
  registerRoot,
} from 'remotion';

type CaptionCue = {start: number; frames: number; text: string};
type Scene = {
  title: string;
  narration: string;
  kind: string;
  frames: number;
  start: number;
  credit: string;
  framing: 'contain' | 'cover';
  steps: string[];
  stepCues?: number[];
  activeStep?: number;
  showCredit?: boolean;
  picture?: string;
  audio?: string;
  captions?: CaptionCue[];
  badge?: string;
  subtitleTag?: string;
  chapterNum?: string;
  objectPosition?: string;
};
type FrameworkId =
  | 'editorial_split'
  | 'broadcast_studio'
  | 'cinema_lower_deck'
  | 'paper_editorial'
  | 'mint_pop'
  | 'sky_social'
  | 'gallery_red'
  | 'poster_yellow';

type FrameworkDecor = 'none' | 'mint_pop' | 'sky_social' | 'gallery_red' | 'poster_yellow';

type FrameworkTheme = {
  rootBg: string;
  bg: string;
  blurBackdrop: boolean;
  bar: string;
  barHeight: number;
  titleColor: string;
  titleShadow: string;
  cardActiveBg: string;
  cardInactiveBg: string;
  cardColor: string;
  cardActiveBorder: string;
  cardInactiveBorder: string;
  cardActiveShadow: string;
  cardInactiveShadow: string;
  accents: [string, string, string];
  badgeBg: string;
  badgeColor: string;
  badgeBorder: string;
  chipBg: string;
  chipColor: string;
  chipBorder: string;
  frameBorderColor: string;
  frameRadius: number;
  frameShadow: string;
  creditColor: string;
  progressBar: string;
  layout: 'split' | 'reverse' | 'deck';
  decor: FrameworkDecor;
  diagramTitleColor: string;
  diagramCardBg: string;
  diagramCardBorder: string;
  diagramCardText: string;
};

const FRAMEWORK_THEMES: Record<FrameworkId, FrameworkTheme> = {
  editorial_split: {
    rootBg: '#0B0F17',
    bg: 'radial-gradient(circle at 18% 20%, #1d1638 0%, #0d111a 52%, #080b12 100%)',
    blurBackdrop: true,
    bar: 'linear-gradient(90deg, #7C5CFF 0%, #76B900 55%, #FFD044 100%)',
    barHeight: 6,
    titleColor: '#FFFFFF',
    titleShadow: '0 4px 20px rgba(0,0,0,0.45)',
    cardActiveBg: 'rgba(26, 34, 52, 0.96)',
    cardInactiveBg: 'rgba(20, 26, 40, 0.82)',
    cardColor: '#F8FAFC',
    cardActiveBorder: '',
    cardInactiveBorder: 'rgba(255, 255, 255, 0.08)',
    cardActiveShadow: '',
    cardInactiveShadow: 'none',
    accents: ['#FFD044', '#76B900', '#A78BFA'],
    badgeBg: 'rgba(118, 185, 0, 0.16)',
    badgeColor: '#B8F255',
    badgeBorder: 'rgba(118, 185, 0, 0.65)',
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
    diagramTitleColor: '#ffd044',
    diagramCardBg: 'rgba(20, 26, 40, 0.88)',
    diagramCardBorder: '#ffd044',
    diagramCardText: '#FFFFFF',
  },
  broadcast_studio: {
    rootBg: '#0B0F17',
    bg: 'linear-gradient(135deg, #09111F 0%, #0F1E36 52%, #08101D 100%)',
    blurBackdrop: true,
    bar: 'linear-gradient(90deg, #0EA5E9 0%, #38BDF8 55%, #F59E0B 100%)',
    barHeight: 6,
    titleColor: '#FFFFFF',
    titleShadow: '0 4px 20px rgba(0,0,0,0.45)',
    cardActiveBg: 'rgba(15, 28, 52, 0.96)',
    cardInactiveBg: 'rgba(15, 23, 42, 0.78)',
    cardColor: '#F8FAFC',
    cardActiveBorder: '',
    cardInactiveBorder: 'rgba(255, 255, 255, 0.08)',
    cardActiveShadow: '',
    cardInactiveShadow: 'none',
    accents: ['#38BDF8', '#F59E0B', '#A78BFA'],
    badgeBg: 'rgba(56, 189, 248, 0.16)',
    badgeColor: '#7DD3FC',
    badgeBorder: 'rgba(56, 189, 248, 0.6)',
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
    diagramTitleColor: '#ffd044',
    diagramCardBg: 'rgba(20, 26, 40, 0.88)',
    diagramCardBorder: '#ffd044',
    diagramCardText: '#FFFFFF',
  },
  cinema_lower_deck: {
    rootBg: '#0B0F17',
    bg: 'radial-gradient(circle at 50% 18%, #1B1D2A 0%, #0D1017 58%, #07090E 100%)',
    blurBackdrop: true,
    bar: 'linear-gradient(90deg, #7C5CFF 0%, #76B900 55%, #FFD044 100%)',
    barHeight: 6,
    titleColor: '#FFFFFF',
    titleShadow: '0 4px 20px rgba(0,0,0,0.45)',
    cardActiveBg: 'rgba(26, 34, 52, 0.96)',
    cardInactiveBg: 'rgba(20, 26, 40, 0.82)',
    cardColor: '#F8FAFC',
    cardActiveBorder: '',
    cardInactiveBorder: 'rgba(255, 255, 255, 0.08)',
    cardActiveShadow: '',
    cardInactiveShadow: 'none',
    accents: ['#FFD044', '#76B900', '#A78BFA'],
    badgeBg: 'rgba(255, 208, 68, 0.16)',
    badgeColor: '#FFD044',
    badgeBorder: 'rgba(255, 208, 68, 0.65)',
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
    diagramTitleColor: '#ffd044',
    diagramCardBg: 'rgba(20, 26, 40, 0.88)',
    diagramCardBorder: '#ffd044',
    diagramCardText: '#FFFFFF',
  },
  paper_editorial: {
    rootBg: '#F4EFE6',
    bg: 'radial-gradient(circle at 20% 15%, #FFFDF8 0%, #F4EFE6 60%, #EAE2D3 100%)',
    blurBackdrop: false,
    bar: 'linear-gradient(90deg, #D97706 0%, #DC2626 55%, #1E293B 100%)',
    barHeight: 6,
    titleColor: '#0F172A',
    titleShadow: 'none',
    cardActiveBg: '#FFFFFF',
    cardInactiveBg: 'rgba(255, 255, 255, 0.88)',
    cardColor: '#0F172A',
    cardActiveBorder: '',
    cardInactiveBorder: 'rgba(15, 23, 42, 0.08)',
    cardActiveShadow: '',
    cardInactiveShadow: '0 3px 10px rgba(15, 23, 42, 0.05)',
    accents: ['#D97706', '#DC2626', '#2563EB'],
    badgeBg: 'rgba(217, 119, 6, 0.14)',
    badgeColor: '#B45309',
    badgeBorder: 'rgba(217, 119, 6, 0.6)',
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
    diagramTitleColor: '#0F172A',
    diagramCardBg: '#FFFFFF',
    diagramCardBorder: '#D97706',
    diagramCardText: '#0F172A',
  },
  mint_pop: {
    rootBg: '#84DAD4',
    bg: 'radial-gradient(circle at 22% 18%, #9FE9E4 0%, #84DAD4 56%, #72CEC8 100%)',
    blurBackdrop: false,
    bar: 'linear-gradient(90deg, #F5E628 0%, #19E6E6 55%, #1B3168 100%)',
    barHeight: 6,
    titleColor: '#1B3168',
    titleShadow: '0 2px 0 rgba(255,255,255,0.55)',
    cardActiveBg: '#FFFFFF',
    cardInactiveBg: 'rgba(255,255,255,0.88)',
    cardColor: '#1B3168',
    cardActiveBorder: '#1B3168',
    cardInactiveBorder: 'rgba(27,49,104,0.22)',
    cardActiveShadow: '6px 6px 0 rgba(27,49,104,0.18), 0 10px 24px rgba(27,49,104,0.14)',
    cardInactiveShadow: 'none',
    accents: ['#1B3168', '#00889C', '#B45309'],
    badgeBg: '#FFFFFF',
    badgeColor: '#1B3168',
    badgeBorder: '#1B3168',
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
    diagramTitleColor: '#1B3168',
    diagramCardBg: '#FFFFFF',
    diagramCardBorder: '#1B3168',
    diagramCardText: '#1B3168',
  },
  sky_social: {
    rootBg: '#3893E9',
    bg: 'linear-gradient(135deg, #47A4F5 0%, #3893E9 55%, #2A81D8 100%)',
    blurBackdrop: false,
    bar: 'linear-gradient(90deg, #FFFFFF 0%, #F7E82B 50%, #FFFFFF 100%)',
    barHeight: 6,
    titleColor: '#FFFFFF',
    titleShadow: '0 3px 14px rgba(13,56,114,0.32)',
    cardActiveBg: '#FFFFFF',
    cardInactiveBg: 'rgba(255,255,255,0.88)',
    cardColor: '#0F172A',
    cardActiveBorder: '#FFFFFF',
    cardInactiveBorder: 'rgba(255,255,255,0.55)',
    cardActiveShadow: '0 0 22px rgba(255,255,255,0.35), 0 12px 30px rgba(13,56,114,0.28)',
    cardInactiveShadow: 'none',
    accents: ['#1D6FD8', '#0284C7', '#D97706'],
    badgeBg: 'rgba(255,255,255,0.2)',
    badgeColor: '#FFFFFF',
    badgeBorder: 'rgba(255,255,255,0.78)',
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
    diagramTitleColor: '#FFFFFF',
    diagramCardBg: '#FFFFFF',
    diagramCardBorder: '#FFFFFF',
    diagramCardText: '#0F172A',
  },
  gallery_red: {
    rootBg: '#F7F7F5',
    bg: '#F7F7F5',
    blurBackdrop: false,
    bar: '#EE4B3E',
    barHeight: 10,
    titleColor: '#1A1A1A',
    titleShadow: 'none',
    cardActiveBg: '#FFFFFF',
    cardInactiveBg: 'rgba(255,255,255,0.85)',
    cardColor: '#1A1A1A',
    cardActiveBorder: '#EE4B3E',
    cardInactiveBorder: 'rgba(26,26,26,0.12)',
    cardActiveShadow: '0 10px 28px rgba(238,75,62,0.16), 0 4px 14px rgba(0,0,0,0.06)',
    cardInactiveShadow: 'none',
    accents: ['#EE4B3E', '#1A1A1A', '#D93829'],
    badgeBg: '#FFFFFF',
    badgeColor: '#EE4B3E',
    badgeBorder: '#EE4B3E',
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
    diagramTitleColor: '#1A1A1A',
    diagramCardBg: '#FFFFFF',
    diagramCardBorder: '#EE4B3E',
    diagramCardText: '#1A1A1A',
  },
  poster_yellow: {
    rootBg: '#FFB800',
    bg: 'linear-gradient(135deg, #FFC414 0%, #FFB800 58%, #F4A900 100%)',
    blurBackdrop: false,
    bar: 'transparent',
    barHeight: 0,
    titleColor: '#111111',
    titleShadow: 'none',
    cardActiveBg: '#FFFFFF',
    cardInactiveBg: 'rgba(255,255,255,0.86)',
    cardColor: '#111111',
    cardActiveBorder: '#111111',
    cardInactiveBorder: 'rgba(17,17,17,0.28)',
    cardActiveShadow: '7px 7px 0 #111111',
    cardInactiveShadow: 'none',
    accents: ['#111111', '#C2410C', '#1D4ED8'],
    badgeBg: '#FFFFFF',
    badgeColor: '#111111',
    badgeBorder: '#111111',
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
    diagramTitleColor: '#111111',
    diagramCardBg: '#FFFFFF',
    diagramCardBorder: '#111111',
    diagramCardText: '#111111',
  },
};

const FrameworkDecorOverlay: React.FC<{decor: FrameworkDecor; s: number}> = ({decor, s}) => {
  if (decor === 'mint_pop') {
    return (
      <svg
        viewBox="0 0 1920 1080"
        style={{position: 'absolute', inset: 0, width: '100%', height: '100%', pointerEvents: 'none'}}
        aria-hidden="true">
        <circle cx="1760" cy="830" r="96" fill="none" stroke="rgba(255,255,255,0.42)" strokeWidth="6" />
        <circle cx="130" cy="900" r="58" fill="rgba(255,255,255,0.24)" />
        <circle cx="965" cy="92" r="24" fill="rgba(255,255,255,0.34)" />
        <path d="M1820 56 L1828 84 L1856 92 L1828 100 L1820 128 L1812 100 L1784 92 L1812 84 Z" fill="#F5E628" />
        <path d="M960 44 L966 64 L986 70 L966 76 L960 96 L954 76 L934 70 L954 64 Z" fill="#F5E628" opacity="0.92" />
        <path d="M1840 778 L1847 802 L1871 809 L1847 816 L1840 840 L1833 816 L1809 809 L1833 802 Z" fill="#F5E628" />
        <path d="M110 832 L117 854 L139 861 L117 868 L110 890 L103 868 L81 861 L103 854 Z" fill="#F5E628" opacity="0.9" />
      </svg>
    );
  }
  if (decor === 'sky_social') {
    return (
      <div style={{position: 'absolute', inset: 0, pointerEvents: 'none'}} aria-hidden="true">
        <div
          style={{
            position: 'absolute',
            inset: Math.round(16 * s),
            border: `${Math.max(1, Math.round(2 * s))}px solid rgba(255,255,255,0.45)`,
            borderRadius: Math.round(14 * s),
          }}
        />
        <div
          style={{
            position: 'absolute',
            top: 0,
            left: '50%',
            transform: 'translateX(-50%)',
            width: Math.round(240 * s),
            height: Math.round(10 * s),
            background: '#F7E82B',
            borderRadius: `0 0 ${Math.round(8 * s)}px ${Math.round(8 * s)}px`,
          }}
        />
        <div
          style={{
            position: 'absolute',
            top: Math.round(40 * s),
            right: Math.round(44 * s),
            width: Math.round(14 * s),
            height: Math.round(14 * s),
            borderRadius: '50%',
            background: 'rgba(255,255,255,0.58)',
          }}
        />
        <div
          style={{
            position: 'absolute',
            top: Math.round(64 * s),
            right: Math.round(68 * s),
            width: Math.round(8 * s),
            height: Math.round(8 * s),
            borderRadius: '50%',
            background: 'rgba(255,255,255,0.44)',
          }}
        />
        <div
          style={{
            position: 'absolute',
            bottom: Math.round(42 * s),
            left: Math.round(46 * s),
            width: Math.round(12 * s),
            height: Math.round(12 * s),
            borderRadius: '50%',
            background: 'rgba(255,255,255,0.5)',
          }}
        />
        <div
          style={{
            position: 'absolute',
            bottom: Math.round(64 * s),
            left: Math.round(70 * s),
            width: Math.round(7 * s),
            height: Math.round(7 * s),
            borderRadius: '50%',
            background: 'rgba(255,255,255,0.4)',
          }}
        />
      </div>
    );
  }
  if (decor === 'gallery_red') {
    return (
      <div style={{position: 'absolute', inset: 0, pointerEvents: 'none'}} aria-hidden="true">
        <div style={{position: 'absolute', top: 0, left: 0, bottom: 0, width: Math.round(10 * s), background: '#EE4B3E'}} />
        <div style={{position: 'absolute', top: 0, right: 0, bottom: 0, width: Math.round(10 * s), background: '#EE4B3E'}} />
        <div
          style={{
            position: 'absolute',
            right: Math.round(36 * s),
            bottom: Math.round(30 * s),
            width: Math.round(68 * s),
            height: Math.round(68 * s),
            borderRadius: '50%',
            background: '#EE4B3E',
            border: `${Math.max(1, Math.round(3 * s))}px dashed #FFFFFF`,
            boxShadow: '0 4px 12px rgba(238,75,62,0.28)',
            opacity: 0.9,
          }}
        />
        <div
          style={{
            position: 'absolute',
            right: Math.round(56 * s),
            bottom: Math.round(50 * s),
            width: Math.round(28 * s),
            height: Math.round(28 * s),
            borderRadius: '50%',
            border: `${Math.max(1, Math.round(2.5 * s))}px solid rgba(255,255,255,0.85)`,
          }}
        />
      </div>
    );
  }
  if (decor === 'poster_yellow') {
    const dots: React.ReactNode[] = [];
    for (let r = 0; r < 3; r++) {
      for (let c = 0; c < 4; c++) {
        dots.push(
          <circle
            key={`${r}-${c}`}
            cx={62 + c * 22}
            cy={958 + r * 22}
            r="4.5"
            fill="rgba(17,17,17,0.16)"
          />,
        );
      }
    }
    return (
      <svg
        viewBox="0 0 1920 1080"
        style={{position: 'absolute', inset: 0, width: '100%', height: '100%', pointerEvents: 'none'}}
        aria-hidden="true">
        <path
          d="M40 18 H1826 L1902 94 V1040 Q1902 1062 1880 1062 H40 Q18 1062 18 1040 V40 Q18 18 40 18 Z"
          fill="none"
          stroke="#111111"
          strokeWidth="8"
          strokeLinejoin="round"
        />
        <path
          d="M1826 18 L1902 94 H1842 Q1826 94 1826 78 Z"
          fill="#FFFFFF"
          stroke="#111111"
          strokeWidth="8"
          strokeLinejoin="round"
        />
        {dots}
      </svg>
    );
  }
  return null;
};
type PresenterIntro = {
  video: string;
  frames: number;
  title?: string;
};
type MobileReadability = {
  enabled?: boolean;
  fontScale?: number;
  minHeadlinePx?: number;
  minBodyPx?: number;
  minBulletPx?: number;
  maxBulletChars?: number;
  minSubtitlePx?: number;
  subtitleBottomPx?: number;
};
type Props = {
  scenes: Scene[];
  frames: number;
  music: string;
  gain: number;
  masterAudio?: string;
  fps?: number;
  width?: number;
  height?: number;
  framework?: FrameworkId;
  presenterIntro?: PresenterIntro | null;
  showProgressBar?: boolean;
  showSourceCredit?: boolean;
  mobileReadability?: MobileReadability | null;
};

const MICRO_TIMESTAMP_RE = /\s*[·•|｜-]\s*\d{1,2}:\d{2}(?::\d{2})?(?:\s*[–—\-~～]\s*\d{1,2}:\d{2}(?::\d{2})?)?\s*$/;

function cleanSourceLabel(credit: string): string {
  return String(credit || '').replace(MICRO_TIMESTAMP_RE, '').trim();
}

function countCjkUnits(text: string): number {
  let units = 0;
  for (const ch of String(text || '')) {
    const code = ch.charCodeAt(0);
    if (code > 0x2e7f) units += 1;
    else if (/\s/.test(ch)) units += 0.35;
    else units += 0.55;
  }
  return units;
}

function truncateCjkUnits(text: string, maxUnits: number): string {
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

function sanitizeChapterPill(raw: string | undefined, isInterview: boolean): string {
  const s = String(raw || '').trim();
  if (!s) return '';
  const upper = s.toUpperCase();
  if (/^(HOOK|COLD\s*OPEN|OPENING|冷開場|開場鉤子)(\s*[:：\-].*)?$/.test(upper)) {
    return isInterview ? '原音直擊' : '開場精華';
  }
  if (/^(INTRO|INTRODUCTION|PREAMBLE|講者定錨|開場引言|前言)(\s*[:：\-].*)?$/.test(upper)) {
    return '焦點人物';
  }
  if (/^(OUTRO|CONCLUSION|WRAP[\s-]*UP|結尾)(\s*[:：\-].*)?$/.test(upper)) {
    return '核心觀點';
  }
  return s.replace(/^(ACT|CH|CHAPTER|PART)\s*\d+\s*[:：\-]?\s*/i, '').trim() || s;
}

function sanitizeViewerBadge(raw: string | undefined, isInterview: boolean): string {
  const s = String(raw || '').trim();
  const fallback = isInterview ? '原音直擊' : '重點解析';
  if (!s) return fallback;
  const cleaned = s
    .replace(/^(?:ch|chapter|act|part|hook|intro|introduction|outro)\s*\d*\s*[:：\-·\s]*/i, '')
    .trim();
  if (!cleaned || /^(冷開場|開場鉤子|講者定錨|本集懸念|前言|引言|hook|intro|outro)$/i.test(cleaned)) {
    return fallback;
  }
  return cleaned;
}

function sanitizeViewerTitle(raw: string | undefined): string {
  const s = String(raw || '').trim();
  if (!s) return '';
  return s
    .replace(/^(?:冷開場|開場鉤子|講者定錨|本集懸念|原音精華|原音直擊|原音|hook|intro|outro|act\s*\d+|ch\s*\d+)\s*[:：\-]\s*/i, '')
    .trim();
}

function getKeyMessages(scene: Scene, maxChars = 14): string[] {
  if (Array.isArray(scene.steps) && scene.steps.length > 0) {
    return scene.steps.map(s => s.trim()).filter(Boolean).slice(0, 3);
  }
  const text = (scene.narration || '').trim();
  if (!text) return [truncateCjkUnits(scene.title, maxChars)];
  const parts = text
    .split(/(?<=[。！？.!?])\s*/)
    .map(s => s.trim())
    .filter(Boolean);
  if (parts.length > 1) {
    return parts.slice(0, 3).map(p => truncateCjkUnits(p, maxChars));
  }
  return [truncateCjkUnits(text, maxChars)];
}

/**
 * Compute active-step focus [0..1] for progressive highlighting of summary bullet cards.
 * Active bullet stays at full contrast (1.0) with a soft border glow; inactive bullets dim to ~40% opacity.
 */
function computeStepFocus(
  frame: number,
  totalFrames: number,
  index: number,
  count: number,
  stepCues?: number[],
  forcedActive?: number,
): number {
  if (count <= 1) return 1;
  if (typeof forcedActive === 'number') {
    return index === forcedActive ? 1 : 0;
  }
  const safeTotal = Math.max(1, totalFrames);
  let startFrame = 0;
  let endFrame = safeTotal;
  if (Array.isArray(stepCues) && stepCues.length === count) {
    startFrame = Number(stepCues[index]) || 0;
    endFrame =
      index < count - 1
        ? Number(stepCues[index + 1]) || safeTotal
        : safeTotal;
  } else {
    const segLen = safeTotal / count;
    startFrame = index * segLen;
    endFrame = index < count - 1 ? (index + 1) * segLen : safeTotal;
  }
  const trans = 8;
  const enterFocus =
    index === 0
      ? 1
      : interpolate(frame, [startFrame, startFrame + trans], [0, 1], {
          extrapolateLeft: 'clamp',
          extrapolateRight: 'clamp',
        });
  const exitFocus =
    index === count - 1
      ? 1
      : interpolate(frame, [endFrame, endFrame + trans], [1, 0], {
          extrapolateLeft: 'clamp',
          extrapolateRight: 'clamp',
        });
  return Math.min(enterFocus, exitFocus);
}

function getAccentBadgeTextColor(accent: string, framework?: FrameworkId): string {
  const lower = accent.toLowerCase();
  if (framework === 'poster_yellow' && lower === '#111111') {
    return '#FFB800';
  }
  if (lower === '#ffd044' || lower === '#facc15' || lower === '#76b900' || lower === '#38bdf8' || lower === '#f59e0b') {
    return '#0B0F17';
  }
  return '#FFFFFF';
}

const FONT_STACK =
  '"Microsoft JhengHei", "Noto Sans TC", "PingFang TC", sans-serif';

function narratorMusicVolume(frame: number, totalFrames: number, gain: number): number {
  const safeGain = Math.max(0, Math.min(gain, 0.125)); // Hard cap at -18 dB so music never masks narration
  if (safeGain <= 0 || totalFrames <= 1) return 0;
  const fadeFrames = Math.min(8, Math.max(1, Math.floor(totalFrames / 4)));
  const fadeIn = frame < fadeFrames ? frame / fadeFrames : 1;
  const remain = totalFrames - 1 - frame;
  const fadeOut = remain < fadeFrames ? Math.max(0, remain / fadeFrames) : 1;
  return safeGain * Math.min(fadeIn, fadeOut);
}

const VerticalSceneLayer: React.FC<{
  scene: Scene;
  from: number;
  music: string;
  gain: number;
  useMasterAudio: boolean;
}> = ({scene, from, music, gain, useMasterAudio}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();

  const enter = spring({
    frame,
    fps,
    config: {damping: 20, stiffness: 150, mass: 0.8},
  });
  const fadeOut = interpolate(
    frame,
    [Math.max(0, scene.frames - 6), scene.frames],
    [1, 0.88],
    {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'},
  );

  const isInterview = scene.kind === 'interview';
  const isPresenter = scene.kind === 'presenter';
  const hasSteps = Array.isArray(scene.steps) && scene.steps.length > 0;

  return (
    <AbsoluteFill
      style={{
        opacity: fadeOut,
        background:
          'radial-gradient(circle at 50% 18%, #211842 0%, #0d111a 55%, #070a10 100%)',
      }}>
      {!useMasterAudio && music && !isInterview && Boolean(scene.audio) && (
        <Audio
          src={staticFile(music)}
          startFrom={from}
          volume={f => narratorMusicVolume(f, scene.frames, gain)}
        />
      )}
      {!useMasterAudio && scene.audio && <Audio src={staticFile(scene.audio)} />}

      {/* 1. Presenter: Full-bleed vertical 9:16 crop centered on 女大生 */}
      {isPresenter && scene.picture && (
        <AbsoluteFill>
          <OffthreadVideo
            src={staticFile(scene.picture)}
            style={{
              width: '100%',
              height: '100%',
              objectFit: 'cover',
              objectPosition: scene.objectPosition || '55% 42%',
            }}
            muted
          />
          {/* Top & bottom gradient scrims for Shorts readability */}
          <div
            style={{
              position: 'absolute',
              top: 0,
              left: 0,
              right: 0,
              height: 440,
              background:
                'linear-gradient(180deg, rgba(8,11,18,0.88) 0%, rgba(8,11,18,0.45) 60%, rgba(8,11,18,0) 100%)',
            }}
          />
          <div
            style={{
              position: 'absolute',
              bottom: 0,
              left: 0,
              right: 0,
              height: 680,
              background:
                'linear-gradient(0deg, rgba(8,11,18,0.92) 0%, rgba(8,11,18,0.68) 55%, rgba(8,11,18,0) 100%)',
            }}
          />
        </AbsoluteFill>
      )}

      {/* 2. Interview Highlight: Ambient blurred backdrop + bold framed Jensen Huang hero video */}
      {isInterview && scene.picture && (
        <AbsoluteFill>
          <AbsoluteFill style={{opacity: 0.25, filter: 'blur(26px)', transform: 'scale(1.12)'}}>
            <OffthreadVideo
              src={staticFile(scene.picture)}
              style={{width: '100%', height: '100%', objectFit: 'cover'}}
              muted
            />
          </AbsoluteFill>

          <div
            style={{
              position: 'absolute',
              top: 410,
              left: 44,
              right: 44,
              height: 820,
              borderRadius: 28,
              overflow: 'hidden',
              border: '5px solid rgba(124, 92, 255, 0.85)',
              boxShadow: '0 26px 70px rgba(0,0,0,0.72)',
              background: '#000',
              transform: `scale(${0.96 + 0.04 * enter})`,
              opacity: enter,
            }}>
            <OffthreadVideo
              src={staticFile(scene.picture)}
              style={{
                width: '100%',
                height: '100%',
                objectFit: 'cover',
                objectPosition: scene.objectPosition || '54% 38%',
              }}
              muted={useMasterAudio}
            />
          </div>

          {scene.credit && (
            <div
              style={{
                position: 'absolute',
                top: 1246,
                left: 52,
                background: 'rgba(11, 15, 23, 0.86)',
                border: '1px solid rgba(255,255,255,0.16)',
                color: '#CBD5E1',
                padding: '8px 18px',
                borderRadius: 10,
                fontSize: 24,
                fontWeight: 600,
              }}>
              {scene.credit}
            </div>
          )}
        </AbsoluteFill>
      )}

      {/* 3. Summary / CTA Vertical Card Layout */}
      {!isPresenter && !isInterview && (
        <AbsoluteFill>
          {scene.picture && (
            <AbsoluteFill style={{opacity: 0.14, filter: 'blur(18px)'}}>
              <OffthreadVideo
                src={staticFile(scene.picture)}
                style={{width: '100%', height: '100%', objectFit: 'cover'}}
                muted
              />
            </AbsoluteFill>
          )}

          {scene.picture && (
            <div
              style={{
                position: 'absolute',
                top: 370,
                left: 52,
                right: 52,
                height: 510,
                borderRadius: 24,
                overflow: 'hidden',
                border: '4px solid rgba(124, 92, 255, 0.8)',
                boxShadow: '0 20px 56px rgba(0,0,0,0.65)',
                background: '#000',
                transform: `scale(${0.96 + 0.04 * enter})`,
                opacity: enter,
              }}>
              <OffthreadVideo
                src={staticFile(scene.picture)}
                style={{
                  width: '100%',
                  height: '100%',
                  objectFit: 'cover',
                  objectPosition: scene.objectPosition || '50% 40%',
                }}
                muted
              />
            </div>
          )}

          {hasSteps && (
            <div
              style={{
                position: 'absolute',
                top: scene.picture ? 915 : 420,
                left: 48,
                right: 112,
                display: 'flex',
                flexDirection: 'column',
                gap: 18,
              }}>
              {scene.steps.slice(0, 3).map((step, i, arr) => {
                const delay = Math.round(i * fps * 0.25);
                const stepEnter = spring({
                  frame: Math.max(0, frame - delay),
                  fps,
                  config: {damping: 18, stiffness: 140},
                });
                const focus = computeStepFocus(
                  frame,
                  scene.frames,
                  i,
                  arr.length,
                  scene.stepCues,
                  scene.activeStep,
                );
                const accent = i === 0 ? '#FFD044' : i === 1 ? '#76B900' : '#A78BFA';
                const isActive = focus > 0.5;
                const colonIdx = step.indexOf('：');
                const lead = colonIdx > 0 ? step.slice(0, colonIdx) : '';
                const body = colonIdx > 0 ? step.slice(colonIdx + 1) : step;
                return (
                  <div
                    key={i}
                    style={{
                      display: 'flex',
                      alignItems: 'center',
                      gap: 18,
                      background: isActive
                        ? 'rgba(24, 32, 50, 0.96)'
                        : 'rgba(18, 24, 38, 0.82)',
                      border: isActive
                        ? `2px solid ${accent}CC`
                        : '1px solid rgba(255,255,255,0.08)',
                      borderLeft: `8px solid ${accent}`,
                      borderRadius: 18,
                      padding: '20px 24px',
                      boxShadow: isActive
                        ? `0 0 24px ${accent}48, 0 12px 32px rgba(0,0,0,0.45)`
                        : '0 4px 12px rgba(0,0,0,0.2)',
                      opacity: stepEnter * (0.4 + 0.6 * focus),
                      transform: `translateX(${(1 - stepEnter) * -26}px) scale(${0.985 + 0.035 * focus})`,
                    }}>
                    <div
                      style={{
                        minWidth: 46,
                        height: 46,
                        borderRadius: '50%',
                        background: isActive ? accent : `${accent}26`,
                        color: isActive ? getAccentBadgeTextColor(accent) : accent,
                        fontWeight: 900,
                        fontSize: 28,
                        display: 'flex',
                        alignItems: 'center',
                        justifyContent: 'center',
                        flexShrink: 0,
                      }}>
                      {i + 1}
                    </div>
                    <div
                      style={{
                        fontSize: 40,
                        lineHeight: 1.28,
                        color: '#F8FAFC',
                        fontWeight: 800,
                        display: '-webkit-box',
                        WebkitLineClamp: 2,
                        WebkitBoxOrient: 'vertical',
                        overflow: 'hidden',
                      }}>
                      {lead && (
                        <span style={{color: accent, fontWeight: 900}}>
                          {lead}：
                        </span>
                      )}
                      {body}
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </AbsoluteFill>
      )}

      {/* Top Shorts Header Banner (Safe below status bar: top 96px) */}
      <div
        style={{
          position: 'absolute',
          top: 96,
          left: 48,
          right: 48,
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
          gap: 14,
          transform: `translateY(${(1 - enter) * -16}px)`,
          opacity: enter,
        }}>
        <div style={{display: 'flex', alignItems: 'center', gap: 12}}>
          <span
            style={{
              background: isInterview
                ? 'rgba(239, 68, 68, 0.94)'
                : isPresenter
                  ? 'linear-gradient(135deg, #7C5CFF, #5B3FD6)'
                  : 'rgba(118, 185, 0, 0.22)',
              border:
                !isInterview && !isPresenter
                  ? '2px solid rgba(118, 185, 0, 0.8)'
                  : 'none',
              color: !isInterview && !isPresenter ? '#C4F765' : '#FFFFFF',
              fontWeight: 900,
              fontSize: 28,
              padding: '8px 22px',
              borderRadius: 999,
              letterSpacing: 1,
            }}>
            {isInterview ? '● ' : ''}
            {scene.badge || '黃仁勳專訪精華'}
          </span>
          {scene.chapterNum && (
            <span
              style={{
                background: 'rgba(11, 15, 23, 0.9)',
                border: '2px solid rgba(255, 208, 68, 0.8)',
                color: '#FFD044',
                fontWeight: 900,
                fontSize: 26,
                padding: '7px 18px',
                borderRadius: 999,
              }}>
              {scene.chapterNum}
            </span>
          )}
        </div>
        <div
          style={{
            textAlign: 'center',
            fontSize: 54,
            fontWeight: 900,
            lineHeight: 1.22,
            color: '#FFFFFF',
            textShadow: '0 4px 20px rgba(0,0,0,0.9)',
            background: 'rgba(10, 14, 24, 0.72)',
            padding: '12px 26px',
            borderRadius: 16,
            borderBottom: '4px solid #FFD044',
          }}>
          {scene.title}
        </div>
      </div>

      {/* Mobile-First Traditional Chinese Captions (Safe above YouTube Shorts bottom UI & clear of right icons) */}
      {scene.captions?.map((cue, i) => (
        <Sequence
          key={i}
          from={cue.start}
          durationInFrames={Math.max(1, cue.frames)}
          layout="none">
          <div
            style={{
              position: 'absolute',
              left: 44,
              right: 118,
              bottom: 355,
              textAlign: 'center',
              display: 'flex',
              justifyContent: 'center',
            }}>
            <span
              style={{
                background: 'rgba(8, 11, 18, 0.9)',
                border: '2px solid rgba(255, 255, 255, 0.18)',
                borderRadius: 16,
                padding: '14px 24px',
                fontSize: 46,
                fontWeight: 800,
                lineHeight: 1.35,
                color: isInterview ? '#FFF5C0' : '#FFFFFF',
                textShadow: '0 3px 10px rgba(0,0,0,0.95)',
                boxShadow: '0 10px 30px rgba(0,0,0,0.55)',
              }}>
              {cue.text}
            </span>
          </div>
        </Sequence>
      ))}
    </AbsoluteFill>
  );
};

const SceneLayer: React.FC<{
  scene: Scene;
  from: number;
  music: string;
  gain: number;
  useMasterAudio: boolean;
  framework: FrameworkId;
  presenterIntro?: PresenterIntro | null;
  showSourceCredit?: boolean;
  mobileReadability?: MobileReadability | null;
}> = ({
  scene,
  from,
  music,
  gain,
  useMasterAudio,
  framework,
  presenterIntro,
  showSourceCredit = false,
  mobileReadability,
}) => {
  const frame = useCurrentFrame();
  const {fps, width, height} = useVideoConfig();
  if (height > width) {
    return (
      <VerticalSceneLayer
        scene={scene}
        from={from}
        music={music}
        gain={gain}
        useMasterAudio={useMasterAudio}
      />
    );
  }

  const isHD = width >= 1600;
  const s = isHD ? 1 : width / 1920;
  const mobileOn = mobileReadability?.enabled !== false;
  const mScale = mobileOn ? mobileReadability?.fontScale || 1.25 : 1;
  const maxBulletChars = mobileReadability?.maxBulletChars || 14;
  const headlinePx = mobileOn
    ? Math.max(mobileReadability?.minHeadlinePx || 64, Math.round(56 * s * mScale))
    : Math.round(44 * s);
  const bulletPx = mobileOn
    ? Math.max(mobileReadability?.minBulletPx || 44, Math.round(44 * s))
    : Math.round(32 * s);
  const subtitlePx = mobileOn
    ? Math.max(mobileReadability?.minSubtitlePx || 58, Math.round(46 * s * mScale))
    : Math.round(40 * s);
  const subtitleBottomPx = Math.round((mobileReadability?.subtitleBottomPx ?? 96) * s);
  const badgePx = mobileOn ? Math.max(30, Math.round(26 * s * mScale)) : Math.round(22 * s);
  const creditPx = mobileOn ? Math.max(32, Math.round(26 * s * mScale)) : Math.round(22 * s);
  const displaySourceCredit = (showSourceCredit || scene.showCredit) ? cleanSourceLabel(scene.credit) : '';

  const enter = spring({
    frame,
    fps,
    config: {damping: 20, stiffness: 140, mass: 0.8},
  });
  const fadeOut = interpolate(
    frame,
    [Math.max(0, scene.frames - 8), scene.frames],
    [1, 0.85],
    {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'},
  );

  const photo = scene.kind === 'photo';
  const isInterview = scene.kind === 'interview';
  const isPresenter = scene.kind === 'presenter';
  const isDiagram = scene.kind === 'diagram';
  const keyMessages = getKeyMessages(scene, maxBulletChars);
  const globalFrame = from + frame;
  const showIntroPresenter = Boolean(
    presenterIntro?.video &&
      presenterIntro.frames > 0 &&
      globalFrame < presenterIntro.frames,
  );
  const introOpacity =
    showIntroPresenter && presenterIntro
      ? interpolate(
          globalFrame,
          [Math.max(0, presenterIntro.frames - 10), presenterIntro.frames],
          [1, 0],
          {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'},
        )
      : 0;

  const mediaStyle: React.CSSProperties = {
    width: '100%',
    height: '100%',
    objectFit: scene.framing || 'cover',
  };

  const theme = FRAMEWORK_THEMES[framework] ?? FRAMEWORK_THEMES.editorial_split;
  const isPaper = framework === 'paper_editorial';
  const isCinemaDeck = theme.layout === 'deck';
  const isFramedClip = !isPresenter && !isDiagram;
  const hasFramedPerimeter =
    framework === 'poster_yellow' || framework === 'gallery_red' || framework === 'sky_social';

  const renderFramedMedia = (borderColor: string, radius = 18, showBottomScrim = false, boxShadow?: string) => (
    <div
      style={{
        width: '100%',
        aspectRatio: '16 / 9',
        borderRadius: Math.round(radius * s),
        overflow: 'hidden',
        border: `${Math.round(3 * s)}px solid ${borderColor}`,
        boxShadow: boxShadow ?? theme.frameShadow,
        background: '#000',
        position: 'relative',
      }}>
      {scene.picture &&
        (photo ? (
          <Img src={staticFile(scene.picture)} style={mediaStyle} />
        ) : (
          <OffthreadVideo
            src={staticFile(scene.picture)}
            style={mediaStyle}
            muted={useMasterAudio || !isInterview}
          />
        ))}
      {showBottomScrim && (
        <div
          style={{
            position: 'absolute',
            left: 0,
            right: 0,
            bottom: 0,
            height: '22%',
            background:
              'linear-gradient(180deg, rgba(8,11,18,0) 0%, rgba(8,11,18,0.68) 100%)',
            pointerEvents: 'none',
          }}
        />
      )}
    </div>
  );

  const renderKeyCards = (compact = false) => (
    <div
      style={{
        display: 'flex',
        flexDirection: compact ? 'row' : 'column',
        gap: Math.round((compact ? 20 : 18) * s),
        marginTop: Math.round(6 * s),
      }}>
      {keyMessages.map((step, i) => {
        const delay = Math.round(i * fps * 0.25);
        const stepEnter = spring({
          frame: Math.max(0, frame - delay),
          fps,
          config: {damping: 18, stiffness: 130},
        });
        const focus = computeStepFocus(
          frame,
          scene.frames,
          i,
          keyMessages.length,
          scene.stepCues,
          scene.activeStep,
        );
        const isActive = focus > 0.5;
        const colonIdx = step.indexOf('：');
        const lead = colonIdx > 0 ? step.slice(0, colonIdx) : '';
        const body = colonIdx > 0 ? step.slice(colonIdx + 1) : step;
        const accent = theme.accents[i % theme.accents.length];
        const cardBorder = isActive
          ? `${Math.round(2 * s)}px solid ${theme.cardActiveBorder || `${accent}CC`}`
          : `${Math.round(1 * s)}px solid ${theme.cardInactiveBorder}`;
        const cardShadow = isActive
          ? theme.cardActiveShadow ||
            (isPaper
              ? `0 0 ${Math.round(22 * s)}px ${accent}3A, 0 ${Math.round(10 * s)}px ${Math.round(26 * s)}px rgba(15, 23, 42, 0.16)`
              : `0 0 ${Math.round(24 * s)}px ${accent}48, 0 ${Math.round(12 * s)}px ${Math.round(32 * s)}px rgba(0, 0, 0, 0.42)`)
          : theme.cardInactiveShadow;
        return (
          <div
            key={i}
            style={{
              flex: compact ? '1 1 0' : undefined,
              minWidth: 0,
              display: 'flex',
              alignItems: 'center',
              gap: Math.round(16 * s),
              background: isActive ? theme.cardActiveBg : theme.cardInactiveBg,
              border: cardBorder,
              borderLeft: `${Math.round(8 * s)}px solid ${accent}`,
              borderRadius: Math.round(14 * s),
              padding: `${Math.round((compact ? 18 : 20) * s)}px ${Math.round(22 * s)}px`,
              boxShadow: cardShadow,
              opacity: stepEnter * (0.4 + 0.6 * focus),
              transform: `translateY(${(1 - stepEnter) * 14}px) scale(${0.985 + 0.035 * focus})`,
            }}>
            <div
              style={{
                minWidth: Math.round(46 * s),
                height: Math.round(46 * s),
                borderRadius: '50%',
                background: isActive ? accent : `${accent}26`,
                color: isActive ? getAccentBadgeTextColor(accent, framework) : accent,
                fontWeight: 900,
                fontSize: Math.round(28 * s),
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                flexShrink: 0,
              }}>
              {i + 1}
            </div>
            <div
              style={{
                fontSize: compact ? Math.max(36, Math.round(38 * s)) : bulletPx,
                lineHeight: 1.24,
                color: theme.cardColor,
                fontWeight: 800,
                display: '-webkit-box',
                WebkitLineClamp: 2,
                WebkitBoxOrient: 'vertical',
                overflow: 'hidden',
                wordBreak: 'break-word',
              }}>
              {lead && (
                <span style={{color: accent, fontWeight: 900}}>{lead}：</span>
              )}
              {body}
            </div>
          </div>
        );
      })}
    </div>
  );

  return (
    <AbsoluteFill style={{opacity: fadeOut}}>
      {!useMasterAudio && music && !isInterview && Boolean(scene.audio) && (
        <Audio
          src={staticFile(music)}
          startFrom={from}
          volume={f => narratorMusicVolume(f, scene.frames, gain)}
        />
      )}
      {!useMasterAudio && scene.audio && <Audio src={staticFile(scene.audio)} />}

      {/* 1. Explicit Presenter Scene */}
      {isPresenter && scene.picture && (
        <AbsoluteFill>
          <OffthreadVideo
            src={staticFile(scene.picture)}
            style={mediaStyle}
            muted
          />
          <div
            style={{
              position: 'absolute',
              left: 0,
              right: 0,
              bottom: 0,
              height: Math.round(280 * s),
              background:
                'linear-gradient(180deg, rgba(8,11,18,0) 0%, rgba(8,11,18,0.72) 65%, rgba(8,11,18,0.92) 100%)',
              pointerEvents: 'none',
            }}
          />
        </AbsoluteFill>
      )}

      {/* 2. Framed Referenced Video Layouts (Tightened 86%-width Dark-Mode Quote Clips) */}
      {isFramedClip && isInterview && (
        <AbsoluteFill
          style={{
            background:
              'radial-gradient(circle at 50% 24%, #1E1B2E 0%, #0D111A 58%, #07090F 100%)',
          }}>
          <div
            style={{
              position: 'absolute',
              top: 0,
              left: 0,
              right: 0,
              height: Math.round(6 * s),
              background: 'linear-gradient(90deg, #DC2626 0%, #F59E0B 55%, #FACC15 100%)',
            }}
          />
          <div
            style={{
              position: 'absolute',
              top: Math.round(16 * s),
              left: Math.round(44 * s),
              right: Math.round(44 * s),
              height: Math.round(56 * s),
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              gap: Math.round(14 * s),
              transform: `translateY(${(1 - enter) * -8}px)`,
              opacity: enter,
            }}>
            {scene.chapterNum && (
              <span
                style={{
                  background: '#DC2626',
                  color: '#FFFFFF',
                  fontWeight: 900,
                  fontSize: badgePx,
                  padding: `${Math.round(5 * s)}px ${Math.round(16 * s)}px`,
                  borderRadius: Math.round(999 * s),
                  letterSpacing: 1.1,
                  flexShrink: 0,
                }}>
                ● {scene.chapterNum}
              </span>
            )}
            <span
              style={{
                fontSize: Math.round(38 * s),
                fontWeight: 900,
                color: '#FFFFFF',
                textShadow: '0 4px 16px rgba(0,0,0,0.65)',
                whiteSpace: 'nowrap',
                overflow: 'hidden',
                textOverflow: 'ellipsis',
              }}>
              {scene.title}
            </span>
          </div>

          <div
            style={{
              position: 'absolute',
              top: Math.round(80 * s),
              left: 0,
              right: 0,
              display: 'flex',
              flexDirection: 'column',
              alignItems: 'center',
              gap: Math.round(8 * s),
              transform: `scale(${0.97 + 0.03 * enter})`,
              opacity: enter,
            }}>
            <div style={{width: '86%'}}>
              {renderFramedMedia('rgba(220, 38, 38, 0.85)', 16, true, '0 22px 60px rgba(0,0,0,0.65)')}
            </div>
            {displaySourceCredit && (
              <div
                style={{
                  width: '86%',
                  display: 'flex',
                  justifyContent: 'flex-start',
                  color: '#E2E8F0',
                  fontSize: creditPx,
                  fontWeight: 700,
                  padding: `0 ${Math.round(6 * s)}px`,
                }}>
                <span>{displaySourceCredit}</span>
              </div>
            )}
          </div>
        </AbsoluteFill>
      )}

      {isFramedClip && !isInterview && (
        <AbsoluteFill
          style={{
            background: theme.bg,
          }}>
          {theme.blurBackdrop && scene.picture && !photo && (
            <AbsoluteFill style={{opacity: 0.12, filter: 'blur(18px)'}}>
              <OffthreadVideo
                src={staticFile(scene.picture)}
                style={{width: '100%', height: '100%', objectFit: 'cover'}}
                muted
              />
            </AbsoluteFill>
          )}
          <FrameworkDecorOverlay decor={theme.decor} s={s} />
          {theme.barHeight > 0 && (
            <div
              style={{
                position: 'absolute',
                top: 0,
                left: 0,
                right: 0,
                height: Math.round(theme.barHeight * s),
                background: theme.bar,
              }}
            />
          )}

          {isCinemaDeck ? (
            <div
              style={{
                position: 'absolute',
                top: Math.round(28 * s),
                left: Math.round(56 * s),
                right: Math.round(56 * s),
                bottom: Math.round(206 * s),
                display: 'flex',
                flexDirection: 'column',
                alignItems: 'center',
                justifyContent: 'space-between',
                gap: Math.round(16 * s),
              }}>
              <div
                style={{
                  width: '54%',
                  display: 'flex',
                  flexDirection: 'column',
                  gap: Math.round(8 * s),
                  transform: `scale(${0.97 + 0.03 * enter})`,
                  opacity: enter,
                }}>
                {renderFramedMedia(theme.frameBorderColor, theme.frameRadius)}
                {displaySourceCredit && (
                  <div
                    style={{
                      display: 'flex',
                      justifyContent: 'flex-start',
                      color: theme.creditColor,
                      fontSize: creditPx,
                      fontWeight: 700,
                      padding: `0 ${Math.round(6 * s)}px`,
                    }}>
                    <span>{displaySourceCredit}</span>
                  </div>
                )}
              </div>
              <div
                style={{
                  width: '100%',
                  display: 'flex',
                  flexDirection: 'column',
                  gap: Math.round(12 * s),
                }}>
                <div
                  style={{
                    fontSize: Math.round(48 * s),
                    fontWeight: 900,
                    color: theme.titleColor,
                    textAlign: 'center',
                  }}>
                  {scene.title}
                </div>
                {renderKeyCards(true)}
              </div>
            </div>
          ) : (
            <div
              style={{
                position: 'absolute',
                top: Math.round((hasFramedPerimeter ? 38 : 30) * s),
                left: Math.round((framework === 'poster_yellow' ? 60 : hasFramedPerimeter ? 56 : 48) * s),
                right: Math.round((framework === 'poster_yellow' ? 60 : hasFramedPerimeter ? 56 : 48) * s),
                bottom: Math.round(212 * s),
                display: 'flex',
                flexDirection: theme.layout === 'reverse' ? 'row-reverse' : 'row',
                gap: Math.round(40 * s),
                alignItems: 'center',
              }}>
              <div
                style={{
                  flex: '1 1 52%',
                  minWidth: 0,
                  display: 'flex',
                  flexDirection: 'column',
                  gap: Math.round(16 * s),
                  transform: `translateY(${(1 - enter) * 16}px)`,
                  opacity: enter,
                }}>
                <div style={{display: 'flex', alignItems: 'center', gap: Math.round(12 * s)}}>
                  {scene.chapterNum && (
                    <span
                      style={{
                        background: theme.chipBg,
                        color: theme.chipColor,
                        border: theme.chipBorder,
                        fontWeight: 800,
                        fontSize: badgePx,
                        padding: `${Math.round(6 * s)}px ${Math.round(18 * s)}px`,
                        borderRadius: Math.round(999 * s),
                        letterSpacing: 1.1,
                      }}>
                      {scene.chapterNum}
                    </span>
                  )}
                  <span
                    style={{
                      background: theme.badgeBg,
                      border: `${Math.round(2 * s)}px solid ${theme.badgeBorder}`,
                      color: theme.badgeColor,
                      fontWeight: 800,
                      fontSize: badgePx,
                      padding: `${Math.round(5 * s)}px ${Math.round(16 * s)}px`,
                      borderRadius: Math.round(999 * s),
                    }}>
                    {isInterview
                      ? scene.badge || '原音精華'
                      : scene.badge || '重點解析'}
                  </span>
                </div>

                <div
                  style={{
                    fontSize: headlinePx,
                    fontWeight: 900,
                    lineHeight: mobileOn ? 1.16 : 1.24,
                    color: theme.titleColor,
                    textShadow: theme.titleShadow,
                    display: '-webkit-box',
                    WebkitLineClamp: 2,
                    WebkitBoxOrient: 'vertical',
                    overflow: 'hidden',
                  }}>
                  {scene.title}
                </div>

                {renderKeyCards(false)}
              </div>

              <div
                style={{
                  flex: '0 0 46%',
                  display: 'flex',
                  flexDirection: 'column',
                  gap: Math.round(10 * s),
                  transform: `scale(${0.96 + 0.04 * enter})`,
                  opacity: enter,
                }}>
                {renderFramedMedia(theme.frameBorderColor, theme.frameRadius)}
                {displaySourceCredit && (
                  <div
                    style={{
                      display: 'flex',
                      justifyContent: 'flex-start',
                      alignItems: 'center',
                      color: theme.creditColor,
                      fontSize: creditPx,
                      fontWeight: 700,
                      padding: `0 ${Math.round(6 * s)}px`,
                    }}>
                    <span>{displaySourceCredit}</span>
                  </div>
                )}
              </div>
            </div>
          )}
        </AbsoluteFill>
      )}

      {/* 3. Diagram mode */}
      {isDiagram && (
        <AbsoluteFill
          style={{
            background: theme.bg,
          }}>
          <FrameworkDecorOverlay decor={theme.decor} s={s} />
          <div
            style={{
              position: 'absolute',
              left: Math.round(68 * s),
              top: Math.round(52 * s),
              fontWeight: 900,
              fontSize: Math.round(44 * s),
              color: theme.diagramTitleColor,
            }}>
            {scene.title}
          </div>
          <div
            style={{
              position: 'absolute',
              inset: `${Math.round(150 * s)}px ${Math.round(75 * s)}px ${Math.round(212 * s)}px`,
              display: 'flex',
              flexWrap: 'wrap',
              alignItems: 'center',
              justifyContent: 'center',
              gap: Math.round(24 * s),
            }}>
            {keyMessages.map((step, i) => (
              <div
                key={i}
                style={{
                  border: `2px solid ${theme.diagramCardBorder}`,
                  background: theme.diagramCardBg,
                  color: theme.diagramCardText,
                  borderRadius: Math.round(14 * s),
                  padding: `${Math.round(20 * s)}px ${Math.round(26 * s)}px`,
                  fontSize: Math.round(30 * s),
                  fontWeight: 700,
                  maxWidth: Math.round(420 * s),
                }}>
                {step}
              </div>
            ))}
          </div>
        </AbsoluteFill>
      )}

      {/* Opening Virtual Presenter Overlay (first X seconds) */}
      {showIntroPresenter && presenterIntro && (
        <AbsoluteFill style={{opacity: introOpacity}}>
          <OffthreadVideo
            src={staticFile(presenterIntro.video)}
            startFrom={from}
            style={{width: '100%', height: '100%', objectFit: 'cover'}}
            muted
          />
          <div
            style={{
              position: 'absolute',
              left: 0,
              right: 0,
              bottom: 0,
              height: Math.round(300 * s),
              background:
                'linear-gradient(180deg, rgba(8,11,18,0) 0%, rgba(8,11,18,0.74) 65%, rgba(8,11,18,0.92) 100%)',
              pointerEvents: 'none',
            }}
          />
          <div
            style={{
              position: 'absolute',
              left: Math.round(54 * s),
              top: Math.round(44 * s),
              display: 'flex',
              flexDirection: 'column',
              gap: Math.round(10 * s),
            }}>
            <span
              style={{
                alignSelf: 'flex-start',
                background: 'linear-gradient(135deg, #7C5CFF, #5B3FD6)',
                color: '#fff',
                fontWeight: 800,
                fontSize: Math.round(22 * s),
                padding: `${Math.round(6 * s)}px ${Math.round(16 * s)}px`,
                borderRadius: Math.round(999 * s),
              }}>
              虛擬講者導讀 · INTRO
            </span>
            <div
              style={{
                background: 'rgba(11, 15, 23, 0.84)',
                borderLeft: `${Math.round(6 * s)}px solid #FFD044`,
                padding: `${Math.round(14 * s)}px ${Math.round(24 * s)}px`,
                borderRadius: Math.round(10 * s),
                fontWeight: 900,
                fontSize: Math.round(36 * s),
                color: '#FFD044',
                boxShadow: '0 8px 28px rgba(0,0,0,0.45)',
                maxWidth: Math.round(960 * s),
              }}>
              {presenterIntro.title || scene.title}
            </div>
          </div>
        </AbsoluteFill>
      )}

      {/* Top overlay title badge for explicit Presenter scene */}
      {isPresenter && (
        <div
          style={{
            position: 'absolute',
            left: Math.round(54 * s),
            top: Math.round(44 * s),
            display: 'flex',
            flexDirection: 'column',
            gap: Math.round(10 * s),
            transform: `translateY(${(1 - enter) * -14}px)`,
            opacity: enter,
          }}>
          <div style={{display: 'flex', alignItems: 'center', gap: Math.round(12 * s)}}>
            <span
              style={{
                background: 'linear-gradient(135deg, #7C5CFF, #5B3FD6)',
                color: '#fff',
                fontWeight: 800,
                fontSize: Math.round(22 * s),
                padding: `${Math.round(6 * s)}px ${Math.round(16 * s)}px`,
                borderRadius: Math.round(999 * s),
              }}>
              {scene.badge || '虛擬講者導讀'}
            </span>
          </div>
          <div
            style={{
              background: 'rgba(11, 15, 23, 0.84)',
              borderLeft: `${Math.round(6 * s)}px solid #FFD044`,
              padding: `${Math.round(14 * s)}px ${Math.round(24 * s)}px`,
              borderRadius: Math.round(10 * s),
              fontWeight: 900,
              fontSize: Math.round(36 * s),
              color: '#FFD044',
              boxShadow: '0 8px 28px rgba(0,0,0,0.45)',
            }}>
            {scene.title}
          </div>
        </div>
      )}

      {/* Traditional Chinese Captions */}
      {scene.captions?.map((cue, i) => (
        <Sequence
          key={i}
          from={cue.start}
          durationInFrames={Math.max(1, cue.frames)}
          layout="none">
          <div
            style={{
              position: 'absolute',
              left: Math.round((mobileOn ? 48 : 70) * s),
              right: Math.round((mobileOn ? 48 : 70) * s),
              bottom: subtitleBottomPx,
              textAlign: 'center',
              display: 'flex',
              justifyContent: 'center',
            }}>
            <span
              style={{
                background: mobileOn ? 'rgba(8, 11, 18, 0.94)' : 'rgba(8, 11, 18, 0.88)',
                border: mobileOn
                  ? '2px solid rgba(255, 255, 255, 0.22)'
                  : '1px solid rgba(255, 255, 255, 0.14)',
                borderRadius: Math.round(14 * s),
                padding: `${Math.round((mobileOn ? 12 : 10) * s)}px ${Math.round((mobileOn ? 28 : 24) * s)}px`,
                fontSize: subtitlePx,
                fontWeight: mobileOn ? 800 : 700,
                lineHeight: 1.28,
                color: isInterview ? '#FFF5C0' : '#FFFFFF',
                textShadow: '0 2px 10px rgba(0,0,0,0.95)',
                boxShadow: '0 8px 28px rgba(0,0,0,0.55)',
                maxWidth: '100%',
              }}>
              {cue.text}
            </span>
          </div>
        </Sequence>
      ))}
    </AbsoluteFill>
  );
};

function Summary({
  scenes,
  music,
  gain,
  masterAudio,
  framework = 'editorial_split',
  presenterIntro,
  showProgressBar,
  showSourceCredit = false,
  mobileReadability,
}: Props) {
  const frame = useCurrentFrame();
  const {durationInFrames, width, height} = useVideoConfig();
  const theme = FRAMEWORK_THEMES[framework] ?? FRAMEWORK_THEMES.editorial_split;
  const isVertical = height > width;
  const useMasterAudio = Boolean(masterAudio);
  let cursor = 0;

  return (
    <AbsoluteFill
      style={{
        background: theme.rootBg,
        color: '#fff',
        fontFamily: FONT_STACK,
      }}>
      {masterAudio && <Audio src={staticFile(masterAudio)} />}
      {scenes.map((rawScene, index) => {
        const isIv = rawScene.kind === 'interview';
        const scene: Scene = {
          ...rawScene,
          chapterNum: sanitizeChapterPill(rawScene.chapterNum, isIv),
          badge: sanitizeViewerBadge(rawScene.badge, isIv),
          title: sanitizeViewerTitle(rawScene.title),
        };
        const safePresenterIntro = presenterIntro
          ? {...presenterIntro, title: sanitizeViewerTitle(presenterIntro.title)}
          : presenterIntro;
        const from = cursor;
        cursor += scene.frames;
        return (
          <Sequence key={index} from={from} durationInFrames={scene.frames}>
            <SceneLayer
              scene={scene}
              from={from}
              music={music}
              gain={gain}
              useMasterAudio={useMasterAudio}
              framework={framework}
              presenterIntro={safePresenterIntro}
              showSourceCredit={showSourceCredit}
              mobileReadability={mobileReadability}
            />
          </Sequence>
        );
      })}
      {showProgressBar && durationInFrames > 1 && (
        <div
          style={{
            position: 'absolute',
            left: 0,
            right: 0,
            ...(isVertical ? {top: 0, height: 8} : {bottom: 0, height: 6}),
            background: 'rgba(255,255,255,0.14)',
          }}>
          <div
            style={{
              height: '100%',
              width: `${Math.min(100, (frame / durationInFrames) * 100)}%`,
              background: theme.progressBar,
            }}
          />
        </div>
      )}
    </AbsoluteFill>
  );
}

registerRoot(() => (
  <Composition
    id="VideoSummaryStudio"
    component={Summary}
    fps={30}
    width={1920}
    height={1080}
    durationInFrames={1}
    defaultProps={{
      scenes: [],
      frames: 1,
      music: '',
      gain: 0,
      masterAudio: '',
      fps: 24,
      width: 1920,
      height: 1080,
      framework: 'editorial_split',
      presenterIntro: null,
      showProgressBar: true,
      showSourceCredit: false,
      mobileReadability: {
        enabled: true,
        fontScale: 1.25,
        minHeadlinePx: 64,
        minBodyPx: 34,
        minBulletPx: 44,
        maxBulletChars: 14,
        minSubtitlePx: 58,
        subtitleBottomPx: 96,
      },
    }}
    calculateMetadata={({props}) => ({
      durationInFrames: Math.max(1, props.frames || 1),
      fps: props.fps || 24,
      width: props.width || 1920,
      height: props.height || 1080,
    })}
  />
));
