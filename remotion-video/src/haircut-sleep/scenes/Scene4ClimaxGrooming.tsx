import React from "react";
import {
  AbsoluteFill,
  Sequence,
  interpolate,
  spring,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import {
  CalloutPill,
  CinemaFrame,
  HudTitleBlock,
  NeuralBackdrop,
  RealClipFrame,
  SceneWindow,
} from "../components/SharedHud";
import { FONT_MONO, FONT_SANS, LAYOUT, THEME } from "../theme";

export const Scene5ClimaxGrooming: React.FC<{
  scenes: Record<string, SceneWindow>;
}> = ({ scenes }) => {
  const s16 = scenes.s16;
  const s17 = scenes.s17;
  const s18 = scenes.s18;
  const s19 = scenes.s19;
  const s20 = scenes.s20;

  return (
    <AbsoluteFill>
      {s16 && (
        <Sequence from={s16.localStart} durationInFrames={s16.durationFrames + 12}>
          <SocialGroomingReveal durationFrames={s16.durationFrames} />
        </Sequence>
      )}
      {s17 && (
        <Sequence from={s17.localStart} durationInFrames={s17.durationFrames + 12}>
          <NeurochemicalCascadeHud durationFrames={s17.durationFrames} />
        </Sequence>
      )}
      {s18 && (
        <Sequence from={s18.localStart} durationInFrames={s18.durationFrames + 12}>
          <CinemaFrame
            src="haircut-sleep/broll/s18_modern_relax_bridge.png"
            durationFrames={s18.durationFrames + 12}
            motion="slow_zoom_in"
            callout="大腦網狀活化系統誤判"
            accent={THEME.amber}
          >
            <ResonanceRings />
          </CinemaFrame>
        </Sequence>
      )}
      {s19 && (
        <Sequence from={s19.localStart} durationInFrames={s19.durationFrames + 12}>
          <RasSwitchHud durationFrames={s19.durationFrames} />
        </Sequence>
      )}
      {s20 && (
        <Sequence from={s20.localStart} durationInFrames={s20.durationFrames + 22}>
          <PowerShutdownScene durationFrames={s20.durationFrames} />
        </Sequence>
      )}
    </AbsoluteFill>
  );
};

/** Scene #16: Real BBC Earth primate grooming clip + AI wildlife still + 15%–20% stat */
const SocialGroomingReveal: React.FC<{ durationFrames: number }> = ({ durationFrames }) => {
  const frame = useCurrentFrame();
  const t = frame / Math.max(1, durationFrames);
  const showRealClip = t < 0.56;

  return (
    <AbsoluteFill>
      {showRealClip ? (
        <>
          <NeuralBackdrop accent={THEME.amber} warm />
          <div
            style={{
              position: "absolute",
              inset: 0,
              display: "flex",
              flexDirection: "column",
              alignItems: "center",
              justifyContent: "center",
              paddingTop: 118,
              paddingBottom: 158,
            }}
          >
            <RealClipFrame
              src="haircut-sleep/clips/clip_grooming.mp4"
              sourceLabel="資料來源：BBC Earth"
              loopDurationFrames={240}
              widthPct={74}
              accent={THEME.amber}
            />
          </div>
          <CalloutPill text="真相：社會性理毛錯覺" accent={THEME.amber} top={96} />
        </>
      ) : (
        <CinemaFrame
          src="haircut-sleep/broll/s16_chimps_grooming.png"
          durationFrames={Math.max(1, durationFrames - Math.floor(durationFrames * 0.56))}
          motion="slow_zoom_in"
          callout="社會性理毛 Social Grooming"
          accent={THEME.amber}
          dim={0.34}
        >
          <div
            style={{
              position: "absolute",
              right: LAYOUT.padX,
              bottom: 245,
              padding: "28px 46px",
              borderRadius: 26,
              backgroundColor: "rgba(9, 15, 28, 0.90)",
              border: `4px solid ${THEME.amberSoft}`,
              boxShadow: `0 0 44px ${THEME.amber}66`,
              textAlign: "right",
            }}
          >
            <div style={{ fontFamily: FONT_MONO, fontSize: 100, fontWeight: 900, color: THEME.amberSoft, lineHeight: 1 }}>
              15%–20%
            </div>
            <div style={{ marginTop: 10, fontFamily: FONT_SANS, fontSize: 40, fontWeight: 800, color: THEME.text }}>
              每日互梳毛髮時間
            </div>
          </div>
        </CinemaFrame>
      )}
    </AbsoluteFill>
  );
};

/** Scene #17: 4-Signal Neurochemical Cascade HUD */
const NeurochemicalCascadeHud: React.FC<{ durationFrames: number }> = ({ durationFrames }) => {
  const frame = useCurrentFrame();
  const t = Math.max(0, Math.min(1, frame / Math.max(1, durationFrames)));
  const activeIdx = t < 0.25 ? 0 : t < 0.5 ? 1 : t < 0.75 ? 2 : 3;

  const metrics = [
    { label: "信任建立", dir: "↑", color: THEME.emerald, target: 90, up: true },
    { label: "敵意警戒", dir: "↓", color: THEME.cyan, target: 24, up: false },
    { label: "催產素分泌", dir: "↑", color: THEME.amberSoft, target: 88, up: true },
    { label: "內啡肽分泌", dir: "↑", color: THEME.roseSoft, target: 86, up: true },
  ];

  return (
    <AbsoluteFill>
      <NeuralBackdrop accent={THEME.emerald} />
      <HudTitleBlock
        title="動物界最強的信任訊號"
        subtitle="被安撫瞬間的荷爾蒙連鎖反應"
        accent={THEME.emerald}
      />

      <div
        style={{
          position: "absolute",
          top: 300,
          left: LAYOUT.padX,
          right: LAYOUT.padX,
          display: "grid",
          gridTemplateColumns: "1fr 1fr",
          gap: 36,
        }}
      >
        {metrics.map((m, idx) => {
          const isAct = idx === activeIdx;
          const fillPct = interpolate(t, [idx * 0.16, idx * 0.16 + 0.35], [m.up ? 15 : 85, m.target], {
            extrapolateLeft: "clamp",
            extrapolateRight: "clamp",
          });
          return (
            <div
              key={idx}
              style={{
                padding: "36px 40px",
                borderRadius: 28,
                backgroundColor: isAct ? "rgba(15,23,42,0.96)" : "rgba(15,23,42,0.62)",
                border: `4px solid ${isAct ? m.color : "rgba(148,163,184,0.25)"}`,
                boxShadow: isAct ? `0 0 40px ${m.color}55` : "none",
                opacity: isAct ? 1 : 0.48,
              }}
            >
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 24 }}>
                <span style={{ fontFamily: FONT_SANS, fontSize: 48, fontWeight: 900, color: THEME.text }}>
                  {m.label}
                </span>
                <span style={{ fontFamily: FONT_SANS, fontSize: 72, fontWeight: 900, color: m.color, lineHeight: 1 }}>
                  {m.dir}
                </span>
              </div>
              <div style={{ height: 34, borderRadius: 17, backgroundColor: "rgba(255,255,255,0.1)", overflow: "hidden" }}>
                <div style={{ width: `${fillPct}%`, height: "100%", borderRadius: 17, backgroundColor: m.color }} />
              </div>
            </div>
          );
        })}
      </div>
    </AbsoluteFill>
  );
};

const ResonanceRings: React.FC = () => {
  const frame = useCurrentFrame();
  return (
    <AbsoluteFill style={{ pointerEvents: "none", display: "flex", alignItems: "center", justifyContent: "center" }}>
      {[0, 1, 2].map((i) => {
        const p = ((frame * 0.014 + i * 0.33) % 1);
        const size = 280 + p * 760;
        return (
          <div
            key={i}
            style={{
              position: "absolute",
              width: size,
              height: size,
              borderRadius: "50%",
              border: `4px solid ${THEME.amberSoft}`,
              opacity: (1 - p) * 0.4,
            }}
          />
        );
      })}
    </AbsoluteFill>
  );
};

/** Scene #19: Brainstem RAS Decision Switch — crosses out red knife danger -> flips green safe sleep */
const RasSwitchHud: React.FC<{ durationFrames: number }> = ({ durationFrames }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = Math.max(0, Math.min(1, frame / Math.max(1, durationFrames)));

  const flipped = t >= 0.46;
  const strikeProg = interpolate(t, [0.22, 0.46], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const flipPop = spring({ frame: Math.max(0, frame - Math.round(durationFrames * 0.46)), fps, config: { damping: 16 } });

  return (
    <AbsoluteFill>
      <NeuralBackdrop accent={flipped ? THEME.emerald : THEME.red} />
      <HudTitleBlock
        title="古老程式判定絕對安全"
        subtitle="網狀活化系統（RAS）的美麗誤判"
        accent={flipped ? THEME.emerald : THEME.red}
      />

      <div
        style={{
          position: "absolute",
          top: 310,
          left: LAYOUT.padX,
          right: LAYOUT.padX,
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          gap: 36,
        }}
      >
        {/* Left: Ignored danger alert */}
        <div
          style={{
            flex: 1,
            position: "relative",
            padding: "48px 36px",
            borderRadius: 28,
            backgroundColor: "rgba(69, 10, 10, 0.72)",
            border: `4px solid ${THEME.red}`,
            opacity: flipped ? 0.38 : 1,
            textAlign: "center",
          }}
        >
          <div style={{ fontFamily: FONT_SANS, fontSize: 40, fontWeight: 700, color: "#FCA5A5", marginBottom: 16 }}>
            理性分析（被忽略）
          </div>
          <div style={{ fontFamily: FONT_SANS, fontSize: 54, fontWeight: 900, color: "#FFFFFF" }}>
            耳邊有鋒利剪刀
          </div>
          {/* Animated diagonal strike-through */}
          <svg
            style={{ position: "absolute", inset: 0, width: "100%", height: "100%", pointerEvents: "none" }}
            viewBox="0 0 400 200"
            preserveAspectRatio="none"
          >
            <line
              x1="28"
              y1="170"
              x2={28 + 344 * strikeProg}
              y2={170 - 140 * strikeProg}
              stroke="#EF4444"
              strokeWidth="12"
              strokeLinecap="round"
            />
          </svg>
        </div>

        {/* Center arrow */}
        <div style={{ fontFamily: FONT_SANS, fontSize: 72, fontWeight: 900, color: flipped ? THEME.emeraldSoft : THEME.amber }}>
          ➜
        </div>

        {/* Right: Ancient Gene Program Green Output */}
        <div
          style={{
            flex: 1.15,
            padding: "48px 40px",
            borderRadius: 28,
            backgroundColor: flipped ? "rgba(6, 78, 59, 0.92)" : "rgba(15, 23, 42, 0.72)",
            border: `5px solid ${flipped ? THEME.emeraldSoft : "rgba(148,163,184,0.3)"}`,
            boxShadow: flipped ? `0 0 54px ${THEME.emerald}77` : "none",
            transform: `scale(${flipped ? interpolate(flipPop, [0, 1], [0.92, 1.04]) : 0.96})`,
            opacity: flipped ? 1 : 0.45,
            textAlign: "center",
          }}
        >
          <div style={{ fontFamily: FONT_SANS, fontSize: 40, fontWeight: 700, color: THEME.emeraldSoft, marginBottom: 16 }}>
            遠古基因程式（強制執行）
          </div>
          <div style={{ fontFamily: FONT_SANS, fontSize: 58, fontWeight: 900, color: "#FFFFFF" }}>
            絕對安全：啟動休眠
          </div>
        </div>
      </div>
    </AbsoluteFill>
  );
};

/** Scene #20: Sudden head-drop + Power Shutdown bar draining 100% -> 0% */
const PowerShutdownScene: React.FC<{ durationFrames: number }> = ({ durationFrames }) => {
  const frame = useCurrentFrame();
  const t = Math.max(0, Math.min(1, frame / Math.max(1, durationFrames)));
  const power = Math.round(interpolate(t, [0.18, 0.88], [100, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" }));

  return (
    <CinemaFrame
      src="haircut-sleep/broll/s20_head_drop_stylist.png"
      durationFrames={durationFrames + 22}
      motion="zoom_out"
      callout="總電源被祖先基因拉下"
      accent={THEME.red}
      nodJoltAt={0.48}
    >
      <div
        style={{
          position: "absolute",
          right: LAYOUT.padX,
          top: 112,
          width: 490,
          padding: "24px 32px",
          borderRadius: 22,
          backgroundColor: "rgba(9, 15, 28, 0.90)",
          border: `3px solid ${power < 30 ? THEME.red : THEME.amber}`,
        }}
      >
        <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 14 }}>
          <span style={{ fontFamily: FONT_SANS, fontSize: 36, fontWeight: 800, color: THEME.text }}>
            意識電源
          </span>
          <span style={{ fontFamily: FONT_MONO, fontSize: 40, fontWeight: 900, color: power < 30 ? THEME.red : THEME.amberSoft }}>
            {power}%
          </span>
        </div>
        <div style={{ height: 26, borderRadius: 13, backgroundColor: "rgba(255,255,255,0.14)", overflow: "hidden" }}>
          <div
            style={{
              width: `${power}%`,
              height: "100%",
              borderRadius: 13,
              backgroundColor: power < 30 ? THEME.red : THEME.emerald,
            }}
          />
        </div>
      </div>
    </CinemaFrame>
  );
};
