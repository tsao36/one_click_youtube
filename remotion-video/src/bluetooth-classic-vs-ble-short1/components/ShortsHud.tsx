import React from "react";
import { AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { FONT_SANS, SAFE, THEME } from "../theme";

export interface SubtitleItem {
  id: number;
  scene: string;
  text: string;
  startSec: number;
  endSec: number;
  startFrame: number;
  endFrame: number;
}

export const LabGridBackground: React.FC<{ accent?: string }> = ({ accent = THEME.cyan }) => {
  const frame = useCurrentFrame();
  const drift = (frame * 1.1) % 72;

  return (
    <AbsoluteFill style={{ backgroundColor: THEME.bg, overflow: "hidden" }}>
      {/* Radial ambient spotlight */}
      <AbsoluteFill
        style={{
          background: `radial-gradient(ellipse 85% 58% at 50% 38%, ${accent}24 0%, rgba(7,14,28,0.86) 58%, ${THEME.bgDeep} 100%)`,
        }}
      />
      {/* Perspective blueprint grid */}
      <svg
        width={1080}
        height={1920}
        style={{ position: "absolute", inset: 0, opacity: 0.24 }}
      >
        <defs>
          <pattern
            id="bleLabGrid"
            width="72"
            height="72"
            patternUnits="userSpaceOnUse"
            patternTransform={`translate(0 ${drift})`}
          >
            <path
              d="M 72 0 L 0 0 0 72"
              fill="none"
              stroke={accent}
              strokeWidth="1.5"
              strokeOpacity="0.45"
            />
          </pattern>
        </defs>
        <rect width="1080" height="1920" fill="url(#bleLabGrid)" />
      </svg>
      {/* Top & bottom vignette for crisp readability */}
      <AbsoluteFill
        style={{
          background:
            "linear-gradient(180deg, rgba(3,7,17,0.82) 0%, rgba(3,7,17,0.08) 18%, rgba(3,7,17,0.08) 70%, rgba(3,7,17,0.92) 100%)",
        }}
      />
    </AbsoluteFill>
  );
};

export const TopHeaderAndProgress: React.FC<{
  sectionLabel: string;
  accent: string;
  totalFrames: number;
}> = ({ sectionLabel, accent, totalFrames }) => {
  const frame = useCurrentFrame();
  const pct = Math.min(100, Math.max(0, (frame / Math.max(1, totalFrames)) * 100));

  return (
    <>
      {/* Top progress bar */}
      <div
        style={{
          position: "absolute",
          top: 0,
          left: 0,
          width: "100%",
          height: 10,
          backgroundColor: "rgba(255,255,255,0.12)",
          zIndex: 60,
        }}
      >
        <div
          style={{
            width: `${pct}%`,
            height: "100%",
            background: `linear-gradient(90deg, ${THEME.emerald}, ${THEME.cyan}, ${THEME.gold})`,
            boxShadow: `0 0 18px ${accent}`,
          }}
        />
      </div>

      {/* Top pill header inside safe zone */}
      <div
        style={{
          position: "absolute",
          top: 66,
          left: SAFE.left,
          width: SAFE.contentWidth,
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          zIndex: 50,
        }}
      >
        <div
          style={{
            display: "inline-flex",
            alignItems: "center",
            gap: 14,
            padding: "10px 24px",
            borderRadius: 999,
            backgroundColor: "rgba(7, 13, 25, 0.90)",
            border: `3px solid ${accent}`,
            boxShadow: `0 8px 24px rgba(0,0,0,0.65)`,
          }}
        >
          <div
            style={{
              width: 14,
              height: 14,
              borderRadius: 999,
              backgroundColor: accent,
              boxShadow: `0 0 14px ${accent}`,
            }}
          />
          <span
            style={{
              fontFamily: FONT_SANS,
              fontSize: 34,
              fontWeight: 900,
              color: "#FFFFFF",
              letterSpacing: "0.02em",
            }}
          >
            {sectionLabel}
          </span>
        </div>

        <div
          style={{
            padding: "10px 22px",
            borderRadius: 999,
            backgroundColor: "rgba(15, 23, 42, 0.88)",
            border: "2px solid rgba(255,255,255,0.22)",
            fontFamily: FONT_SANS,
            fontSize: 34,
            fontWeight: 900,
            color: THEME.gold,
          }}
        >
          藍牙科普
        </div>
      </div>
    </>
  );
};

export const KineticCard: React.FC<{
  accent: string;
  children: React.ReactNode;
  style?: React.CSSProperties;
}> = ({ accent, children, style }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const enter = spring({ frame, fps, config: { damping: 14, stiffness: 210 } });

  return (
    <div
      style={{
        backgroundColor: THEME.surface,
        border: `4px solid ${accent}`,
        borderRadius: 28,
        padding: "32px 34px",
        boxShadow: `0 20px 48px rgba(0,0,0,0.78), 0 0 36px ${accent}28`,
        transform: `translateY(${interpolate(enter, [0, 1], [34, 0])}px) scale(${interpolate(
          enter,
          [0, 1],
          [0.94, 1]
        )})`,
        opacity: interpolate(enter, [0, 0.4], [0, 1], { extrapolateRight: "clamp" }),
        ...style,
      }}
    >
      {children}
    </div>
  );
};

export const ShortsSubtitleBar: React.FC<{ subtitles: SubtitleItem[] }> = ({ subtitles }) => {
  const frame = useCurrentFrame();
  const active = subtitles.find((s) => frame >= s.startFrame && frame <= s.endFrame);
  if (!active) return null;

  const localF = frame - active.startFrame;
  const pop = interpolate(localF, [0, 4], [0.92, 1], { extrapolateRight: "clamp" });

  return (
    <div
      style={{
        position: "absolute",
        bottom: SAFE.subtitleBottom,
        left: SAFE.left,
        width: SAFE.contentWidth,
        display: "flex",
        justifyContent: "center",
        zIndex: 70,
        pointerEvents: "none",
      }}
    >
      <div
        style={{
          maxWidth: SAFE.contentWidth,
          padding: "20px 32px",
          borderRadius: 24,
          backgroundColor: "rgba(4, 9, 18, 0.94)",
          border: "3px solid rgba(56, 189, 248, 0.45)",
          boxShadow: "0 14px 36px rgba(0,0,0,0.88)",
          transform: `scale(${pop})`,
          textAlign: "center",
        }}
      >
        <span
          style={{
            fontFamily: FONT_SANS,
            fontSize: 60,
            fontWeight: 900,
            color: "#FFFFFF",
            lineHeight: 1.24,
            letterSpacing: "0.02em",
            textShadow: "0 4px 14px rgba(0,0,0,0.95)",
          }}
        >
          {active.text}
        </span>
      </div>
    </div>
  );
};
