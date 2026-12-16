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
  accent = THEME.crimson,
}) => {
  const frame = useCurrentFrame();
  const sweepY = ((frame * 2.2) % 1200) - 120;

  return (
    <AbsoluteFill style={{ backgroundColor: THEME.bg, overflow: "hidden" }}>
      {/* Tactical grid */}
      <div
        style={{
          position: "absolute",
          inset: 0,
          backgroundImage: `
            linear-gradient(to right, rgba(148, 163, 184, 0.04) 1px, transparent 1px),
            linear-gradient(to bottom, rgba(148, 163, 184, 0.04) 1px, transparent 1px)
          `,
          backgroundSize: "64px 64px",
        }}
      />
      {/* Subtle moving horizontal radar scanline */}
      <div
        style={{
          position: "absolute",
          left: 0,
          right: 0,
          top: sweepY,
          height: 110,
          background: `linear-gradient(180deg, transparent 0%, ${accent}0C 50%, transparent 100%)`,
          pointerEvents: "none",
        }}
      />
      {/* Directional glow + dark vignette */}
      <div
        style={{
          position: "absolute",
          inset: 0,
          background: `radial-gradient(ellipse 68% 55% at 76% 16%, ${accent}16 0%, transparent 66%), radial-gradient(ellipse 88% 88% at 50% 50%, transparent 52%, rgba(0, 0, 0, 0.68) 100%)`,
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
        opacity: enter,
        transform: `translateY(${interpolate(enter, [0, 1], [14, 0])}px)`,
        zIndex: 20,
      }}
    >
      <div style={{ maxWidth: 1360 }}>
        <div
          style={{
            fontFamily: FONT_MONO,
            fontSize: 16,
            fontWeight: 600,
            letterSpacing: "0.08em",
            color: THEME.textMuted,
            marginBottom: 8,
            textTransform: "uppercase",
          }}
        >
          {eyebrow}
        </div>
        <div
          style={{
            fontFamily: FONT_SANS,
            fontSize: 40,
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
            padding: "9px 18px",
            borderRadius: 8,
            backgroundColor: `${badgeColor}1C`,
            border: `1.5px solid ${badgeColor}88`,
            marginTop: 8,
            flexShrink: 0,
          }}
        >
          <div
            style={{
              width: 9,
              height: 9,
              borderRadius: "50%",
              backgroundColor: badgeColor,
              boxShadow: `0 0 12px ${badgeColor}`,
            }}
          />
          <span
            style={{
              fontFamily: FONT_SANS,
              fontSize: 17,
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

export const NewsEvidenceFrame: React.FC<{
  clipRel: string;
  sourceLabel?: string;
  caption?: string;
  accent?: string;
  durationFrames?: number;
  loop?: boolean;
  style?: React.CSSProperties;
}> = ({
  clipRel,
  sourceLabel = "資料畫面：三立新聞LIVE (2026-12-14)",
  caption,
  accent = THEME.crimson,
  durationFrames = 110,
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
        borderRadius: 14,
        overflow: "hidden",
        backgroundColor: "#06090E",
        border: `1.5px solid ${accent}80`,
        boxShadow: `0 18px 44px rgba(0,0,0,0.68), 0 0 0 1px ${accent}22`,
        display: "flex",
        flexDirection: "column",
        ...style,
      }}
    >
      {/* Top tactical monitor bar */}
      <div
        style={{
          height: 36,
          padding: "0 16px",
          backgroundColor: "rgba(11, 16, 25, 0.96)",
          borderBottom: `1px solid ${accent}44`,
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          flexShrink: 0,
        }}
      >
        <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
          <div
            style={{
              width: 8,
              height: 8,
              borderRadius: "50%",
              backgroundColor: accent,
            }}
          />
          <span
            style={{
              fontFamily: FONT_MONO,
              fontSize: 13,
              fontWeight: 700,
              color: THEME.textPrimary,
              letterSpacing: "0.06em",
            }}
          >
            ARCHIVAL NEWS FEED // AUTHENTIC EVIDENCE
          </span>
        </div>
        <span
          style={{
            fontFamily: FONT_SANS,
            fontSize: 13,
            fontWeight: 700,
            color: accent,
          }}
        >
          {sourceLabel}
        </span>
      </div>

      {/* Video viewport (zero cropping, zero text collision) */}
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
        {/* Subtle scanline grid */}
        <div
          style={{
            position: "absolute",
            inset: 0,
            backgroundImage:
              "repeating-linear-gradient(0deg, rgba(255,255,255,0.02) 0px, rgba(255,255,255,0.02) 1px, transparent 1px, transparent 3px)",
            pointerEvents: "none",
          }}
        />
      </div>

      {/* Dedicated bottom caption strip (never covers broadcast graphics/chyron) */}
      {caption && (
        <div
          style={{
            padding: "11px 18px",
            backgroundColor: "rgba(11, 16, 25, 0.96)",
            borderTop: `1px solid ${accent}44`,
            borderLeft: `4px solid ${accent}`,
            fontFamily: FONT_SANS,
            fontSize: 16,
            fontWeight: 700,
            color: THEME.textPrimary,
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
  tag = "AI 寫實情境還原",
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
  const scale = zoomDir === "in" ? interpolate(t, [0, 1], [1.0, 1.07]) : interpolate(t, [0, 1], [1.07, 1.0]);
  const panX = zoomDir === "in" ? interpolate(t, [0, 1], [-8, 8]) : interpolate(t, [0, 1], [8, -8]);

  return (
    <div
      style={{
        position: "relative",
        borderRadius: 14,
        overflow: "hidden",
        backgroundColor: "#06090E",
        border: `1.5px solid ${THEME.borderLight}`,
        boxShadow: "0 18px 44px rgba(0,0,0,0.65)",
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
            "linear-gradient(180deg, rgba(7,10,15,0.22) 0%, transparent 32%, transparent 68%, rgba(7,10,15,0.88) 100%)",
          pointerEvents: "none",
        }}
      />
      {/* Corner tag */}
      <div
        style={{
          position: "absolute",
          top: 12,
          left: 12,
          padding: "4px 10px",
          borderRadius: 6,
          backgroundColor: "rgba(7,10,15,0.82)",
          border: `1px solid ${accent}66`,
          fontFamily: FONT_MONO,
          fontSize: 12,
          fontWeight: 700,
          color: accent,
          letterSpacing: "0.05em",
        }}
      >
        {tag}
      </div>
      {caption && (
        <div
          style={{
            position: "absolute",
            left: 16,
            right: 16,
            bottom: 14,
            fontFamily: FONT_SANS,
            fontSize: 17,
            fontWeight: 700,
            color: THEME.textPrimary,
            textShadow: "0 2px 8px rgba(0,0,0,0.9)",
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
  chapterLabel: string;
}> = ({ progress, chapterLabel }) => {
  return (
    <div style={{ position: "absolute", top: 0, left: 0, right: 0, zIndex: 60 }}>
      <div style={{ height: 3.5, width: "100%", backgroundColor: "rgba(255,255,255,0.07)" }}>
        <div
          style={{
            height: "100%",
            width: `${Math.min(100, Math.max(0, progress * 100))}%`,
            backgroundColor: THEME.crimson,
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
          fontWeight: 600,
          letterSpacing: "0.08em",
          color: THEME.textMuted,
        }}
      >
        {chapterLabel}
      </div>
    </div>
  );
};

export const SubtitleBar: React.FC<{
  subtitles: SubtitleItem[];
  globalFrame: number;
}> = ({ subtitles, globalFrame }) => {
  const active = subtitles.find(
    (s) => globalFrame >= s.startFrame && globalFrame <= s.endFrame + 3
  );
  if (!active) return null;

  const fadeIn = interpolate(globalFrame, [active.startFrame, active.startFrame + 4], [0, 1], {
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
        zIndex: 55,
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
          padding: "9px 26px",
          borderRadius: 10,
          backgroundColor: "rgba(7, 10, 15, 0.84)",
          border: "1px solid rgba(148, 163, 184, 0.16)",
          textShadow: "0 2px 10px rgba(0,0,0,0.95)",
          maxWidth: 1580,
        }}
      >
        {active.text}
      </div>
    </div>
  );
};
