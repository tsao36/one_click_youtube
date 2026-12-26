import React from "react";
import {
  AbsoluteFill,
  Img,
  interpolate,
  spring,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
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
      <AbsoluteFill
        style={{
          background: `radial-gradient(ellipse 85% 58% at 48% 36%, ${accent}26 0%, rgba(7,14,28,0.88) 58%, ${THEME.bgDeep} 100%)`,
        }}
      />
      <svg width={1080} height={1920} style={{ position: "absolute", inset: 0, opacity: 0.24 }}>
        <defs>
          <pattern
            id="btDisconnectGrid"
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
        <rect width="1080" height="1920" fill="url(#btDisconnectGrid)" />
      </svg>
      <AbsoluteFill
        style={{
          background:
            "linear-gradient(180deg, rgba(3,7,17,0.86) 0%, rgba(3,7,17,0.06) 18%, rgba(3,7,17,0.08) 64%, rgba(3,7,17,0.94) 100%)",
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
      <div
        style={{
          position: "absolute",
          top: 0,
          left: 0,
          width: "100%",
          height: 10,
          backgroundColor: "rgba(255,255,255,0.14)",
          zIndex: 60,
        }}
      >
        <div
          style={{
            width: `${pct}%`,
            height: "100%",
            background: `linear-gradient(90deg, ${THEME.crimson}, ${THEME.orange}, ${THEME.gold})`,
            boxShadow: `0 0 18px ${accent}`,
          }}
        />
      </div>

      <div
        style={{
          position: "absolute",
          top: 64,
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
            backgroundColor: "rgba(7, 13, 25, 0.92)",
            border: `3px solid ${accent}`,
            boxShadow: "0 8px 24px rgba(0,0,0,0.68)",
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
              fontSize: 36,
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
            backgroundColor: "rgba(15, 23, 42, 0.90)",
            border: "2px solid rgba(255,208,0,0.45)",
            fontFamily: FONT_SANS,
            fontSize: 34,
            fontWeight: 900,
            color: THEME.gold,
          }}
        >
          藍牙真相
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
  const enter = spring({ frame, fps, config: { damping: 14, stiffness: 220 } });

  return (
    <div
      style={{
        backgroundColor: THEME.surface,
        border: `4px solid ${accent}`,
        borderRadius: 28,
        padding: "28px 30px",
        boxShadow: `0 20px 48px rgba(0,0,0,0.80), 0 0 36px ${accent}28`,
        transform: `translateY(${interpolate(enter, [0, 1], [30, 0])}px) scale(${interpolate(
          enter,
          [0, 1],
          [0.95, 1]
        )})`,
        opacity: interpolate(enter, [0, 0.35], [0, 1], { extrapolateRight: "clamp" }),
        ...style,
      }}
    >
      {children}
    </div>
  );
};

export const Source3DFrame: React.FC<{
  src: string;
  accent: string;
  height?: number;
  zoomFrom?: number;
  zoomTo?: number;
  duration?: number;
  objectFit?: "cover" | "contain";
  objectPosition?: string;
  badgeText?: string;
}> = ({
  src,
  accent,
  height = 420,
  zoomFrom = 1.0,
  zoomTo = 1.08,
  duration = 120,
  objectFit = "cover",
  objectPosition = "center center",
  badgeText,
}) => {
  const frame = useCurrentFrame();
  const scale = interpolate(frame, [0, Math.max(1, duration)], [zoomFrom, zoomTo], {
    extrapolateRight: "clamp",
  });

  return (
    <div
      style={{
        position: "relative",
        width: "100%",
        height,
        borderRadius: 28,
        overflow: "hidden",
        border: `5px solid ${accent}`,
        backgroundColor: "#071021",
        boxShadow: `0 22px 52px rgba(0,0,0,0.85), 0 0 42px ${accent}38`,
      }}
    >
      <Img
        src={staticFile(src)}
        style={{
          width: "100%",
          height: "100%",
          objectFit,
          objectPosition,
          transform: `scale(${scale})`,
          backgroundColor: "#071021",
        }}
      />
      <div
        style={{
          position: "absolute",
          inset: 0,
          boxShadow: "inset 0 0 38px rgba(3,7,17,0.72)",
          pointerEvents: "none",
        }}
      />
      {badgeText ? (
        <div
          style={{
            position: "absolute",
            top: 18,
            left: 18,
            padding: "8px 20px",
            borderRadius: 14,
            backgroundColor: "rgba(4, 9, 18, 0.90)",
            border: `3px solid ${accent}`,
            fontFamily: FONT_SANS,
            fontSize: 34,
            fontWeight: 900,
            color: "#FFFFFF",
          }}
        >
          {badgeText}
        </div>
      ) : null}
    </div>
  );
};

export const ShortsSubtitleBar: React.FC<{
  subtitles: SubtitleItem[];
  bottomOverride?: number;
}> = ({ subtitles, bottomOverride }) => {
  const frame = useCurrentFrame();
  const active = subtitles.find((s) => frame >= s.startFrame && frame <= s.endFrame);
  if (!active) return null;

  const localF = frame - active.startFrame;
  const pop = interpolate(localF, [0, 4], [0.92, 1], { extrapolateRight: "clamp" });

  return (
    <div
      style={{
        position: "absolute",
        bottom: bottomOverride ?? SAFE.subtitleBottom,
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
          padding: "18px 28px",
          borderRadius: 24,
          backgroundColor: "rgba(4, 9, 18, 0.95)",
          border: "3px solid rgba(56, 189, 248, 0.50)",
          boxShadow: "0 14px 36px rgba(0,0,0,0.90)",
          transform: `scale(${pop})`,
          textAlign: "center",
        }}
      >
        <span
          style={{
            fontFamily: FONT_SANS,
            fontSize: 58,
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
