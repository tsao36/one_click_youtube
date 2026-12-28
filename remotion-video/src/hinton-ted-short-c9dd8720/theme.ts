export const THEME = {
  bg: "#090B12",
  bgDeep: "#04060B",
  yellow: "#FDB800",
  yellowBright: "#FFD000",
  ink: "#141210",
  crimson: "#EF4444",
  crimsonSoft: "#FCA5A5",
  cyan: "#38BDF8",
  emerald: "#10B981",
  surface: "rgba(15, 20, 32, 0.94)",
  surfaceLight: "#FFFFFF",
  text: "#F8FAFC",
  muted: "#CBD5E1",
};

export const FONT_DISPLAY = "'GenYoMin', 'Microsoft JhengHei', sans-serif";
export const FONT_SANS = "'OpenHuninn', 'Microsoft JhengHei', sans-serif";

// True 9:16 YouTube Shorts Safe Zone (1080x1920):
// - Right >= 156px clears Like / Comment / Share / Remix buttons
// - Bottom >= 450px clears channel handle + title + Related Video pill
export const SAFE = {
  left: 52,
  right: 156,
  contentWidth: 1080 - 52 - 156, // 872px
  top: 136,
  subtitleBottom: 452,
};

export const ASSET_PREFIX = "hinton-ted-short-c9dd8720";
