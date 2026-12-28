export const THEME = {
  bg: "#070D19",
  bgDeep: "#04070F",
  amber: "#F59E0B",
  amberBright: "#FDB800",
  amberSoft: "#FCD34D",
  ink: "#141210",
  crimson: "#EF4444",
  crimsonSoft: "#FCA5A5",
  cyan: "#38BDF8",
  emerald: "#10B981",
  rose: "#F472B6",
  surface: "rgba(13, 21, 38, 0.92)",
  surfaceDark: "rgba(7, 13, 25, 0.94)",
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
  top: 132,
  subtitleBottom: 454,
};

export const ASSET_PREFIX = "haircut-sleep-short-d1bc426a";
