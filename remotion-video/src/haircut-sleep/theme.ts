export const THEME = {
  bg: "#070D19",
  bgSoft: "#0E1729",
  surface: "rgba(15, 23, 42, 0.88)",
  surfaceStrong: "rgba(9, 15, 28, 0.94)",
  border: "rgba(148, 163, 184, 0.28)",
  amber: "#F59E0B",
  amberSoft: "#FCD34D",
  emerald: "#10B981",
  emeraldSoft: "#34D399",
  rose: "#F472B6",
  roseSoft: "#F9A8D4",
  cyan: "#38BDF8",
  red: "#EF4444",
  slate: "#64748B",
  text: "#F8FAFC",
  textMuted: "#CBD5E1",
};

export const FONT_SANS =
  "'OpenHuninn', 'Microsoft JhengHei UI', 'PingFang TC', sans-serif";
export const FONT_SERIF = "'GenYoMin', 'NotoSerifTC', serif";
export const FONT_MONO = "'Consolas', 'Courier New', monospace";

export const LAYOUT = {
  width: 1920,
  height: 1080,
  padX: 72,
  topRailH: 82,
  subtitleBottom: 92, // 8.5% safe distance above mobile YouTube progress bar
};

/** Safe font-size floor for Mobile-First 1920x1080 design */
export const FONT_SIZE = {
  heroMetric: 108, // 84-112px
  headline: 68, // >= 64px
  subHeadline: 50,
  cardTitle: 44, // summary cards >= 44px
  body: 36, // >= 34px
  badge: 32, // >= 32px
  subtitle: 58, // >= 58px
};
