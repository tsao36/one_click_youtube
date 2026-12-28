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

export const TacticalBackdrop: React.FC<{ accent?: string }> = ({
  accent = THEME.radar,
}) => {
  const frame = useCurrentFrame();
  const sweepY = ((frame * 2.2) % 1260) - 160;
  const orbX1 = 360 + Math.sin(frame * 0.014) * 90;
  const orbY1 = 240 + Math.cos(frame * 0.011) * 50;
  const orbX2 = 1520 + Math.cos(frame * 0.012) * 80;
  const orbY2 = 760 + Math.sin(frame * 0.015) * 60;

  return (
    <AbsoluteFill style={{ backgroundColor: THEME.bg, overflow: "hidden" }}>
      <div
        style={{
          position: "absolute",
          left: orbX1 - 340,
          top: orbY1 - 340,
          width: 680,
          height: 680,
          borderRadius: "50%",
          background: `radial-gradient(circle, ${THEME.cyan}20 0%, transparent 68%)`,
          filter: "blur(26px)",
        }}
      />
      <div
        style={{
          position: "absolute",
          left: orbX2 - 380,
          top: orbY2 - 380,
          width: 760,
          height: 760,
          borderRadius: "50%",
          background: `radial-gradient(circle, ${accent}22 0%, transparent 70%)`,
          filter: "blur(30px)",
        }}
      />
      <div
        style={{
          position: "absolute",
          inset: 0,
          backgroundImage: `
            linear-gradient(to right, rgba(56, 189, 248, 0.06) 1px, transparent 1px),
            linear-gradient(to bottom, rgba(56, 189, 248, 0.06) 1px, transparent 1px)
          `,
          backgroundSize: "72px 72px",
        }}
      />
      <div
        style={{
          position: "absolute",
          left: 0,
          right: 0,
          top: sweepY,
          height: 120,
          background: `linear-gradient(180deg, transparent 0%, ${accent}12 50%, transparent 100%)`,
          pointerEvents: "none",
        }}
      />
      <div
        style={{
          position: "absolute",
          inset: 0,
          background:
            "radial-gradient(ellipse 92% 88% at 50% 48%, transparent 50%, rgba(2, 6, 14, 0.78) 100%)",
        }}
      />
    </AbsoluteFill>
  );
};

export const TopProgressRail: React.FC<{
  chapterLabel: string;
  accent?: string;
  progress: number;
}> = ({ chapterLabel, accent = THEME.radar, progress }) => {
  return (
    <div
      style={{
        position: "absolute",
        top: 0,
        left: 0,
        right: 0,
        height: LAYOUT.topRailH,
        background:
          "linear-gradient(180deg, rgba(5, 11, 22, 0.92) 0%, rgba(5, 11, 22, 0.48) 75%, transparent 100%)",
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
            boxShadow: `0 0 18px ${accent}AA`,
          }}
        />
        <div
          style={{
            fontFamily: FONT_SANS,
            fontSize: FONT_SIZE.badge,
            fontWeight: 700,
            color: THEME.text,
            textShadow: "0 2px 10px rgba(0,0,0,0.75)",
            letterSpacing: "0.02em",
          }}
        >
          {chapterLabel}
        </div>
      </div>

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
}> = ({ text, accent = THEME.radar, top = 104, left = LAYOUT.padX, align = "left" }) => {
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
        width: "fit-content",
        gap: 16,
        padding: "14px 30px",
        borderRadius: 18,
        backgroundColor: "rgba(5, 11, 22, 0.90)",
        border: `3px solid ${accent}`,
        boxShadow: `0 12px 32px rgba(0,0,0,0.58), 0 0 24px ${accent}44`,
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
}> = ({ title, accent = THEME.radar, subtitle }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const enter = spring({ frame, fps, config: { damping: 20, stiffness: 160 } });

  return (
    <div
      style={{
        position: "absolute",
        top: 96,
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
          textShadow: `0 4px 20px rgba(0,0,0,0.72), 0 0 26px ${accent}33`,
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

/** Renders up to 3 large summary cards (>= 44px, 10-14 chars) with progressive focus highlighting */
export const ProgressiveCardStack: React.FC<{
  items: { label: string; color?: string }[];
  activeIndex: number;
  style?: React.CSSProperties;
  accent?: string;
}> = ({ items, activeIndex, style, accent = THEME.radar }) => {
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
                ? "rgba(11, 22, 41, 0.96)"
                : "rgba(11, 22, 41, 0.68)",
              border: `3px solid ${isActive ? c : "rgba(148,163,184,0.28)"}`,
              boxShadow: isActive
                ? `0 0 36px ${c}55, 0 14px 30px rgba(0,0,0,0.55)`
                : "none",
              opacity: isActive ? 1 : 0.4,
              transform: `scale(${isActive ? 1.03 : 0.97})`,
              transformOrigin: "left center",
              display: "inline-flex",
              alignItems: "center",
              width: "fit-content",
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
  children?: React.ReactNode;
}> = ({
  src,
  durationFrames,
  motion = "slow_zoom_in",
  callout,
  accent = THEME.radar,
  dim = 0.28,
  children,
}) => {
  const frame = useCurrentFrame();
  const t = Math.max(0, Math.min(1, frame / Math.max(1, durationFrames - 1)));

  let scale = 1.04;
  let tx = 0;
  let ty = 0;

  if (motion === "slow_zoom_in") {
    scale = interpolate(t, [0, 0.5, 1], [1.03, 1.09, 1.15]);
    ty = interpolate(t, [0, 0.5, 1], [0, -10, -18]);
  } else if (motion === "slow_zoom_out" || motion === "zoom_out") {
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

  const fade = interpolate(
    frame,
    [0, 6, Math.max(8, durationFrames - 6), durationFrames],
    [0.05, 1, 1, 0.88],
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
          transform: `translate(${tx}px, ${ty}px) scale(${scale})`,
        }}
      />
      <div
        style={{
          position: "absolute",
          inset: 0,
          background: `linear-gradient(180deg, rgba(5,11,22,0.62) 0%, rgba(5,11,22,${dim}) 35%, rgba(5,11,22,${dim}) 62%, rgba(5,11,22,0.88) 100%)`,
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
}> = ({ src, sourceLabel, loopDurationFrames = 210, widthPct = 86, accent = THEME.radar }) => {
  return (
    <div
      style={{
        position: "relative",
        width: `${widthPct}%`,
        aspectRatio: "16 / 9",
        borderRadius: 24,
        overflow: "hidden",
        border: `4px solid ${accent}CC`,
        boxShadow: `0 22px 60px rgba(0,0,0,0.68), 0 0 36px ${accent}33`,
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
            padding: "10px 24px",
            borderRadius: 12,
            backgroundColor: "rgba(5,11,22,0.86)",
            border: `2px solid ${accent}99`,
            fontFamily: FONT_SANS,
            fontSize: FONT_SIZE.badge,
            fontWeight: 700,
            color: THEME.text,
            display: "inline-flex",
            width: "fit-content",
          }}
        >
          {sourceLabel}
        </div>
      )}
    </div>
  );
};

/** Auto-sizing HTML map pin label (NEVER fixed-width SVG text boxes!) */
export const MapPin: React.FC<{
  x: number;
  y: number;
  label: string;
  color?: string;
  pulse?: boolean;
  labelOffsetX?: number;
  labelOffsetY?: number;
}> = ({
  x,
  y,
  label,
  color = THEME.radar,
  pulse = true,
  labelOffsetX = 24,
  labelOffsetY = -26,
}) => {
  const frame = useCurrentFrame();
  const ringScale = 1 + ((frame % 45) / 45) * 1.4;
  const ringOpacity = 1 - (frame % 45) / 45;

  return (
    <div style={{ position: "absolute", left: x, top: y, zIndex: 25 }}>
      {pulse && (
        <div
          style={{
            position: "absolute",
            left: -20,
            top: -20,
            width: 40,
            height: 40,
            borderRadius: "50%",
            border: `3px solid ${color}`,
            transform: `scale(${ringScale})`,
            opacity: ringOpacity * 0.85,
          }}
        />
      )}
      <div
        style={{
          position: "absolute",
          left: -10,
          top: -10,
          width: 20,
          height: 20,
          borderRadius: "50%",
          backgroundColor: color,
          border: "3px solid #FFFFFF",
          boxShadow: `0 0 18px ${color}`,
        }}
      />
      <div
        style={{
          position: "absolute",
          left: labelOffsetX,
          top: labelOffsetY,
          display: "inline-flex",
          width: "fit-content",
          alignItems: "center",
          padding: "8px 20px",
          borderRadius: 12,
          backgroundColor: "rgba(5, 11, 22, 0.92)",
          border: `2.5px solid ${color}`,
          boxShadow: `0 8px 24px rgba(0,0,0,0.65)`,
          fontFamily: FONT_SANS,
          fontSize: FONT_SIZE.body,
          fontWeight: 800,
          color: THEME.text,
          whiteSpace: "nowrap",
        }}
      >
        {label}
      </div>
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
          backgroundColor: "rgba(5, 11, 22, 0.94)",
          border: `2.5px solid ${THEME.radar}88`,
          boxShadow: "0 12px 32px rgba(0, 0, 0, 0.80)",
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
            textShadow: "0 3px 8px rgba(0,0,0,0.85)",
          }}
        >
          {active.text}
        </div>
      </div>
    </div>
  );
};
