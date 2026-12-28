export const THEME = {
  bg: "#050B16",        // Deep Caribbean ocean midnight blue
  bgSoft: "#0B1629",    // Tactical radar navy
  surface: "rgba(11, 22, 41, 0.90)",
  surfaceStrong: "rgba(6, 12, 24, 0.95)",
  border: "rgba(148, 163, 184, 0.28)",
  radar: "#FF5A1F",     // Military radar orange-red (primary alert accent)
  radarSoft: "#FF8A5B",
  amber: "#F59E0B",     // Strategic highlight gold
  amberSoft: "#FCD34D",
  cyan: "#38BDF8",      // Maritime / telemetry cyan
  cyanSoft: "#7DD3FC",
  emerald: "#10B981",   // Positive / safe / asset-preservation green
  red: "#EF4444",       // High-threat crimson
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
  subtitleBottom: 96, // ~8.9% safe margin above mobile YouTube progress bar
};

/** Mobile-First 1920x1080 font-size floor (1.25x scale) */
export const FONT_SIZE = {
  heroMetric: 108, // 84-112px
  headline: 68,    // >= 64px
  subHeadline: 50,
  cardTitle: 44,   // summary cards >= 44px
  body: 36,        // >= 34px
  badge: 32,       // >= 32px
  subtitle: 58,    // >= 58px
};
