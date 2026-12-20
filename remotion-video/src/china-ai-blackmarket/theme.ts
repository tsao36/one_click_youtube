export const THEME = {
  bg: "#070B12",
  bgElevated: "#0C121E",
  surface: "#11192A",
  surfaceDark: "#0A0F1A",
  surfaceHighlight: "#19253D",
  border: "#25344E",
  borderLight: "#3B5074",

  textPrimary: "#F8FAFC",
  textSecondary: "#E2E8F0",
  textMuted: "#94A3B8",

  crimson: "#EF4444",
  crimsonSoft: "rgba(239, 68, 68, 0.22)",
  crimsonBorder: "rgba(239, 68, 68, 0.72)",

  orange: "#F97316",
  orangeSoft: "rgba(249, 115, 22, 0.22)",
  orangeBorder: "rgba(249, 115, 22, 0.72)",

  amber: "#FACC15",
  amberSoft: "rgba(250, 204, 21, 0.18)",
  amberBorder: "rgba(250, 204, 21, 0.70)",

  cyan: "#22D3EE",
  cyanSoft: "rgba(34, 211, 238, 0.18)",
  cyanBorder: "rgba(34, 211, 238, 0.70)",

  blue: "#3B82F6",
  blueSoft: "rgba(59, 130, 246, 0.20)",
  blueBorder: "rgba(59, 130, 246, 0.70)",

  emerald: "#10B981",
  emeraldSoft: "rgba(16, 185, 129, 0.18)",
  emeraldBorder: "rgba(16, 185, 129, 0.70)",
};

export const FONT_SANS =
  "'Microsoft JhengHei', 'Noto Sans TC', 'PingFang TC', 'OpenHuninn', system-ui, sans-serif";
export const FONT_DISPLAY =
  "'GenYoMin', 'NotoSerifTC', 'Microsoft JhengHei', serif";
export const FONT_MONO =
  "'JetBrains Mono', 'Fira Code', 'Consolas', ui-monospace, monospace";

// Mobile-First Large-Font Layout Constants (1920x1080 canvas)
// Strict rules: Headline >= 64px, Body/Tags/Axes >= 34px, Subtitles >= 58px, ZERO <28px text.
export const LAYOUT = {
  width: 1920,
  height: 1080,
  padX: 64,
  headerTop: 26,
  stageTop: 186,
  stageBottom: 148,
  subtitleBottom: 26,
};
