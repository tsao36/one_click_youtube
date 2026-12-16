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
import { FONT_MONO, FONT_SANS, LAYOUT, THEME } from "../theme";

export interface SubtitleItem {
  index: number;
  scene: string;
  beat: string;
  text: string;
  startFrame: number;
  endFrame: number;
}

export function resolveStatic(rel: string): string {
  return staticFile(rel.replace(/^\/+/, ""));
}

export const TacticalBackdrop: React.FC<{ accent?: string }> = ({
  accent = THEME.cyan,
}) => {
  const frame = useCurrentFrame();
  const sweepY = ((frame * 2.2) % 1200) - 120;

  return (
    <AbsoluteFill style={{ backgroundColor: THEME.bg, overflow: "hidden" }}>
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
      <div
        style={{
          position: "absolute",
          left: 0,
          right: 0,
          top: sweepY,
          height: 120,
          background: `linear-gradient(180deg, transparent 0%, ${accent}0F 50%, transparent 100%)`,
          pointerEvents: "none",
        }}
      />
      <div
        style={{
          position: "absolute",
          inset: 0,
          background: `radial-gradient(ellipse 68% 55% at 78% 16%, ${accent}1A 0%, transparent 66%), radial-gradient(ellipse 90% 90% at 50% 50%, transparent 50%, rgba(0, 0, 0, 0.72) 100%)`,
        }}
      />
    </AbsoluteFill>
  );
};

// Mobile-First Large-Font SceneHeader: Main headline >= 64px, Eyebrow/Badge >= 34px (ZERO <28px text)
export const SceneHeader: React.FC<{
  eyebrow: string;
  title: string;
  badgeText?: string;
  badgeColor?: string;
}> = ({ eyebrow, title, badgeText, badgeColor = THEME.crimson }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const enter = spring({
    frame,
    fps,
    config: { damping: 22, stiffness: 165 },
  });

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
        gap: 24,
        opacity: enter,
        transform: `translateY(${interpolate(enter, [0, 1], [12, 0])}px)`,
        zIndex: 20,
      }}
    >
      <div style={{ flex: 1, minWidth: 0 }}>
        <div
          style={{
            fontFamily: FONT_MONO,
            fontSize: 34,
            fontWeight: 800,
            letterSpacing: "0.04em",
            color: badgeColor,
            lineHeight: 1.15,
            marginBottom: 8,
            whiteSpace: "nowrap",
            overflow: "hidden",
            textOverflow: "ellipsis",
          }}
        >
          {eyebrow}
        </div>
        <div
          style={{
            fontFamily: FONT_SANS,
            fontSize: 64,
            fontWeight: 900,
            lineHeight: 1.14,
            color: THEME.textPrimary,
            letterSpacing: "-0.02em",
            whiteSpace: "nowrap",
            overflow: "hidden",
            textOverflow: "ellipsis",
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
            gap: 12,
            padding: "12px 24px",
            borderRadius: 12,
            backgroundColor: `${badgeColor}24`,
            border: `3px solid ${badgeColor}`,
            marginTop: 18,
            flexShrink: 0,
          }}
        >
          <div
            style={{
              width: 14,
              height: 14,
              borderRadius: "50%",
              backgroundColor: badgeColor,
              boxShadow: `0 0 14px ${badgeColor}`,
            }}
          />
          <span
            style={{
              fontFamily: FONT_SANS,
              fontSize: 34,
              fontWeight: 900,
              color: THEME.textPrimary,
              letterSpacing: "0.02em",
              lineHeight: 1.1,
            }}
          >
            {badgeText}
          </span>
        </div>
      )}
    </div>
  );
};

export const NewsEvidenceFrame: React.FC<{
  clipRel: string;
  sourceLabel: string;
  caption?: string;
  accent?: string;
  durationFrames?: number;
  loop?: boolean;
  style?: React.CSSProperties;
}> = ({
  clipRel,
  sourceLabel,
  caption,
  accent = THEME.crimson,
  durationFrames = 180,
  loop = true,
  style,
}) => {
  const src = resolveStatic(clipRel);
  const videoEl = (
    <OffthreadVideo
      src={src}
      muted
      style={{
        width: "100%",
        height: "100%",
        objectFit: "contain",
        backgroundColor: "#05070C",
      }}
    />
  );

  return (
    <div
      style={{
        position: "relative",
        borderRadius: 18,
        overflow: "hidden",
        backgroundColor: "#06090E",
        border: `4px solid ${accent}`,
        boxShadow: `0 18px 44px rgba(0,0,0,0.72)`,
        display: "flex",
        flexDirection: "column",
        ...style,
      }}
    >
      {/* Top source bar (>=34px mobile-first) */}
      <div
        style={{
          padding: "10px 22px",
          backgroundColor: "rgba(10, 15, 26, 0.96)",
          borderBottom: `2px solid ${accent}66`,
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          gap: 12,
          flexShrink: 0,
        }}
      >
        <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
          <div
            style={{
              width: 12,
              height: 12,
              borderRadius: "50%",
              backgroundColor: accent,
            }}
          />
          <span
            style={{
              fontFamily: FONT_SANS,
              fontSize: 34,
              fontWeight: 900,
              color: accent,
              lineHeight: 1.1,
            }}
          >
            {sourceLabel}
          </span>
        </div>
      </div>

      <div
        style={{
          position: "relative",
          flex: 1,
          minHeight: 0,
          overflow: "hidden",
          backgroundColor: "#05070C",
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
        }}
      >
        {loop ? (
          <Loop durationInFrames={Math.max(30, durationFrames)}>{videoEl}</Loop>
        ) : (
          videoEl
        )}
      </div>

      {caption && (
        <div
          style={{
            padding: "12px 22px",
            backgroundColor: "rgba(10, 15, 26, 0.96)",
            borderTop: `2px solid ${accent}55`,
            borderLeft: `6px solid ${accent}`,
            fontFamily: FONT_SANS,
            fontSize: 34,
            fontWeight: 800,
            color: THEME.textPrimary,
            lineHeight: 1.25,
            flexShrink: 0,
          }}
        >
          {caption}
        </div>
      )}
    </div>
  );
};

export const AiBrollPlate: React.FC<{
  imgRel: string;
  tag?: string;
  caption?: string;
  accent?: string;
  zoomDir?: "in" | "out";
  localFrame?: number;
  spanFrames?: number;
  style?: React.CSSProperties;
}> = ({
  imgRel,
  tag,
  caption,
  accent = THEME.cyan,
  zoomDir = "in",
  localFrame,
  spanFrames = 300,
  style,
}) => {
  const f = useCurrentFrame();
  const rel = localFrame !== undefined ? Math.max(0, localFrame) : f;
  const t = Math.min(1, rel / Math.max(1, spanFrames));
  const scale =
    zoomDir === "in"
      ? interpolate(t, [0, 1], [1.0, 1.07])
      : interpolate(t, [0, 1], [1.07, 1.0]);
  const panX =
    zoomDir === "in"
      ? interpolate(t, [0, 1], [-10, 10])
      : interpolate(t, [0, 1], [10, -10]);

  return (
    <div
      style={{
        position: "relative",
        borderRadius: 18,
        overflow: "hidden",
        backgroundColor: "#06090E",
        border: `3px solid ${accent}88`,
        boxShadow: "0 18px 44px rgba(0,0,0,0.68)",
        ...style,
      }}
    >
      <Img
        src={resolveStatic(imgRel)}
        style={{
          width: "100%",
          height: "100%",
          objectFit: "cover",
          transform: `scale(${scale}) translateX(${panX}px)`,
        }}
      />
      <div
        style={{
          position: "absolute",
          inset: 0,
          background:
            "linear-gradient(180deg, rgba(7,11,18,0.28) 0%, transparent 32%, transparent 62%, rgba(7,11,18,0.92) 100%)",
          pointerEvents: "none",
        }}
      />
      {tag && (
        <div
          style={{
            position: "absolute",
            top: 18,
            left: 18,
            padding: "8px 18px",
            borderRadius: 10,
            backgroundColor: "rgba(7,11,18,0.88)",
            border: `2.5px solid ${accent}`,
            fontFamily: FONT_SANS,
            fontSize: 34,
            fontWeight: 900,
            color: accent,
            lineHeight: 1.1,
          }}
        >
          {tag}
        </div>
      )}
      {caption && (
        <div
          style={{
            position: "absolute",
            left: 22,
            right: 22,
            bottom: 18,
            fontFamily: FONT_SANS,
            fontSize: 36,
            fontWeight: 800,
            color: THEME.textPrimary,
            lineHeight: 1.25,
            textShadow: "0 3px 12px rgba(0,0,0,0.98)",
          }}
        >
          {caption}
        </div>
      )}
    </div>
  );
};

export const TopProgressRail: React.FC<{
  progress: number;
}> = ({ progress }) => {
  return (
    <div style={{ position: "absolute", top: 0, left: 0, right: 0, zIndex: 60 }}>
      <div style={{ height: 6, width: "100%", backgroundColor: "rgba(255,255,255,0.08)" }}>
        <div
          style={{
            height: "100%",
            width: `${Math.min(100, Math.max(0, progress * 100))}%`,
            backgroundColor: THEME.cyan,
          }}
        />
      </div>
    </div>
  );
};

// Mobile-First Large-Font SubtitleBar: 60px bold (>= 58px!) with crisp high-contrast dark backing
export const SubtitleBar: React.FC<{
  subtitles: SubtitleItem[];
  globalFrame: number;
}> = ({ subtitles, globalFrame }) => {
  const active = subtitles.find(
    (s) => globalFrame >= s.startFrame && globalFrame <= s.endFrame + 2
  );
  if (!active) return null;

  const fadeIn = interpolate(globalFrame, [active.startFrame, active.startFrame + 3], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  return (
    <div
      style={{
        position: "absolute",
        bottom: LAYOUT.subtitleBottom,
        left: 60,
        right: 60,
        display: "flex",
        justifyContent: "center",
        pointerEvents: "none",
        zIndex: 55,
        opacity: fadeIn,
      }}
    >
      <div
        style={{
          fontFamily: FONT_SANS,
          fontSize: 60,
          fontWeight: 900,
          lineHeight: 1.22,
          color: "#FFFFFF",
          textAlign: "center",
          padding: "12px 34px",
          borderRadius: 14,
          backgroundColor: "rgba(7, 11, 18, 0.92)",
          border: "2.5px solid rgba(255, 255, 255, 0.22)",
          boxShadow: "0 10px 30px rgba(0, 0, 0, 0.85)",
          textShadow: "0 3px 10px rgba(0,0,0,0.95)",
          maxWidth: 1760,
          whiteSpace: "nowrap",
        }}
      >
        {active.text}
      </div>
    </div>
  );
};
