export const THEME = {
  bg: "#060A0E",
  surface: "rgba(9, 15, 22, 0.88)",
  surfaceDeep: "rgba(6, 10, 14, 0.94)",
  gold: "#FACC15",
  amber: "#F59E0B",
  jade: "#10B981",
  jadeGlow: "#34D399",
  crimson: "#EF4444",
  crimsonSoft: "#FCA5A5",
  textPrimary: "#F8FAFC",
  textMuted: "#CBD5E1",
};

export const FONT_DISPLAY = "'GenYoMin', 'NotoSerifTC', serif";
export const FONT_SANS = "'OpenHuninn', 'Microsoft JhengHei', sans-serif";
export const FONT_MONO = "'OpenHuninn', monospace";

// YouTube Shorts 9:16 (1080x1920) Safe Zones:
// Protects top chrome, right-side action buttons (like/comment/share), and bottom title/channel bar.
export const SAFE = {
  width: 1080,
  height: 1920,
  progressTop: 108,
  top: 155,
  bottom: 385,
  left: 54,
  right: 172,
  contentWidth: 1080 - 54 - 172, // 854px
};
