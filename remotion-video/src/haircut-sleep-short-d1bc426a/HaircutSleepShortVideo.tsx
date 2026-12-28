import React from "react";
import {
  AbsoluteFill,
  Audio,
  Img,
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

export const HAIRCUT_SLEEP_SHORT_TOTAL_FRAMES = timelineData.totalFrames;

interface SceneTiming {
  scene: string;
  sceneId: number;
  section: string;
  text: string;
  brollFiles: string[];
  clipFile: string;
  beatSplits: number[];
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

function getScene(id: string): SceneTiming {
  const s = SCENES.find((x) => x.scene === id);
  if (!s) throw new Error(`Missing scene ${id}`);
  return s;
}

/* ── Top Progress Bar & Section Pill ───────────────────────────────────────── */
const TopBar: React.FC<{ label: string; accent: string; totalFrames: number }> = ({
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
          backgroundColor: "rgba(255,255,255,0.16)",
          zIndex: 90,
        }}
      >
        <div style={{ height: "100%", width: `${pct}%`, backgroundColor: accent }} />
      </div>
      <div
        style={{
          position: "absolute",
          top: 42,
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
          letterSpacing: 1,
          boxShadow: "0 10px 26px rgba(0,0,0,0.5)",
          zIndex: 85,
        }}
      >
        {label}
      </div>
    </>
  );
};

/* ── Ken Burns Still Frame ─────────────────────────────────────────────────── */
const StillVisual: React.FC<{
  src: string;
  durationInFrames: number;
  zoomFrom?: number;
  zoomTo?: number;
  panXFrom?: number;
  panXTo?: number;
  objectPosition?: string;
}> = ({
  src,
  durationInFrames,
  zoomFrom = 1.04,
  zoomTo = 1.15,
  panXFrom = 0,
  panXTo = -18,
  objectPosition = "50% 35%",
}) => {
  const frame = useCurrentFrame();
  const scale = interpolate(frame, [0, Math.max(1, durationInFrames)], [zoomFrom, zoomTo], {
    extrapolateRight: "clamp",
  });
  const tx = interpolate(frame, [0, Math.max(1, durationInFrames)], [panXFrom, panXTo], {
    extrapolateRight: "clamp",
  });
  return (
    <Img
      src={staticFile(src)}
      style={{
        width: "100%",
        height: "100%",
        objectFit: "cover",
        objectPosition,
        transform: `scale(${scale}) translateX(${tx}px)`,
      }}
    />
  );
};

/* ── Progressive Highlight Card (10-14 chars, >=44px font) ─────────────────── */
const TrapCard: React.FC<{
  index: string;
  text: string;
  active: boolean;
  accent: string;
}> = ({ index, text, active, accent }) => {
  return (
    <div
      style={{
        display: "flex",
        alignItems: "center",
        gap: 20,
        padding: "20px 24px",
        borderRadius: 22,
        backgroundColor: active ? "rgba(18, 28, 48, 0.96)" : "rgba(10, 15, 26, 0.72)",
        border: active ? `5px solid ${accent}` : "3px solid rgba(255,255,255,0.16)",
        boxShadow: active ? `0 0 32px ${accent}55, 0 12px 28px rgba(0,0,0,0.5)` : "none",
        opacity: active ? 1 : 0.4,
      }}
    >
      <div
        style={{
          display: "inline-flex",
          alignItems: "center",
          justifyContent: "center",
          width: 62,
          height: 62,
          borderRadius: 16,
          backgroundColor: active ? accent : "rgba(255,255,255,0.14)",
          color: active ? THEME.ink : "#FFFFFF",
          fontFamily: FONT_SANS,
          fontSize: 34,
          fontWeight: 900,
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
          color: "#FFFFFF",
          lineHeight: 1.2,
        }}
      >
        {text}
      </div>
    </div>
  );
};

/* ── Scene 1: Frame-0 Peak-Action Shock (Scissors at Ear -> Drowsy Cape) ───── */
const Scene1Hook: React.FC<{ sc: SceneTiming }> = ({ sc }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const splitF = Math.round(sc.durationInFrames * sc.beatSplits[0]);
  const isB = frame >= splitF;
  const slam = spring({ frame, fps, config: { damping: 12, stiffness: 220 } });
  const shakeX = frame < 14 ? Math.sin(frame * 2.4) * (14 - frame) * 0.45 : 0;
  const glintX = interpolate(frame, [0, 36], [-240, 1180], { extrapolateRight: "clamp" });

  return (
    <AbsoluteFill style={{ backgroundColor: THEME.bgDeep }}>
      {/* Full-bleed high-tension salon visual right from Frame 0 */}
      <AbsoluteFill style={{ transform: `translateX(${shakeX}px)` }}>
        {!isB ? (
          <StillVisual
            src={sc.brollFiles[0]}
            durationInFrames={splitF}
            zoomFrom={1.08}
            zoomTo={1.2}
            panXFrom={10}
            panXTo={-18}
            objectPosition="55% 32%"
          />
        ) : (
          <StillVisual
            src={sc.brollFiles[1]}
            durationInFrames={sc.durationInFrames - splitF}
            zoomFrom={1.06}
            zoomTo={1.16}
            panXFrom={-10}
            panXTo={14}
            objectPosition="50% 28%"
          />
        )}
      </AbsoluteFill>

      {/* Specular scissor-blade light glint sweep on Frame 0-36 */}
      {!isB && (
        <div
          style={{
            position: "absolute",
            top: 0,
            bottom: 0,
            left: glintX,
            width: 140,
            background: "linear-gradient(90deg, transparent, rgba(255,255,255,0.28), transparent)",
            transform: "skewX(-22deg)",
            pointerEvents: "none",
          }}
        />
      )}

      {/* High-contrast dark gradient scrim for crisp mobile legibility */}
      <AbsoluteFill
        style={{
          background:
            "linear-gradient(180deg, rgba(4,7,15,0.82) 0%, rgba(4,7,15,0.24) 36%, rgba(4,7,15,0.22) 60%, rgba(4,7,15,0.92) 86%, rgba(4,7,15,0.98) 100%)",
        }}
      />

      {/* Top Shock Headline + Badge */}
      <div
        style={{
          position: "absolute",
          top: SAFE.top,
          left: SAFE.left,
          width: SAFE.contentWidth,
          display: "flex",
          flexDirection: "column",
          gap: 20,
          transform: `scale(${interpolate(slam, [0, 1], [1.08, 1])})`,
        }}
      >
        <div
          style={{
            display: "inline-flex",
            width: "fit-content",
            padding: "12px 26px",
            borderRadius: 16,
            backgroundColor: isB ? THEME.amberBright : THEME.crimson,
            color: isB ? THEME.ink : "#FFFFFF",
            fontFamily: FONT_SANS,
            fontSize: 38,
            fontWeight: 900,
            boxShadow: "0 10px 24px rgba(0,0,0,0.55)",
          }}
        >
          {isB ? "坐上剪髮椅直接秒睡" : "警告：剪刀就在耳邊"}
        </div>

        <div
          style={{
            fontFamily: FONT_DISPLAY,
            fontSize: 82,
            fontWeight: 900,
            color: "#FFFFFF",
            lineHeight: 1.15,
            textShadow: "0 8px 28px rgba(0,0,0,0.92)",
          }}
        >
          {isB ? (
            <>
              為什麼眼皮瞬間
              <br />
              <span style={{ color: THEME.amberBright }}>重得像灌鉛？</span>
            </>
          ) : (
            <>
              隨時可能剪壞
              <br />
              <span style={{ color: THEME.amberBright }}>大腦竟直接關機？</span>
            </>
          )}
        </div>
      </div>
    </AbsoluteFill>
  );
};

/* ── Scene 2: Awake Paradox (8hr Sleep + Black Coffee -> Real Salon Footage) ─ */
const Scene2Paradox: React.FC<{ sc: SceneTiming }> = ({ sc }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const splitF = Math.round(sc.durationInFrames * sc.beatSplits[0]);
  const isB = frame >= splitF;
  const pop = spring({ frame: isB ? frame - splitF : frame, fps, config: { damping: 14, stiffness: 190 } });

  return (
    <AbsoluteFill
      style={{
        background: "linear-gradient(180deg, #070D19 0%, #0F172A 55%, #070D19 100%)",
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
          gap: 24,
        }}
      >
        <div
          style={{
            fontFamily: FONT_DISPLAY,
            fontSize: 72,
            fontWeight: 900,
            color: "#FFFFFF",
            lineHeight: 1.16,
          }}
        >
          {isB ? (
            <>
              斗篷一圍上
              <br />
              <span style={{ color: THEME.crimson }}>不到 5 分鐘斷電</span>
            </>
          ) : (
            <>
              睡滿 <span style={{ color: THEME.cyan }}>8 小時</span>
              <br />
              還喝了黑咖啡
            </>
          )}
        </div>

        {/* Framed Visual: AI Still -> Real Salon Trimming Footage */}
        <div
          style={{
            width: "100%",
            height: 540,
            borderRadius: 28,
            overflow: "hidden",
            border: `6px solid ${isB ? THEME.crimson : THEME.amberBright}`,
            boxShadow: "0 20px 48px rgba(0,0,0,0.65)",
            backgroundColor: "#04070F",
          }}
        >
          {!isB ? (
            <StillVisual
              src={sc.brollFiles[0]}
              durationInFrames={splitF}
              zoomFrom={1.04}
              zoomTo={1.14}
              objectPosition="50% 25%"
            />
          ) : (
            <Video
              src={staticFile(sc.clipFile)}
              muted
              style={{
                width: "100%",
                height: "100%",
                objectFit: "cover",
                objectPosition: "50% 35%",
              }}
            />
          )}
        </div>

        {/* Contrast Stat Pill */}
        <div
          style={{
            display: "flex",
            justifyContent: "space-between",
            alignItems: "center",
            padding: "22px 28px",
            borderRadius: 24,
            backgroundColor: THEME.surface,
            border: `4px solid ${isB ? THEME.crimson : THEME.cyan}`,
            transform: `scale(${interpolate(pop, [0, 1], [0.94, 1])})`,
          }}
        >
          <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
            <div style={{ fontFamily: FONT_SANS, fontSize: 34, fontWeight: 700, color: THEME.muted }}>
              {isB ? "理髮椅實測狀態" : "進店前清醒指標"}
            </div>
            <div style={{ fontFamily: FONT_SANS, fontSize: 48, fontWeight: 900, color: "#FFFFFF" }}>
              {isB ? "大腦被強制關機" : "體力與咖啡因拉滿"}
            </div>
          </div>
          <div
            style={{
              fontFamily: FONT_SANS,
              fontSize: 88,
              fontWeight: 900,
              color: isB ? THEME.crimson : THEME.cyan,
              lineHeight: 1,
            }}
          >
            {isB ? "5m" : "8h"}
          </div>
        </div>
      </div>
    </AbsoluteFill>
  );
};

/* ── Scene 3: Credibility Cue — 3 Locked Physiological Traps (Zero Spoiler!) ── */
const Scene3Credibility: React.FC<{ sc: SceneTiming }> = ({ sc }) => {
  const frame = useCurrentFrame();
  const s1 = Math.round(sc.durationInFrames * sc.beatSplits[0]);
  const s2 = Math.round(sc.durationInFrames * sc.beatSplits[1]);
  const activeIdx = frame < s1 ? 0 : frame < s2 ? 1 : 2;
  const pulse = 0.5 + 0.5 * Math.sin(frame * 0.22);

  return (
    <AbsoluteFill
      style={{
        background: "radial-gradient(circle at 50% 18%, #162447 0%, #070D19 68%, #04070F 100%)",
      }}
    >
      {/* Subtle decorative neural ring (pure geometry, zero text) */}
      <svg
        width={1080}
        height={1920}
        style={{ position: "absolute", inset: 0, opacity: 0.16, pointerEvents: "none" }}
      >
        <circle cx={540} cy={460} r={260 + pulse * 18} fill="none" stroke={THEME.cyan} strokeWidth={5} strokeDasharray="16 14" />
        <circle cx={540} cy={460} r={390} fill="none" stroke={THEME.amberBright} strokeWidth={4} strokeDasharray="8 18" />
      </svg>

      <div
        style={{
          position: "absolute",
          top: SAFE.top,
          left: SAFE.left,
          width: SAFE.contentWidth,
          display: "flex",
          flexDirection: "column",
          gap: 22,
        }}
      >
        <div
          style={{
            display: "inline-flex",
            width: "fit-content",
            padding: "10px 24px",
            borderRadius: 14,
            backgroundColor: THEME.cyan,
            color: THEME.ink,
            fontFamily: FONT_SANS,
            fontSize: 34,
            fontWeight: 900,
          }}
        >
          不是你太累・三重感官劫持
        </div>

        <div
          style={{
            fontFamily: FONT_DISPLAY,
            fontSize: 68,
            fontWeight: 900,
            color: "#FFFFFF",
            lineHeight: 1.15,
          }}
        >
          理髮椅同時觸發
          <br />
          <span style={{ color: THEME.amberBright }}>3 個生理關機陷阱</span>
        </div>

        {/* Compact framed visual */}
        <div
          style={{
            width: "100%",
            height: 340,
            borderRadius: 24,
            overflow: "hidden",
            border: `5px solid ${THEME.amberBright}`,
            boxShadow: "0 16px 36px rgba(0,0,0,0.55)",
          }}
        >
          <StillVisual
            src={sc.brollFiles[0]}
            durationInFrames={sc.durationInFrames}
            zoomFrom={1.03}
            zoomTo={1.12}
            objectPosition="50% 35%"
          />
        </div>

        {/* Progressive Highlighting: 3 locked cards, <=12 CJK chars each, >=44px font */}
        <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
          <TrapCard index="01" text="頭皮密集觸覺開關 🔒" active={activeIdx === 0} accent={THEME.amberBright} />
          <TrapCard index="02" text="理髮廳聲波視覺屏蔽 🔒" active={activeIdx === 1} accent={THEME.rose} />
          <TrapCard index="03" text="繞過理性的致命開關 🔒" active={activeIdx === 2} accent={THEME.crimson} />
        </div>
      </div>
    </AbsoluteFill>
  );
};

/* ── Scene 4: Escalation — Brain Alertness Drops to 0% ─────────────────────── */
const Scene4Escalation: React.FC<{ sc: SceneTiming }> = ({ sc }) => {
  const frame = useCurrentFrame();
  const splitF = Math.round(sc.durationInFrames * sc.beatSplits[0]);
  const isB = frame >= splitF;
  const alertPct = Math.round(
    interpolate(frame, [0, sc.durationInFrames * 0.85], [100, 0], {
      extrapolateLeft: "clamp",
      extrapolateRight: "clamp",
    })
  );
  const barColor = alertPct > 50 ? THEME.amberBright : THEME.crimson;

  return (
    <AbsoluteFill style={{ backgroundColor: THEME.bgDeep }}>
      <AbsoluteFill>
        {!isB ? (
          <StillVisual
            src={sc.brollFiles[0]}
            durationInFrames={splitF}
            zoomFrom={1.05}
            zoomTo={1.15}
            objectPosition="50% 26%"
          />
        ) : (
          <StillVisual
            src={sc.brollFiles[1]}
            durationInFrames={sc.durationInFrames - splitF}
            zoomFrom={1.04}
            zoomTo={1.14}
            objectPosition="78% 28%"
          />
        )}
      </AbsoluteFill>

      <AbsoluteFill
        style={{
          background:
            "linear-gradient(180deg, rgba(4,7,15,0.88) 0%, rgba(4,7,15,0.34) 44%, rgba(4,7,15,0.92) 82%, rgba(4,7,15,0.98) 100%)",
        }}
      />

      <div
        style={{
          position: "absolute",
          top: SAFE.top,
          left: SAFE.left,
          width: SAFE.contentWidth,
          display: "flex",
          flexDirection: "column",
          gap: 22,
        }}
      >
        <div
          style={{
            display: "inline-flex",
            width: "fit-content",
            padding: "10px 24px",
            borderRadius: 16,
            backgroundColor: THEME.crimson,
            color: "#FFFFFF",
            fontFamily: FONT_SANS,
            fontSize: 36,
            fontWeight: 900,
          }}
        >
          {isB ? "大腦誤判：絕對安全" : "拼命警告：頭不能亂晃"}
        </div>

        <div
          style={{
            fontFamily: FONT_DISPLAY,
            fontSize: 74,
            fontWeight: 900,
            color: "#FFFFFF",
            lineHeight: 1.15,
            textShadow: "0 6px 24px rgba(0,0,0,0.9)",
          }}
        >
          理智越想撐住
          <br />
          <span style={{ color: THEME.amberBright }}>大腦越直接斷電</span>
        </div>

        {/* Live Alertness Power-Down Meter */}
        <div
          style={{
            marginTop: 12,
            padding: "24px 28px",
            borderRadius: 24,
            backgroundColor: THEME.surfaceDark,
            border: `4px solid ${barColor}`,
            boxShadow: "0 18px 40px rgba(0,0,0,0.65)",
            display: "flex",
            flexDirection: "column",
            gap: 14,
          }}
        >
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "baseline" }}>
            <div style={{ fontFamily: FONT_SANS, fontSize: 38, fontWeight: 900, color: "#FFFFFF" }}>
              大腦警戒系統
            </div>
            <div style={{ fontFamily: FONT_SANS, fontSize: 84, fontWeight: 900, color: barColor, lineHeight: 1 }}>
              {alertPct}%
            </div>
          </div>
          <div
            style={{
              width: "100%",
              height: 26,
              borderRadius: 999,
              backgroundColor: "rgba(255,255,255,0.16)",
              overflow: "hidden",
            }}
          >
            <div
              style={{
                width: `${alertPct}%`,
                height: "100%",
                borderRadius: 999,
                backgroundColor: barColor,
              }}
            />
          </div>
          <div style={{ fontFamily: FONT_SANS, fontSize: 36, fontWeight: 700, color: THEME.amberSoft }}>
            {alertPct < 25 ? "⚡ 總電源強制拉下：進入休眠" : "意識警戒急速崩潰中..."}
          </div>
        </div>
      </div>
    </AbsoluteFill>
  );
};

/* ── Scene 5: Zero-Pause Spoken Bridge CTA to Bottom-Left Related Video ────── */
const Scene5BridgeCta: React.FC<{ sc: SceneTiming }> = ({ sc }) => {
  const frame = useCurrentFrame();
  const splitF = Math.round(sc.durationInFrames * sc.beatSplits[0]);
  const isB = frame >= splitF;
  const pulse = 1 + 0.03 * Math.sin(frame * 0.28);
  const arrowDiag = 8 * Math.sin(frame * 0.34);

  return (
    <AbsoluteFill
      style={{
        background: "linear-gradient(180deg, #091124 0%, #070D19 65%, #04070F 100%)",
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
          gap: 24,
        }}
      >
        <div
          style={{
            fontFamily: FONT_DISPLAY,
            fontSize: 72,
            fontWeight: 900,
            color: "#FFFFFF",
            lineHeight: 1.15,
            textShadow: "0 6px 20px rgba(0,0,0,0.85)",
          }}
        >
          哪 3 個生理開關
          <br />
          <span style={{ color: THEME.amberBright }}>把你大腦強制關機？</span>
        </div>

        <div
          style={{
            width: "100%",
            height: 450,
            borderRadius: 26,
            overflow: "hidden",
            border: `6px solid ${THEME.amberBright}`,
            boxShadow: "0 20px 46px rgba(0,0,0,0.65)",
          }}
        >
          <StillVisual
            src={isB ? sc.brollFiles[1] : sc.brollFiles[0]}
            durationInFrames={sc.durationInFrames}
            zoomFrom={1.03}
            zoomTo={1.12}
            objectPosition="50% 30%"
          />
        </div>

        <TrapCard index="▶" text="完整版一次揭曉 3 大陷阱" active={true} accent={THEME.amberBright} />
      </div>

      {/* High-contrast Related Video CTA strictly above YouTube 420-460px bottom overlay */}
      <div
        style={{
          position: "absolute",
          bottom: 468,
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
            background: "linear-gradient(90deg, #FFD000 0%, #F59E0B 100%)",
            border: "5px solid #FFFFFF",
            boxShadow: "0 16px 40px rgba(253, 184, 0, 0.5)",
            textAlign: "center",
            transform: `scale(${pulse})`,
          }}
        >
          <div
            style={{
              fontFamily: FONT_SANS,
              fontSize: 38,
              fontWeight: 900,
              color: "#050A14",
            }}
          >
            ↙ 揭曉大腦關機的3個陷阱｜點左下角看完整版
          </div>
        </div>
        <div
          style={{
            alignSelf: "flex-start",
            paddingLeft: 8,
            fontFamily: FONT_SANS,
            fontSize: 42,
            fontWeight: 900,
            color: THEME.amberBright,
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

/* ── Mobile-First Large Captions (>=58px, High-Contrast Pill) ──────────────── */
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
          display: "inline-flex",
          width: "fit-content",
          maxWidth: "100%",
          padding: "16px 26px",
          borderRadius: 20,
          backgroundColor: "rgba(7, 11, 20, 0.94)",
          border: `4px solid ${THEME.amberBright}`,
          boxShadow: "0 14px 36px rgba(0,0,0,0.7)",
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

export const HaircutSleepShortVideo: React.FC = () => {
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
  const s2 = getScene("s02_paradox");
  const s3 = getScene("s03_credibility");
  const s4 = getScene("s04_escalation");
  const s5 = getScene("s05_bridge_cta");
  const active = SCENES.find((s) => frame >= s.startFrame && frame < s.endFrame) ?? s5;

  return (
    <AbsoluteFill style={{ backgroundColor: THEME.bg }}>
      <style>{fontCss}</style>

      {/* Single pre-mixed -14 LUFS stereo master */}
      <Audio src={staticFile(timelineData.masterAudio)} />

      <Sequence from={s1.startFrame} durationInFrames={s1.durationInFrames}>
        <Scene1Hook sc={s1} />
      </Sequence>
      <Sequence from={s2.startFrame} durationInFrames={s2.durationInFrames}>
        <Scene2Paradox sc={s2} />
      </Sequence>
      <Sequence from={s3.startFrame} durationInFrames={s3.durationInFrames}>
        <Scene3Credibility sc={s3} />
      </Sequence>
      <Sequence from={s4.startFrame} durationInFrames={s4.durationInFrames}>
        <Scene4Escalation sc={s4} />
      </Sequence>
      <Sequence from={s5.startFrame} durationInFrames={s5.durationInFrames}>
        <Scene5BridgeCta sc={s5} />
      </Sequence>

      <TopBar
        label={active.section}
        accent={THEME.amberBright}
        totalFrames={HAIRCUT_SLEEP_SHORT_TOTAL_FRAMES}
      />

      {/* Lifted above CTA pill on Scene 5 so zero collision occurs */}
      <ShortsCaptions bottomPx={active.scene === "s05_bridge_cta" ? 684 : SAFE.subtitleBottom} />
    </AbsoluteFill>
  );
};
