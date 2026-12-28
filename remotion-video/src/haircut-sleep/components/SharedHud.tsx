import React from "react";
import {
  AbsoluteFill,
  Img,
  Loop,
  OffthreadVideo,
  interpolate,
  spring,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import { FONT_MONO, FONT_SANS, FONT_SIZE, LAYOUT, THEME } from "../theme";

export interface SubtitleItem {
  index: number;
  sceneId: number;
  actId: string;
  text: string;
  startFrame: number;
  endFrame: number;
}

export interface SceneWindow {
  sceneId: number;
  startFrame: number;
  endFrame: number;
  localStart: number;
  localEnd: number;
  durationFrames: number;
  callout: string;
}

export const NeuralBackdrop: React.FC<{ accent?: string; warm?: boolean }> = ({
  accent = THEME.cyan,
  warm = false,
}) => {
  const frame = useCurrentFrame();
  const sweepY = ((frame * 2.0) % 1260) - 160;
  const orbX1 = 360 + Math.sin(frame * 0.014) * 90;
  const orbY1 = 240 + Math.cos(frame * 0.011) * 50;
  const orbX2 = 1520 + Math.cos(frame * 0.012) * 80;
  const orbY2 = 760 + Math.sin(frame * 0.015) * 60;

  return (
    <AbsoluteFill style={{ backgroundColor: THEME.bg, overflow: "hidden" }}>
      {/* Soft bokeh depth orbs */}
      <div
        style={{
          position: "absolute",
          left: orbX1 - 320,
          top: orbY1 - 320,
          width: 640,
          height: 640,
          borderRadius: "50%",
          background: `radial-gradient(circle, ${warm ? THEME.amber : accent}22 0%, transparent 68%)`,
          filter: "blur(24px)",
        }}
      />
      <div
        style={{
          position: "absolute",
          left: orbX2 - 360,
          top: orbY2 - 360,
          width: 720,
          height: 720,
          borderRadius: "50%",
          background: `radial-gradient(circle, ${accent}1F 0%, transparent 70%)`,
          filter: "blur(28px)",
        }}
      />
      {/* Crisp subtle telemetry grid */}
      <div
        style={{
          position: "absolute",
          inset: 0,
          backgroundImage: `
            linear-gradient(to right, rgba(148, 163, 184, 0.05) 1px, transparent 1px),
            linear-gradient(to bottom, rgba(148, 163, 184, 0.05) 1px, transparent 1px)
          `,
          backgroundSize: "72px 72px",
        }}
      />
      {/* Gentle scanning light band */}
      <div
        style={{
          position: "absolute",
          left: 0,
          right: 0,
          top: sweepY,
          height: 120,
          background: `linear-gradient(180deg, transparent 0%, ${accent}0D 50%, transparent 100%)`,
          pointerEvents: "none",
        }}
      />
      {/* Edge vignette */}
      <div
        style={{
          position: "absolute",
          inset: 0,
          background:
            "radial-gradient(ellipse 92% 88% at 50% 48%, transparent 52%, rgba(2, 6, 14, 0.72) 100%)",
        }}
      />
    </AbsoluteFill>
  );
};

export const TopProgressRail: React.FC<{
  chapterLabel: string;
  accent?: string;
  progress: number;
}> = ({ chapterLabel, accent = THEME.amber, progress }) => {
  return (
    <div
      style={{
        position: "absolute",
        top: 0,
        left: 0,
        right: 0,
        height: LAYOUT.topRailH,
        background:
          "linear-gradient(180deg, rgba(7, 13, 25, 0.90) 0%, rgba(7, 13, 25, 0.45) 75%, transparent 100%)",
        display: "flex",
        alignItems: "center",
        justifyContent: "space-between",
        padding: `0 ${LAYOUT.padX}px`,
        zIndex: 60,
      }}
    >
      <div style={{ display: "flex", alignItems: "center", gap: 16 }}>
        <div
          style={{
            width: 12,
            height: 32,
            borderRadius: 6,
            backgroundColor: accent,
            boxShadow: `0 0 18px ${accent}99`,
          }}
        />
        <div
          style={{
            fontFamily: FONT_SANS,
            fontSize: FONT_SIZE.badge,
            fontWeight: 700,
            color: THEME.text,
            textShadow: "0 2px 10px rgba(0,0,0,0.7)",
            letterSpacing: "0.02em",
          }}
        >
          {chapterLabel}
        </div>
      </div>

      {/* Slim top progress line */}
      <div
        style={{
          position: "absolute",
          top: 0,
          left: 0,
          right: 0,
          height: 6,
          backgroundColor: "rgba(255,255,255,0.12)",
        }}
      >
        <div
          style={{
            height: "100%",
            width: `${Math.max(0, Math.min(100, progress * 100))}%`,
            background: `linear-gradient(90deg, ${THEME.cyan}, ${accent})`,
            boxShadow: `0 0 14px ${accent}`,
          }}
        />
      </div>
    </div>
  );
};

export const CalloutPill: React.FC<{
  text: string;
  accent?: string;
  top?: number;
  left?: number;
  align?: "left" | "center";
}> = ({ text, accent = THEME.amber, top = 110, left = LAYOUT.padX, align = "left" }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const pop = spring({ frame, fps, config: { damping: 18, stiffness: 170 } });

  if (!text) return null;
  const posStyle: React.CSSProperties =
    align === "center"
      ? { left: "50%", transform: `translateX(-50%) scale(${interpolate(pop, [0, 1], [0.92, 1])})` }
      : { left, transform: `translateY(${interpolate(pop, [0, 1], [18, 0])}px)` };

  return (
    <div
      style={{
        position: "absolute",
        top,
        ...posStyle,
        opacity: pop,
        display: "inline-flex",
        alignItems: "center",
        gap: 16,
        padding: "16px 32px",
        borderRadius: 18,
        backgroundColor: "rgba(7, 13, 25, 0.88)",
        border: `3px solid ${accent}`,
        boxShadow: `0 12px 32px rgba(0,0,0,0.55), 0 0 24px ${accent}44`,
        zIndex: 35,
      }}
    >
      <div
        style={{
          width: 14,
          height: 14,
          borderRadius: "50%",
          backgroundColor: accent,
          boxShadow: `0 0 12px ${accent}`,
          flexShrink: 0,
        }}
      />
      <span
        style={{
          fontFamily: FONT_SANS,
          fontSize: FONT_SIZE.cardTitle,
          fontWeight: 800,
          color: THEME.text,
          letterSpacing: "0.02em",
          whiteSpace: "nowrap",
        }}
      >
        {text}
      </span>
    </div>
  );
};

export const HudTitleBlock: React.FC<{
  title: string;
  accent?: string;
  subtitle?: string;
}> = ({ title, accent = THEME.cyan, subtitle }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const enter = spring({ frame, fps, config: { damping: 20, stiffness: 160 } });

  return (
    <div
      style={{
        position: "absolute",
        top: 98,
        left: LAYOUT.padX,
        right: LAYOUT.padX,
        opacity: enter,
        transform: `translateY(${interpolate(enter, [0, 1], [16, 0])}px)`,
        zIndex: 30,
      }}
    >
      <div
        style={{
          fontFamily: FONT_SANS,
          fontSize: FONT_SIZE.headline,
          fontWeight: 900,
          color: THEME.text,
          lineHeight: 1.15,
          textShadow: `0 4px 20px rgba(0,0,0,0.65), 0 0 26px ${accent}33`,
        }}
      >
        {title}
      </div>
      {subtitle && (
        <div
          style={{
            marginTop: 10,
            fontFamily: FONT_SANS,
            fontSize: FONT_SIZE.body,
            fontWeight: 700,
            color: accent,
          }}
        >
          {subtitle}
        </div>
      )}
    </div>
  );
};

/** Renders up to 3 large summary cards (>= 44px) with progressive focus highlighting */
export const ProgressiveCardStack: React.FC<{
  items: { label: string; color?: string }[];
  activeIndex: number;
  style?: React.CSSProperties;
  accent?: string;
}> = ({ items, activeIndex, style, accent = THEME.amber }) => {
  return (
    <div
      style={{
        display: "flex",
        flexDirection: "column",
        gap: 22,
        ...style,
      }}
    >
      {items.slice(0, 3).map((item, idx) => {
        const isActive = idx === activeIndex;
        const c = item.color ?? accent;
        return (
          <div
            key={idx}
            style={{
              padding: "24px 34px",
              borderRadius: 22,
              backgroundColor: isActive
                ? "rgba(15, 23, 42, 0.96)"
                : "rgba(15, 23, 42, 0.65)",
              border: `3px solid ${isActive ? c : "rgba(148,163,184,0.28)"}`,
              boxShadow: isActive
                ? `0 0 36px ${c}55, 0 14px 30px rgba(0,0,0,0.5)`
                : "none",
              opacity: isActive ? 1 : 0.4,
              transform: `scale(${isActive ? 1.03 : 0.97})`,
              transformOrigin: "left center",
              transition: "all 0.25s ease",
              display: "flex",
              alignItems: "center",
              gap: 20,
            }}
          >
            <div
              style={{
                width: 18,
                height: 18,
                borderRadius: "50%",
                backgroundColor: isActive ? c : THEME.slate,
                boxShadow: isActive ? `0 0 16px ${c}` : "none",
                flexShrink: 0,
              }}
            />
            <span
              style={{
                fontFamily: FONT_SANS,
                fontSize: FONT_SIZE.cardTitle,
                fontWeight: 800,
                color: THEME.text,
                whiteSpace: "nowrap",
              }}
            >
              {item.label}
            </span>
          </div>
        );
      })}
    </div>
  );
};

export const CinemaFrame: React.FC<{
  src: string;
  durationFrames: number;
  motion?: string;
  callout?: string;
  accent?: string;
  dim?: number;
  blurEnd?: number;
  blurStartRatio?: number;
  blurEndRatio?: number;
  nodJoltAt?: number;
  children?: React.ReactNode;
}> = ({
  src,
  durationFrames,
  motion = "slow_zoom_in",
  callout,
  accent = THEME.amber,
  dim = 0.22,
  blurEnd = 0,
  blurStartRatio = 0.25,
  blurEndRatio = 0.55,
  nodJoltAt,
  children,
}) => {
  const frame = useCurrentFrame();
  const t = Math.max(0, Math.min(1, frame / Math.max(1, durationFrames - 1)));

  // Multi-keyframe organic camera motion
  let scale = 1.04;
  let tx = 0;
  let ty = 0;
  let rot = 0;

  if (motion === "slow_zoom_in") {
    scale = interpolate(t, [0, 0.5, 1], [1.03, 1.09, 1.15]);
    ty = interpolate(t, [0, 0.5, 1], [0, -10, -18]);
  } else if (motion === "zoom_out") {
    scale = interpolate(t, [0, 0.45, 1], [1.16, 1.09, 1.03]);
    ty = interpolate(t, [0, 0.5, 1], [-14, -4, 4]);
  } else if (motion === "pan_right") {
    scale = interpolate(t, [0, 0.5, 1], [1.11, 1.14, 1.12]);
    tx = interpolate(t, [0, 0.5, 1], [-48, 0, 48]);
  } else if (motion === "pan_left") {
    scale = interpolate(t, [0, 0.5, 1], [1.11, 1.14, 1.12]);
    tx = interpolate(t, [0, 0.5, 1], [48, 0, -48]);
  } else {
    scale = interpolate(t, [0, 0.5, 1], [1.04, 1.08, 1.1]);
  }

  // Optional drowsy head-nod camera dip
  if (typeof nodJoltAt === "number") {
    const dt = t - nodJoltAt;
    if (dt >= 0 && dt < 0.22) {
      const dip = Math.sin((dt / 0.22) * Math.PI);
      ty += dip * 38;
      rot += dip * 2.2;
    } else if (dt >= 0.22 && dt < 0.34) {
      const snap = Math.sin(((dt - 0.22) / 0.12) * Math.PI);
      ty -= snap * 22;
      rot -= snap * 1.4;
    }
  }

  const blurPx =
    blurEnd > 0
      ? interpolate(t, [blurStartRatio, blurEndRatio], [0, blurEnd], {
          extrapolateLeft: "clamp",
          extrapolateRight: "clamp",
        })
      : 0;

  // Quick fade in/out for razor-smooth cuts
  const fade = interpolate(
    frame,
    [0, 6, Math.max(8, durationFrames - 6), durationFrames],
    [0.05, 1, 1, 0.85],
    { extrapolateLeft: "clamp", extrapolateRight: "clamp" }
  );

  return (
    <AbsoluteFill style={{ backgroundColor: THEME.bg, overflow: "hidden", opacity: fade }}>
      <Img
        src={staticFile(src)}
        style={{
          width: "100%",
          height: "100%",
          objectFit: "cover",
          transform: `translate(${tx}px, ${ty}px) scale(${scale}) rotate(${rot}deg)`,
          filter: blurPx > 0.1 ? `blur(${blurPx.toFixed(1)}px) brightness(${1 - blurPx * 0.012})` : undefined,
        }}
      />
      {/* Cinematic readability gradient (strong top & bottom for mobile contrast) */}
      <div
        style={{
          position: "absolute",
          inset: 0,
          background: `linear-gradient(180deg, rgba(7,13,25,0.60) 0%, rgba(7,13,25,${dim}) 35%, rgba(7,13,25,${dim}) 62%, rgba(7,13,25,0.88) 100%)`,
        }}
      />
      {callout && <CalloutPill text={callout} accent={accent} />}
      {children}
    </AbsoluteFill>
  );
};

export const RealClipFrame: React.FC<{
  src: string;
  sourceLabel: string;
  loopDurationFrames?: number;
  widthPct?: number;
  accent?: string;
}> = ({ src, sourceLabel, loopDurationFrames = 210, widthPct = 86, accent = THEME.amber }) => {
  return (
    <div
      style={{
        position: "relative",
        width: `${widthPct}%`,
        aspectRatio: "16 / 9",
        borderRadius: 24,
        overflow: "hidden",
        border: `4px solid ${accent}BB`,
        boxShadow: `0 22px 60px rgba(0,0,0,0.65), 0 0 36px ${accent}33`,
        backgroundColor: "#000",
      }}
    >
      <Loop durationInFrames={loopDurationFrames}>
        <OffthreadVideo
          src={staticFile(src)}
          muted
          style={{ width: "100%", height: "100%", objectFit: "cover" }}
        />
      </Loop>
      {sourceLabel && (
        <div
          style={{
            position: "absolute",
            top: 22,
            right: 22,
            padding: "10px 22px",
            borderRadius: 12,
            backgroundColor: "rgba(7,13,25,0.84)",
            border: `2px solid ${accent}88`,
            fontFamily: FONT_SANS,
            fontSize: FONT_SIZE.badge,
            fontWeight: 700,
            color: THEME.text,
          }}
        >
          {sourceLabel}
        </div>
      )}
    </div>
  );
};

export const SubtitleBar: React.FC<{ subtitles: SubtitleItem[] }> = ({ subtitles }) => {
  const frame = useCurrentFrame();
  const active = subtitles.find((s) => frame >= s.startFrame && frame < s.endFrame);
  if (!active) return null;

  const pop = interpolate(frame - active.startFrame, [0, 4], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  return (
    <div
      style={{
        position: "absolute",
        left: 0,
        right: 0,
        bottom: LAYOUT.subtitleBottom,
        display: "flex",
        justifyContent: "center",
        padding: "0 64px",
        zIndex: 80,
        pointerEvents: "none",
      }}
    >
      <div
        style={{
          padding: "16px 40px",
          borderRadius: 20,
          backgroundColor: "rgba(6, 11, 20, 0.93)",
          border: "2.5px solid rgba(56, 189, 248, 0.45)",
          boxShadow: "0 12px 32px rgba(0, 0, 0, 0.78)",
          opacity: interpolate(pop, [0, 1], [0.7, 1]),
          transform: `translateY(${interpolate(pop, [0, 1], [6, 0])}px)`,
          maxWidth: 1680,
        }}
      >
        <div
          style={{
            fontFamily: FONT_SANS,
            fontSize: FONT_SIZE.subtitle,
            fontWeight: 800,
            color: "#FFFFFF",
            lineHeight: 1.25,
            textAlign: "center",
            letterSpacing: "0.02em",
            textShadow: "0 3px 8px rgba(0,0,0,0.8)",
          }}
        >
          {active.text}
        </div>
      </div>
    </div>
  );
};

export const MonoChip: React.FC<{ text: string; color?: string }> = ({
  text,
  color = THEME.cyan,
}) => (
  <span
    style={{
      display: "inline-block",
      padding: "8px 20px",
      borderRadius: 12,
      backgroundColor: `${color}22`,
      border: `2px solid ${color}`,
      color,
      fontFamily: FONT_MONO,
      fontSize: FONT_SIZE.badge,
      fontWeight: 700,
    }}
  >
    {text}
  </span>
);
