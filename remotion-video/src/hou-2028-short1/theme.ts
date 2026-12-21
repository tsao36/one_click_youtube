export const THEME = {
  bg: "#070B12",
  bgElevated: "#0D131F",
  surface: "rgba(12, 19, 34, 0.90)",
  surfaceDeep: "rgba(7, 11, 18, 0.95)",
  border: "#25334C",

  textPrimary: "#F8FAFC",
  textSecondary: "#E2E8F0",
  textMuted: "#CBD5E1",

  crimson: "#EF4444",
  crimsonSoft: "#FCA5A5",
  orange: "#F97316",
  orangeSoft: "#FED7AA",
  amber: "#FACC15",
  gold: "#FACC15",
  cyan: "#22D3EE",
  cyanSoft: "#A5F3FC",
  blue: "#3B82F6",
  emerald: "#10B981",
};

export const FONT_DISPLAY = "'GenYoMin', 'NotoSerifTC', 'Microsoft JhengHei', serif";
export const FONT_SANS = "'OpenHuninn', 'Microsoft JhengHei', sans-serif";
export const FONT_MONO = "'OpenHuninn', monospace";

// YouTube Shorts 9:16 (1080x1920) Safe Zones:
// Protects top chrome, right-side action buttons (like/comment/share), and bottom title/channel bar.
export const SAFE = {
  width: 1080,
  height: 1920,
  progressTop: 108,
  top: 148,
  bottom: 385,
  left: 54,
  right: 172,
  contentWidth: 1080 - 54 - 172, // 854px
};
