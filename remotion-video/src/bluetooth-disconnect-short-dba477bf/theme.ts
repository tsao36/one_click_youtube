export const THEME = {
  bg: "#050A14",
  bgDeep: "#030711",
  surface: "rgba(10, 18, 34, 0.94)",
  surfaceStrong: "rgba(7, 13, 25, 0.97)",
  border: "rgba(56, 189, 248, 0.38)",
  cyan: "#38BDF8",
  cyanSoft: "#BAE6FD",
  emerald: "#34D399",
  emeraldSoft: "#A7F3D0",
  gold: "#FFD000",
  goldSoft: "#FEF08A",
  coral: "#FB7185",
  crimson: "#EF4444",
  orange: "#FF5A1F",
  text: "#F8FAFC",
  muted: "#CBD5E1",
};

export const FONT_DISPLAY = "'GenYoMin', 'Microsoft JhengHei', sans-serif";
export const FONT_SANS = "'OpenHuninn', 'Microsoft JhengHei', sans-serif";

// True 9:16 YouTube Shorts Safe Zone:
// - Right >= 148px clears Like / Comment / Share / Remix buttons
// - Bottom >= 430px clears channel handle + title + Related Video link pill
export const SAFE = {
  left: 52,
  right: 148,
  contentWidth: 1080 - 52 - 148, // 880px
  top: 148,
  subtitleBottom: 430,
};

export const ASSET_PREFIX = "bluetooth-disconnect-short-dba477bf";
