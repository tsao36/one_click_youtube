import React from "react";
import {
  AbsoluteFill,
  Img,
  Video,
  interpolate,
  spring,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import { FONT_SANS, SAFE, THEME } from "../theme";

export interface SubtitleItem {
  index: number;
  scene: string;
  text: string;
  rawText: string;
  startFrame: number;
  endFrame: number;
  startSec: number;
  endSec: number;
}

export const FullBleedKenBurns: React.FC<{
  src: string;
  startScale?: number;
  endScale?: number;
  panX?: number;
  panY?: number;
  brightness?: number;
  contrast?: number;
  saturation?: number;
  durationFrames: number;
  tintOverlay?: string;
}> = ({
  src,
  startScale = 1.03,
  endScale = 1.13,
  panX = 0,
  panY = -12,
  brightness = 0.82,
  contrast = 1.14,
  saturation = 1.08,
  durationFrames,
  tintOverlay,
}) => {
  const frame = useCurrentFrame();
  const progress = interpolate(frame, [0, Math.max(1, durationFrames)], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  const scale = interpolate(progress, [0, 1], [startScale, endScale]);
  const tx = interpolate(progress, [0, 1], [0, panX]);
  const ty = interpolate(progress, [0, 1], [0, panY]);

  return (
    <AbsoluteFill style={{ overflow: "hidden", backgroundColor: THEME.bg }}>
      <Img
        src={staticFile(src)}
        style={{
          position: "absolute",
          inset: 0,
          width: "100%",
          height: "100%",
          objectFit: "cover",
          transform: `translate(${tx}px, ${ty}px) scale(${scale})`,
          filter: `brightness(${brightness}) contrast(${contrast}) saturate(${saturation})`,
        }}
      />
      {tintOverlay && (
        <div
          style={{
            position: "absolute",
            inset: 0,
            background: tintOverlay,
          }}
        />
      )}
      {/* Top & bottom gradient scrims for guaranteed mobile legibility */}
      <div
        style={{
          position: "absolute",
          inset: 0,
          background:
            "linear-gradient(180deg, rgba(7,11,18,0.86) 0%, rgba(7,11,18,0.28) 22%, rgba(7,11,18,0.16) 46%, rgba(7,11,18,0.62) 68%, rgba(7,11,18,0.92) 86%, rgba(7,11,18,0.96) 100%)",
        }}
      />
    </AbsoluteFill>
  );
};

export const TopBadgeAndProgress: React.FC<{
  progress: number;
  eyebrow: string;
  accent?: string;
}> = ({ progress, eyebrow, accent = THEME.gold }) => {
  const clamped = Math.max(0, Math.min(1, progress));
  return (
    <>
      <div
        style={{
          position: "absolute",
          top: SAFE.progressTop,
          left: SAFE.left,
          width: SAFE.contentWidth,
          height: 8,
          borderRadius: 999,
          backgroundColor: "rgba(255,255,255,0.20)",
          overflow: "hidden",
          zIndex: 45,
        }}
      >
        <div
          style={{
            width: `${clamped * 100}%`,
            height: "100%",
            borderRadius: 999,
            background: `linear-gradient(90deg, ${THEME.crimson} 0%, ${THEME.orange} 45%, ${THEME.gold} 100%)`,
            boxShadow: `0 0 18px ${THEME.gold}`,
          }}
        />
      </div>

      <div
        style={{
          position: "absolute",
          top: SAFE.top,
          left: SAFE.left,
          maxWidth: SAFE.contentWidth,
          display: "inline-flex",
          alignItems: "center",
          gap: 14,
          padding: "12px 26px",
          borderRadius: 999,
          backgroundColor: "rgba(7, 11, 18, 0.90)",
          border: `3px solid ${accent}`,
          boxShadow: "0 10px 28px rgba(0,0,0,0.68)",
          zIndex: 45,
        }}
      >
        <div
          style={{
            width: 14,
            height: 14,
            borderRadius: "50%",
            backgroundColor: accent,
            boxShadow: `0 0 14px ${accent}`,
            flexShrink: 0,
          }}
        />
        <span
          style={{
            fontFamily: FONT_SANS,
            fontSize: 36,
            fontWeight: 900,
            color: THEME.textPrimary,
            letterSpacing: "0.03em",
            lineHeight: 1.1,
            whiteSpace: "nowrap",
          }}
        >
          {eyebrow}
        </span>
      </div>
    </>
  );
};

export const KineticFocusCard: React.FC<{
  children: React.ReactNode;
  accent?: string;
  bg?: string;
  delayFrames?: number;
  style?: React.CSSProperties;
}> = ({
  children,
  accent = THEME.gold,
  bg = THEME.surface,
  delayFrames = 0,
  style,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const pop = spring({
    frame: Math.max(0, frame - delayFrames),
    fps,
    config: { damping: 16, stiffness: 195, mass: 0.85 },
  });
  return (
    <div
      style={{
        backgroundColor: bg,
        border: `4px solid ${accent}`,
        borderRadius: 24,
        padding: "24px 30px",
        maxWidth: SAFE.contentWidth,
        boxShadow: `0 20px 48px rgba(0,0,0,0.80), 0 0 32px ${accent}2E`,
        opacity: interpolate(pop, [0, 0.6], [0, 1], { extrapolateRight: "clamp" }),
        transform: `translateY(${interpolate(pop, [0, 1], [28, 0])}px) scale(${interpolate(pop, [0, 1], [0.93, 1])})`,
        ...style,
      }}
    >
      {children}
    </div>
  );
};

export const EditorialVideoMonitor: React.FC<{
  src: string;
  badgeText: string;
  accent?: string;
  startFrom?: number;
  height?: number;
  delayFrames?: number;
}> = ({
  src,
  badgeText,
  accent = THEME.cyan,
  startFrom = 0,
  height = 480,
  delayFrames = 0,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const pop = spring({
    frame: Math.max(0, frame - delayFrames),
    fps,
    config: { damping: 17, stiffness: 185, mass: 0.85 },
  });

  return (
    <div
      style={{
        position: "relative",
        width: SAFE.contentWidth,
        height,
        borderRadius: 24,
        overflow: "hidden",
        border: `4px solid ${accent}`,
        backgroundColor: "#05080D",
        boxShadow: `0 24px 56px rgba(0,0,0,0.88), 0 0 36px ${accent}33`,
        opacity: interpolate(pop, [0, 0.55], [0, 1], { extrapolateRight: "clamp" }),
        transform: `translateY(${interpolate(pop, [0, 1], [22, 0])}px) scale(${interpolate(pop, [0, 1], [0.95, 1])})`,
      }}
    >
      {/* Windows Remotion safe: clean 720p CFR muted HTML5 Video */}
      <Video
        src={staticFile(src)}
        muted
        startFrom={startFrom}
        style={{
          width: "100%",
          height: "100%",
          objectFit: "cover",
        }}
      />
      {/* Subtle bottom vignette inside monitor for badge contrast */}
      <div
        style={{
          position: "absolute",
          inset: 0,
          background:
            "linear-gradient(180deg, rgba(7,11,18,0.38) 0%, transparent 28%, transparent 72%, rgba(7,11,18,0.55) 100%)",
          pointerEvents: "none",
        }}
      />
      {/* Source attribution pill (>= 34px) */}
      <div
        style={{
          position: "absolute",
          top: 18,
          left: 18,
          display: "inline-flex",
          alignItems: "center",
          gap: 10,
          padding: "8px 20px",
          borderRadius: 12,
          backgroundColor: "rgba(7, 11, 18, 0.88)",
          border: `2.5px solid ${accent}`,
          boxShadow: "0 8px 20px rgba(0,0,0,0.68)",
        }}
      >
        <div
          style={{
            width: 11,
            height: 11,
            borderRadius: "50%",
            backgroundColor: THEME.crimson,
            boxShadow: `0 0 10px ${THEME.crimson}`,
          }}
        />
        <span
          style={{
            fontFamily: FONT_SANS,
            fontSize: 34,
            fontWeight: 900,
            color: THEME.textPrimary,
            lineHeight: 1.05,
            whiteSpace: "nowrap",
          }}
        >
          {badgeText}
        </span>
      </div>
    </div>
  );
};

export const ShortsSubtitleBar: React.FC<{
  subtitles: SubtitleItem[];
  globalFrame: number;
}> = ({ subtitles, globalFrame }) => {
  const { fps } = useVideoConfig();
  const active = subtitles.find(
    (s) => globalFrame >= s.startFrame && globalFrame < s.endFrame
  );
  if (!active) return null;

  const localFrame = globalFrame - active.startFrame;
  const enter = spring({
    frame: localFrame,
    fps,
    config: { damping: 18, stiffness: 240, mass: 0.7 },
  });

  const lines = active.text.split("\n");

  return (
    <div
      style={{
        position: "absolute",
        bottom: SAFE.bottom,
        left: SAFE.left - 2,
        right: SAFE.right,
        display: "flex",
        justifyContent: "center",
        pointerEvents: "none",
        zIndex: 60,
        opacity: interpolate(enter, [0, 0.5], [0, 1], { extrapolateRight: "clamp" }),
        transform: `translateY(${interpolate(enter, [0, 1], [16, 0])}px) scale(${interpolate(enter, [0, 1], [0.96, 1])})`,
      }}
    >
      <div
        style={{
          display: "inline-flex",
          flexDirection: "column",
          alignItems: "center",
          padding: "16px 26px",
          borderRadius: 20,
          backgroundColor: "rgba(7, 11, 18, 0.90)",
          border: "3px solid rgba(250, 204, 21, 0.56)",
          boxShadow: "0 14px 36px rgba(0, 0, 0, 0.85)",
          maxWidth: SAFE.contentWidth + 4,
        }}
      >
        {lines.map((line, i) => (
          <div
            key={i}
            style={{
              fontFamily: FONT_SANS,
              fontSize: 60,
              fontWeight: 900,
              lineHeight: 1.24,
              color: "#FFFFFF",
              textAlign: "center",
              letterSpacing: "0.01em",
              textShadow: "0 4px 0 rgba(0,0,0,0.95), 0 8px 22px rgba(0,0,0,0.92)",
              whiteSpace: "nowrap",
            }}
          >
            {line}
          </div>
        ))}
      </div>
    </div>
  );
};
