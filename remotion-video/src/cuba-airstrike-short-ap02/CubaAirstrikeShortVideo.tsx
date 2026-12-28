import React from "react";
import {
  AbsoluteFill,
  Audio,
  Img,
  OffthreadVideo,
  Sequence,
  interpolate,
  spring,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import timelineData from "./timeline.json";
import { ASSET_PREFIX, FONT_DISPLAY, FONT_SANS, SAFE, THEME } from "./theme";

export const CUBA_AIRSTRIKE_SHORT_TOTAL_FRAMES = timelineData.totalFrames;

interface SceneTiming {
  scene: string;
  sceneId: number;
  section: string;
  text: string;
  brollFiles: string[];
  clipFile: string;
  startFrame: number;
  speechStartFrame: number;
  speechEndFrame: number;
  endFrame: number;
  durationInFrames: number;
  durationSec: number;
}

interface SubtitleCue {
  index: number;
  sceneId: number;
  text: string;
  startFrame: number;
  endFrame: number;
}

const SCENES = timelineData.scenes as unknown as SceneTiming[];
const SUBTITLES = timelineData.subtitles as unknown as SubtitleCue[];

const TopProgress: React.FC<{ label: string; accent: string; totalFrames: number }> = ({
  label,
  accent,
  totalFrames,
}) => {
  const frame = useCurrentFrame();
  const pct = Math.min(100, (frame / Math.max(1, totalFrames)) * 100);
  return (
    <>
      <div
        style={{
          position: "absolute",
          top: 0,
          left: 0,
          right: 0,
          height: 10,
          backgroundColor: "rgba(255,255,255,0.18)",
          zIndex: 90,
        }}
      >
        <div style={{ height: "100%", width: `${pct}%`, backgroundColor: accent }} />
      </div>
      <div
        style={{
          position: "absolute",
          top: SAFE.top,
          left: SAFE.left,
          display: "inline-flex",
          width: "fit-content",
          padding: "10px 26px",
          borderRadius: 999,
          backgroundColor: THEME.surfaceDark,
          border: `4px solid ${accent}`,
          color: accent,
          fontFamily: FONT_SANS,
          fontSize: 34,
          fontWeight: 900,
          boxShadow: "0 10px 26px rgba(0,0,0,0.5)",
          zIndex: 85,
        }}
      >
        {label}
      </div>
    </>
  );
};

const SubtitleOverlay: React.FC<{ frame: number }> = ({ frame }) => {
  const cue = SUBTITLES.find((s) => frame >= s.startFrame && frame <= s.endFrame);
  if (!cue) return null;
  return (
    <div
      style={{
        position: "absolute",
        left: SAFE.left,
        right: SAFE.right,
        bottom: SAFE.bottom,
        display: "flex",
        justifyContent: "center",
        zIndex: 95,
      }}
    >
      <div
        style={{
          display: "inline-flex",
          width: "fit-content",
          maxWidth: 1080 - SAFE.left - SAFE.right,
          padding: "16px 32px",
          borderRadius: 22,
          backgroundColor: "rgba(4, 9, 20, 0.94)",
          border: "3px solid rgba(255,255,255,0.22)",
          color: "#FFFFFF",
          fontFamily: FONT_SANS,
          fontSize: 48,
          fontWeight: 900,
          lineHeight: 1.25,
          textAlign: "center",
          boxShadow: "0 12px 32px rgba(0,0,0,0.65)",
        }}
      >
        {cue.text}
      </div>
    </div>
  );
};

const SceneBody: React.FC<{ scene: SceneTiming }> = ({ scene }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const pop = spring({ frame, fps, config: { damping: 14, stiffness: 150 } });
  const ty = interpolate(pop, [0, 1], [32, 0]);
  const op = interpolate(pop, [0, 1], [0.2, 1]);

  const accentMap: Record<number, string> = {
    1: THEME.orange,
    2: THEME.amberBright,
    3: THEME.cyan,
    4: THEME.crimson,
    5: THEME.emerald,
  };
  const accent = accentMap[scene.sceneId] || THEME.orange;

  const half = Math.max(1, Math.floor(scene.durationInFrames * 0.5));
  const useClip = Boolean(scene.clipFile && frame >= half && (scene.sceneId === 1 || scene.sceneId === 5));
  const activeImg =
    scene.brollFiles.length > 1 && frame >= half ? scene.brollFiles[1] : scene.brollFiles[0];
  const scale = interpolate(frame, [0, Math.max(1, scene.durationInFrames)], [1.03, 1.14], {
    extrapolateRight: "clamp",
  });

  const headlineMap: Record<number, { big: string; sub: string; cards: string[] }> = {
    1: {
      big: "F-35 突襲古巴港？",
      sub: "距離佛州僅 90 英里",
      cards: ["官方稱炸無人機倉庫", "選在12/28聖誕空檔"],
    },
    2: {
      big: "快斷電還值得開火？",
      sub: "真正的關鍵在華盛頓",
      cards: ["全國停電能源危機", "背後暗藏5層盤算"],
    },
    3: {
      big: "明面上的三大棋步",
      sub: "國會換屆 × 地產 × 威懾",
      cards: ["1月眾院換屆最後窗口", "給中俄的西半球示範"],
    },
    4: {
      big: "逼 GAESA 選邊站！",
      sub: "掌控古巴 37% 經濟命脈",
      cards: ["只炸4座軍方倉庫警告", "不談就清除軍方金庫"],
    },
    5: {
      big: "為何不全面開戰？",
      sub: "完整拆解 5 個致命盤算",
      cards: ["點左下角看完整版", "下集深挖 GAESA 內幕"],
    },
  };
  const info = headlineMap[scene.sceneId] || headlineMap[1];

  return (
    <AbsoluteFill
      style={{
        background: `radial-gradient(circle at 28% 18%, ${accent}28 0%, #070E20 55%, #040710 100%)`,
      }}
    >
      <div
        style={{
          position: "absolute",
          inset: 0,
          backgroundImage:
            "linear-gradient(rgba(148,163,184,0.08) 1px, transparent 1px), linear-gradient(90deg, rgba(148,163,184,0.08) 1px, transparent 1px)",
          backgroundSize: "72px 72px",
        }}
      />

      <TopProgress label={scene.section} accent={accent} totalFrames={CUBA_AIRSTRIKE_SHORT_TOTAL_FRAMES} />

      <div
        style={{
          position: "absolute",
          top: 140,
          left: SAFE.left,
          right: SAFE.right,
          display: "flex",
          flexDirection: "column",
          gap: 28,
          transform: `translateY(${ty}px)`,
          opacity: op,
        }}
      >
        <div
          style={{
            fontFamily: FONT_DISPLAY,
            fontSize: 78,
            fontWeight: 900,
            color: "#FFFFFF",
            lineHeight: 1.12,
            textShadow: "0 8px 24px rgba(0,0,0,0.65)",
          }}
        >
          {info.big}
        </div>
        <div
          style={{
            display: "inline-flex",
            width: "fit-content",
            padding: "10px 26px",
            borderRadius: 16,
            backgroundColor: accent,
            color: THEME.ink,
            fontFamily: FONT_SANS,
            fontSize: 38,
            fontWeight: 900,
          }}
        >
          {info.sub}
        </div>

        <div
          style={{
            width: "100%",
            height: 600,
            borderRadius: 30,
            overflow: "hidden",
            border: `5px solid ${accent}88`,
            boxShadow: "0 20px 52px rgba(0,0,0,0.65)",
            backgroundColor: "#040812",
          }}
        >
          {useClip ? (
            <OffthreadVideo
              src={staticFile(`${ASSET_PREFIX}/clips/${scene.clipFile}`)}
              muted
              style={{ width: "100%", height: "100%", objectFit: "cover" }}
            />
          ) : (
            <Img
              src={staticFile(`${ASSET_PREFIX}/broll/${activeImg}`)}
              style={{
                width: "100%",
                height: "100%",
                objectFit: "cover",
                transform: `scale(${scale})`,
              }}
            />
          )}
        </div>

        <div style={{ display: "flex", flexDirection: "column", gap: 18 }}>
          {info.cards.map((cardText, ci) => {
            const activeIdx = frame < half ? 0 : 1;
            const isActive = ci === activeIdx;
            return (
              <div
                key={ci}
                style={{
                  display: "flex",
                  alignItems: "center",
                  gap: 20,
                  padding: "20px 28px",
                  borderRadius: 22,
                  backgroundColor: isActive ? "rgba(15, 23, 42, 0.94)" : "rgba(15, 23, 42, 0.50)",
                  border: `4px solid ${isActive ? accent : "rgba(255,255,255,0.16)"}`,
                  opacity: isActive ? 1 : 0.45,
                  boxShadow: isActive ? `0 0 28px ${accent}44` : "none",
                }}
              >
                <div
                  style={{
                    width: 48,
                    height: 48,
                    borderRadius: 999,
                    backgroundColor: isActive ? accent : "rgba(255,255,255,0.18)",
                    color: THEME.ink,
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "center",
                    fontFamily: FONT_SANS,
                    fontSize: 32,
                    fontWeight: 900,
                    flexShrink: 0,
                  }}
                >
                  {ci + 1}
                </div>
                <div
                  style={{
                    fontFamily: FONT_SANS,
                    fontSize: 44,
                    fontWeight: 900,
                    color: "#FFFFFF",
                  }}
                >
                  {cardText}
                </div>
              </div>
            );
          })}
        </div>
      </div>

      {scene.sceneId === 5 && (
        <div
          style={{
            position: "absolute",
            left: SAFE.left,
            bottom: 350,
            display: "inline-flex",
            width: "fit-content",
            alignItems: "center",
            gap: 14,
            padding: "14px 28px",
            borderRadius: 999,
            backgroundColor: THEME.amberBright,
            color: THEME.ink,
            fontFamily: FONT_SANS,
            fontSize: 38,
            fontWeight: 900,
            boxShadow: "0 10px 30px rgba(0,0,0,0.6)",
          }}
        >
          <span>↓ 點左下角看完整版</span>
        </div>
      )}
    </AbsoluteFill>
  );
};

export const CubaAirstrikeShortVideo: React.FC = () => {
  const frame = useCurrentFrame();
  const fontCss = `
    @font-face {
      font-family: 'OpenHuninn';
      src: url('${staticFile(`${ASSET_PREFIX}/fonts/jf-openhuninn-2.1.ttf`)}') format('truetype');
    }
    @font-face {
      font-family: 'GenYoMin';
      src: url('${staticFile(`${ASSET_PREFIX}/fonts/GenYoMin2TW-B.otf`)}') format('opentype');
      font-weight: bold;
    }
  `;

  return (
    <AbsoluteFill style={{ backgroundColor: THEME.bg }}>
      <style>{fontCss}</style>
      <Audio src={staticFile(`${ASSET_PREFIX}/${timelineData.audioFile}`)} />
      {SCENES.map((sc) => (
        <Sequence
          key={sc.scene}
          from={sc.startFrame}
          durationInFrames={sc.durationInFrames}
        >
          <SceneBody scene={sc} />
        </Sequence>
      ))}
      <SubtitleOverlay frame={frame} />
    </AbsoluteFill>
  );
};
