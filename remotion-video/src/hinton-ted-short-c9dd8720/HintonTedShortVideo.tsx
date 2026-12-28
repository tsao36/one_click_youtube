import React from "react";
import {
  AbsoluteFill,
  Audio,
  Sequence,
  Video,
  interpolate,
  spring,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import timelineData from "./timeline.json";
import { ASSET_PREFIX, FONT_DISPLAY, FONT_SANS, SAFE, THEME } from "./theme";

export const HINTON_TED_SHORT_TOTAL_FRAMES = timelineData.totalFrames;

interface SceneTiming {
  scene: string;
  section: string;
  kind: "narrator" | "interview";
  text: string;
  enQuote: string;
  clipFile: string;
  stillFile: string;
  startFrame: number;
  endFrame: number;
  durationInFrames: number;
  durationSec: number;
  beatSplits: number[];
}

interface SubtitleCue {
  text: string;
  startFrame: number;
  endFrame: number;
}

const SCENES = timelineData.scenes as unknown as SceneTiming[];
const SUBTITLES = timelineData.subtitles as unknown as SubtitleCue[];

function getScene(id: string): SceneTiming {
  const s = SCENES.find((x) => x.scene === id);
  if (!s) throw new Error(`Missing scene ${id}`);
  return s;
}

const TopBar: React.FC<{ label: string; accent: string; totalFrames: number; isInterview?: boolean }> = ({
  label,
  accent,
  totalFrames,
  isInterview = false,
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
          backgroundColor: "rgba(255,255,255,0.16)",
          zIndex: 90,
        }}
      >
        <div style={{ height: "100%", width: `${pct}%`, backgroundColor: accent }} />
      </div>
      <div
        style={{
          position: "absolute",
          top: 48,
          left: SAFE.left,
          display: "flex",
          alignItems: "center",
          gap: 14,
          zIndex: 85,
        }}
      >
        <div
          style={{
            padding: "10px 26px",
            borderRadius: 999,
            backgroundColor: isInterview ? THEME.crimson : THEME.ink,
            border: `4px solid ${isInterview ? "#FFFFFF" : accent}`,
            color: isInterview ? "#FFFFFF" : accent,
            fontFamily: FONT_SANS,
            fontSize: 34,
            fontWeight: 900,
            letterSpacing: 1,
            boxShadow: "0 10px 26px rgba(0,0,0,0.45)",
          }}
        >
          {isInterview ? `● ${label}` : label}
        </div>
      </div>
    </>
  );
};

const BulletCard: React.FC<{
  index: number;
  text: string;
  active: boolean;
  accent?: string;
}> = ({ index, text, active, accent = THEME.yellow }) => {
  return (
    <div
      style={{
        display: "flex",
        alignItems: "center",
        gap: 18,
        padding: "18px 24px",
        borderRadius: 20,
        backgroundColor: active ? "#FFFFFF" : "rgba(20, 18, 16, 0.72)",
        border: active ? `5px solid ${THEME.ink}` : "3px solid rgba(255,255,255,0.18)",
        boxShadow: active ? `8px 8px 0 ${THEME.ink}` : "none",
        opacity: active ? 1 : 0.42,
      }}
    >
      <div
        style={{
          width: 48,
          height: 48,
          borderRadius: 999,
          backgroundColor: active ? accent : "rgba(255,255,255,0.18)",
          color: active ? THEME.ink : "#FFFFFF",
          fontFamily: FONT_SANS,
          fontSize: 34,
          fontWeight: 900,
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          flexShrink: 0,
        }}
      >
        {index}
      </div>
      <div
        style={{
          fontFamily: FONT_SANS,
          fontSize: 44,
          fontWeight: 900,
          color: active ? THEME.ink : "#F8FAFC",
          lineHeight: 1.2,
        }}
      >
        {text}
      </div>
    </div>
  );
};

const PosterYellowBackdrop: React.FC = () => (
  <AbsoluteFill
    style={{
      background: "radial-gradient(circle at 22% 18%, #FFD23F 0%, #FDB800 58%, #EAA600 100%)",
    }}
  >
    <div
      style={{
        position: "absolute",
        inset: 22,
        borderRadius: 28,
        border: `8px solid ${THEME.ink}`,
        pointerEvents: "none",
      }}
    />
  </AbsoluteFill>
);

const MediaFrame: React.FC<{
  clipFile: string;
  accent: string;
  height: number;
  objectPosition?: string;
}> = ({ clipFile, accent, height, objectPosition = "50% 25%" }) => (
  <div
    style={{
      width: "100%",
      height,
      borderRadius: 26,
      overflow: "hidden",
      border: `6px solid ${accent}`,
      boxShadow: `10px 10px 0 ${THEME.ink}, 0 22px 46px rgba(0,0,0,0.45)`,
      backgroundColor: "#04060B",
    }}
  >
    <Video
      src={staticFile(clipFile)}
      muted
      style={{
        width: "100%",
        height: "100%",
        objectFit: "cover",
        objectPosition,
      }}
    />
  </div>
);

/* ── Scene 1: Same-Question Open Loop Hook ─────────────────────────────────── */
const Scene1Hook: React.FC<{ sc: SceneTiming }> = ({ sc }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const splitF = Math.round(sc.durationInFrames * sc.beatSplits[0]);
  const slam = spring({ frame, fps, config: { damping: 12, stiffness: 220 } });
  const isB = frame >= splitF;

  return (
    <AbsoluteFill>
      <PosterYellowBackdrop />
      <div
        style={{
          position: "absolute",
          top: SAFE.top,
          left: SAFE.left,
          width: SAFE.contentWidth,
          display: "flex",
          flexDirection: "column",
          gap: 28,
          transform: `scale(${interpolate(slam, [0, 1], [1.08, 1])})`,
        }}
      >
        <div
          style={{
            alignSelf: "flex-start",
            padding: "12px 26px",
            borderRadius: 16,
            backgroundColor: THEME.crimson,
            color: "#FFFFFF",
            fontFamily: FONT_SANS,
            fontSize: 38,
            fontWeight: 900,
            boxShadow: `6px 6px 0 ${THEME.ink}`,
          }}
        >
          {isB ? "走錯一步恐失控" : "黃仁勳說 2030 風險 = 0"}
        </div>

        <div
          style={{
            fontFamily: FONT_DISPLAY,
            fontSize: isB ? 86 : 82,
            fontWeight: 900,
            color: THEME.ink,
            lineHeight: 1.14,
          }}
        >
          {isB ? (
            <>
              恐淪為{" "}
              <span
                style={{
                  color: "#FFFFFF",
                  WebkitTextStroke: `9px ${THEME.ink}`,
                  paintOrder: "stroke fill",
                  textShadow: `6px 6px 0 ${THEME.ink}`,
                }}
              >
                AI 奴隸？
              </span>
            </>
          ) : (
            <>
              當場反擊黃仁勳
              <br />
              教父急發警告！
            </>
          )}
        </div>

        <MediaFrame clipFile={sc.clipFile} accent={THEME.ink} height={560} objectPosition="52% 18%" />

        <BulletCard
          index={1}
          text={isB ? "在維也納TED現場直言" : "2024諾貝爾物理學獎得主"}
          active={true}
        />
      </div>
    </AbsoluteFill>
  );
};

/* ── Scene 2: Original Hinton Audio Proof (6.5s) ───────────────────────────── */
const Scene2Interview: React.FC<{ sc: SceneTiming }> = ({ sc }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const enter = spring({ frame, fps, config: { damping: 14, stiffness: 180 } });

  return (
    <AbsoluteFill
      style={{
        background: "radial-gradient(circle at 50% 20%, #1F183B 0%, #090C16 60%, #04060B 100%)",
      }}
    >
      <div
        style={{
          position: "absolute",
          top: SAFE.top,
          left: SAFE.left,
          width: SAFE.contentWidth,
          display: "flex",
          flexDirection: "column",
          gap: 30,
          opacity: enter,
          transform: `translateY(${interpolate(enter, [0, 1], [18, 0])}px)`,
        }}
      >
        <div
          style={{
            fontFamily: FONT_DISPLAY,
            fontSize: 70,
            fontWeight: 900,
            color: "#FFFFFF",
            lineHeight: 1.18,
            textShadow: "0 6px 18px rgba(0,0,0,0.8)",
          }}
        >
          「說風險為零
          <br />
          <span style={{ color: THEME.yellowBright }}>才不負責任！</span>」
        </div>

        <div
          style={{
            width: "100%",
            height: 760,
            borderRadius: 26,
            overflow: "hidden",
            border: `6px solid ${THEME.crimson}`,
            boxShadow: "0 24px 56px rgba(0,0,0,0.7)",
          }}
        >
          <Video
            src={staticFile(sc.clipFile)}
            muted
            style={{
              width: "100%",
              height: "100%",
              objectFit: "cover",
              objectPosition: "62% 20%",
            }}
          />
        </div>
      </div>
    </AbsoluteFill>
  );
};

/* ── Scene 3: Summary-Level Credibility Cue Only (no punchline spoilers) ───── */
const Scene3Credibility: React.FC<{ sc: SceneTiming }> = ({ sc }) => {
  const frame = useCurrentFrame();
  const splitF = Math.round(sc.durationInFrames * sc.beatSplits[0]);
  const isB = frame >= splitF;

  return (
    <AbsoluteFill>
      <PosterYellowBackdrop />
      <div
        style={{
          position: "absolute",
          top: SAFE.top,
          left: SAFE.left,
          width: SAFE.contentWidth,
          display: "flex",
          flexDirection: "column",
          gap: 26,
        }}
      >
        <div
          style={{
            display: "flex",
            alignItems: "baseline",
            gap: 18,
            fontFamily: FONT_DISPLAY,
            fontWeight: 900,
            color: THEME.ink,
          }}
        >
          <span
            style={{
              fontSize: 102,
              color: "#FFFFFF",
              WebkitTextStroke: `10px ${THEME.ink}`,
              paintOrder: "stroke fill",
              textShadow: `7px 7px 0 ${THEME.ink}`,
              lineHeight: 1,
            }}
          >
            {isB ? "看不透" : "早3年"}
          </span>
          <span style={{ fontSize: 54, lineHeight: 1.12 }}>
            {isB ? "AI 內部運作" : "看準輝達的他"}
          </span>
        </div>

        <MediaFrame clipFile={sc.clipFile} accent={THEME.ink} height={510} objectPosition="54% 18%" />

        <div style={{ display: "flex", flexDirection: "column", gap: 18 }}>
          <BulletCard index={1} text="當年比黃仁勳早三年押對" active={!isB} />
          <BulletCard index={2} text="如今坦言連教父也看不透" active={isB} />
        </div>
      </div>
    </AbsoluteFill>
  );
};

/* ── Scene 4: Single Paradox Escalation ────────────────────────────────────── */
const Scene4Paradox: React.FC<{ sc: SceneTiming }> = ({ sc }) => {
  const frame = useCurrentFrame();
  const splitF = Math.round(sc.durationInFrames * sc.beatSplits[0]);
  const isB = frame >= splitF;

  return (
    <AbsoluteFill
      style={{
        background: "radial-gradient(circle at 50% 20%, #1E293B 0%, #090C16 62%, #04060B 100%)",
      }}
    >
      <div
        style={{
          position: "absolute",
          top: SAFE.top,
          left: SAFE.left,
          width: SAFE.contentWidth,
          display: "flex",
          flexDirection: "column",
          gap: 28,
        }}
      >
        <div
          style={{
            fontFamily: FONT_DISPLAY,
            fontSize: 74,
            fontWeight: 900,
            color: "#FFFFFF",
            lineHeight: 1.16,
            textShadow: "0 6px 20px rgba(0,0,0,0.85)",
          }}
        >
          {isB ? (
            <>
              竟然<span style={{ color: THEME.yellowBright }}>非合作不可？</span>
              <br />
              只靠一句唯一鐵律
            </>
          ) : (
            <>
              美中算力搶破頭
              <br />
              <span style={{ color: THEME.yellowBright }}>竟可能聯手？</span>
            </>
          )}
        </div>

        <MediaFrame clipFile={sc.clipFile} accent={THEME.yellowBright} height={510} objectPosition="54% 18%" />

        <div style={{ display: "flex", flexDirection: "column", gap: 18 }}>
          <BulletCard index={1} text="美中科技戰全面升溫" active={!isB} />
          <BulletCard index={2} text="卻有一句鐵律讓雙方聯手" active={isB} />
        </div>
      </div>
    </AbsoluteFill>
  );
};

/* ── Scene 5: Unresolved Open Loop Bridge CTA ──────────────────────────────── */
const Scene5BridgeCta: React.FC<{ sc: SceneTiming }> = ({ sc }) => {
  const frame = useCurrentFrame();
  const pulse = 1 + Math.sin(frame * 0.24) * 0.032;
  const arrowDiag = Math.sin(frame * 0.3) * 7;

  return (
    <AbsoluteFill
      style={{
        background: "radial-gradient(circle at 50% 22%, #1E293B 0%, #090C16 65%, #04060B 100%)",
      }}
    >
      <div
        style={{
          position: "absolute",
          top: SAFE.top,
          left: SAFE.left,
          width: SAFE.contentWidth,
          display: "flex",
          flexDirection: "column",
          gap: 26,
        }}
      >
        <div
          style={{
            fontFamily: FONT_DISPLAY,
            fontSize: 74,
            fontWeight: 900,
            color: "#FFFFFF",
            lineHeight: 1.15,
            textShadow: "0 6px 20px rgba(0,0,0,0.85)",
          }}
        >
          能救人類的
          <br />
          <span style={{ color: THEME.yellowBright }}>超智慧唯一鐵律</span>
        </div>

        <MediaFrame clipFile={sc.clipFile} accent={THEME.yellowBright} height={470} objectPosition="54% 18%" />

        <BulletCard index={1} text="辛頓於維也納TED親口揭曉" active={true} />
      </div>

      {/* High-contrast Related Video CTA strictly above YouTube 420px bottom overlay */}
      <div
        style={{
          position: "absolute",
          bottom: 472,
          left: SAFE.left,
          width: SAFE.contentWidth,
          display: "flex",
          flexDirection: "column",
          gap: 10,
          zIndex: 70,
        }}
      >
        <div
          style={{
            width: "100%",
            padding: "22px 24px",
            borderRadius: 24,
            background: "linear-gradient(90deg, #FFD000 0%, #FF8C00 100%)",
            border: "5px solid #FFFFFF",
            boxShadow: "0 16px 40px rgba(255, 208, 0, 0.55)",
            textAlign: "center",
            transform: `scale(${pulse})`,
          }}
        >
          <div
            style={{
              fontFamily: FONT_SANS,
              fontSize: 40,
              fontWeight: 900,
              color: "#050A14",
            }}
          >
            ↙ 那句唯一鐵律是什麼｜點左下角看完整版
          </div>
        </div>
        <div
          style={{
            alignSelf: "flex-start",
            paddingLeft: 8,
            fontFamily: FONT_SANS,
            fontSize: 42,
            fontWeight: 900,
            color: THEME.yellowBright,
            transform: `translate(${-arrowDiag}px, ${arrowDiag}px)`,
            textShadow: "0 5px 14px rgba(0,0,0,0.95)",
          }}
        >
          ↙↙ 完整版相關影片
        </div>
      </div>
    </AbsoluteFill>
  );
};

const ShortsCaptions: React.FC<{ bottomPx: number }> = ({ bottomPx }) => {
  const frame = useCurrentFrame();
  const cue = SUBTITLES.find((s) => frame >= s.startFrame && frame < s.endFrame);
  if (!cue) return null;

  return (
    <div
      style={{
        position: "absolute",
        left: SAFE.left,
        width: SAFE.contentWidth,
        bottom: bottomPx,
        display: "flex",
        justifyContent: "center",
        zIndex: 80,
      }}
    >
      <div
        style={{
          padding: "16px 26px",
          borderRadius: 20,
          backgroundColor: "rgba(10, 12, 18, 0.94)",
          border: `4px solid ${THEME.yellow}`,
          boxShadow: "0 14px 36px rgba(0,0,0,0.65)",
          fontFamily: FONT_SANS,
          fontSize: 58,
          fontWeight: 900,
          color: "#FFFFFF",
          lineHeight: 1.24,
          textAlign: "center",
        }}
      >
        {cue.text}
      </div>
    </div>
  );
};

export const HintonTedShortVideo: React.FC = () => {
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

  const s1 = getScene("s01_hook");
  const s2 = getScene("s02_interview_clapback");
  const s3 = getScene("s03_credibility_cue");
  const s4 = getScene("s04_paradox_escalation");
  const s5 = getScene("s05_bridge_cta");
  const active = SCENES.find((s) => frame >= s.startFrame && frame < s.endFrame) ?? s5;

  return (
    <AbsoluteFill style={{ backgroundColor: THEME.bg }}>
      <style>{fontCss}</style>

      {/* Single pre-mixed -14 LUFS stereo master (narrator-only EQ-carved music, 0 bleed on interview) */}
      <Audio src={staticFile(timelineData.masterAudio)} />

      <Sequence from={s1.startFrame} durationInFrames={s1.durationInFrames}>
        <Scene1Hook sc={s1} />
      </Sequence>
      <Sequence from={s2.startFrame} durationInFrames={s2.durationInFrames}>
        <Scene2Interview sc={s2} />
      </Sequence>
      <Sequence from={s3.startFrame} durationInFrames={s3.durationInFrames}>
        <Scene3Credibility sc={s3} />
      </Sequence>
      <Sequence from={s4.startFrame} durationInFrames={s4.durationInFrames}>
        <Scene4Paradox sc={s4} />
      </Sequence>
      <Sequence from={s5.startFrame} durationInFrames={s5.durationInFrames}>
        <Scene5BridgeCta sc={s5} />
      </Sequence>

      <TopBar
        label={active.section}
        accent={THEME.yellowBright}
        totalFrames={HINTON_TED_SHORT_TOTAL_FRAMES}
        isInterview={active.kind === "interview"}
      />

      {/* Lifted above CTA pill on Scene 5 so zero collision occurs */}
      <ShortsCaptions bottomPx={active.scene === "s05_bridge_cta" ? 680 : SAFE.subtitleBottom} />
    </AbsoluteFill>
  );
};
