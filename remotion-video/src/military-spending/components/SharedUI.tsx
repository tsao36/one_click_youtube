import React from "react";
import { AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { FONT_MONO, FONT_SANS, LAYOUT, THEME } from "../theme";

export interface SubtitleItem {
  index: number;
  scene: string;
  beat: string;
  text: string;
  startFrame: number;
  endFrame: number;
  slotEndFrame: number;
}

export const StudioBackdrop: React.FC<{ accent?: string }> = ({ accent = THEME.blue }) => {
  return (
    <AbsoluteFill
      style={{
        backgroundColor: THEME.bg,
        overflow: "hidden",
      }}
    >
      {/* Subtle tactical coordinate grid */}
      <div
        style={{
          position: "absolute",
          inset: 0,
          backgroundImage: `
            linear-gradient(to right, rgba(148, 163, 184, 0.035) 1px, transparent 1px),
            linear-gradient(to bottom, rgba(148, 163, 184, 0.035) 1px, transparent 1px)
          `,
          backgroundSize: "64px 64px",
        }}
      />
      {/* Very soft directional studio vignette */}
      <div
        style={{
          position: "absolute",
          inset: 0,
          background: `radial-gradient(ellipse 70% 55% at 75% 18%, ${accent}11 0%, transparent 65%), radial-gradient(ellipse 85% 85% at 50% 50%, transparent 55%, rgba(0, 0, 0, 0.62) 100%)`,
        }}
      />
    </AbsoluteFill>
  );
};

export const SceneHeader: React.FC<{
  eyebrow: string;
  title: string;
  badgeText?: string;
  badgeColor?: string;
}> = ({ eyebrow, title, badgeText, badgeColor = THEME.orange }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const enter = spring({
    frame,
    fps,
    config: { damping: 22, stiffness: 160 },
  });

  const translateY = interpolate(enter, [0, 1], [16, 0]);
  const opacity = interpolate(enter, [0, 1], [0, 1]);

  return (
    <div
      style={{
        position: "absolute",
        top: LAYOUT.headerTop,
        left: LAYOUT.padX,
        right: LAYOUT.padX,
        display: "flex",
        justifyContent: "space-between",
        alignItems: "flex-start",
        opacity,
        transform: `translateY(${translateY}px)`,
      }}
    >
      <div style={{ maxWidth: 1360 }}>
        <div
          style={{
            fontFamily: FONT_MONO,
            fontSize: 17,
            fontWeight: 500,
            letterSpacing: "0.04em",
            color: THEME.textMuted,
            marginBottom: 8,
          }}
        >
          {eyebrow}
        </div>
        <div
          style={{
            fontFamily: FONT_SANS,
            fontSize: 42,
            fontWeight: 800,
            lineHeight: 1.18,
            color: THEME.textPrimary,
            letterSpacing: "-0.01em",
          }}
        >
          {title}
        </div>
      </div>

      {badgeText && (
        <div
          style={{
            display: "flex",
            alignItems: "center",
            gap: 10,
            padding: "10px 20px",
            borderRadius: 8,
            backgroundColor: `${badgeColor}18`,
            border: `1.5px solid ${badgeColor}70`,
            marginTop: 10,
            flexShrink: 0,
          }}
        >
          <div
            style={{
              width: 9,
              height: 9,
              borderRadius: "50%",
              backgroundColor: badgeColor,
              boxShadow: `0 0 10px ${badgeColor}`,
            }}
          />
          <span
            style={{
              fontFamily: FONT_SANS,
              fontSize: 18,
              fontWeight: 700,
              color: THEME.textPrimary,
              letterSpacing: "0.03em",
            }}
          >
            {badgeText}
          </span>
        </div>
      )}
    </div>
  );
};

export const SubtitleBar: React.FC<{
  subtitles: SubtitleItem[];
  globalFrame: number;
}> = ({ subtitles, globalFrame }) => {
  const active = subtitles.find(
    (s) => globalFrame >= s.startFrame && globalFrame <= s.endFrame + 4
  );

  if (!active) return null;

  const fadeIn = interpolate(globalFrame, [active.startFrame, active.startFrame + 5], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  return (
    <div
      style={{
        position: "absolute",
        bottom: LAYOUT.subtitleBottom,
        left: 120,
        right: 120,
        display: "flex",
        justifyContent: "center",
        pointerEvents: "none",
        zIndex: 50,
        opacity: fadeIn,
      }}
    >
      <div
        style={{
          fontFamily: FONT_SANS,
          fontSize: 30,
          fontWeight: 700,
          lineHeight: 1.38,
          color: "#FFFFFF",
          textAlign: "center",
          padding: "8px 26px",
          borderRadius: 10,
          backgroundColor: "rgba(8, 11, 16, 0.78)",
          textShadow: "0 2px 10px rgba(0,0,0,0.9)",
          maxWidth: 1580,
        }}
      >
        {active.text}
      </div>
    </div>
  );
};

export const TopProgressRail: React.FC<{
  progress: number;
  chapterLabel: string;
}> = ({ progress, chapterLabel }) => {
  return (
    <div
      style={{
        position: "absolute",
        top: 0,
        left: 0,
        right: 0,
        zIndex: 60,
      }}
    >
      <div
        style={{
          height: 3,
          width: "100%",
          backgroundColor: "rgba(255,255,255,0.06)",
        }}
      >
        <div
          style={{
            height: "100%",
            width: `${Math.min(100, Math.max(0, progress * 100))}%`,
            backgroundColor: THEME.orange,
          }}
        />
      </div>
      <div
        style={{
          position: "absolute",
          top: 12,
          right: LAYOUT.padX,
          fontFamily: FONT_MONO,
          fontSize: 13,
          letterSpacing: "0.08em",
          color: THEME.textMuted,
          textTransform: "uppercase",
        }}
      >
        {chapterLabel}
      </div>
    </div>
  );
};
