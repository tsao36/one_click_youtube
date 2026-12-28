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
  CinemaFrame,
  HudTitleBlock,
  NeuralBackdrop,
  SceneWindow,
} from "../components/SharedHud";
import { FONT_SANS, LAYOUT, THEME } from "../theme";

export const Scene6Conclusion: React.FC<{
  scenes: Record<string, SceneWindow>;
}> = ({ scenes }) => {
  const s21 = scenes.s21;
  const s22 = scenes.s22;
  const s23 = scenes.s23;
  const s24 = scenes.s24;

  return (
    <AbsoluteFill>
      {s21 && (
        <Sequence from={s21.localStart} durationInFrames={s21.durationFrames + 12}>
          <CinemaFrame
            src="haircut-sleep/broll/s21_salon_exit_smile.png"
            durationFrames={s21.durationFrames + 12}
            motion="slow_zoom_in"
            callout="不是意志力薄弱"
            accent={THEME.emerald}
          />
        </Sequence>
      )}
      {s22 && (
        <Sequence from={s22.localStart} durationInFrames={s22.durationFrames + 12}>
          <CinemaFrame
            src="haircut-sleep/broll/s22_night_highway.png"
            durationFrames={s22.durationFrames + 12}
            motion="slow_zoom_in"
            callout="更危險的場景：高速公路"
            accent={THEME.red}
          >
            <HighwayLightStreaks />
          </CinemaFrame>
        </Sequence>
      )}
      {s23 && (
        <Sequence from={s23.localStart} durationInFrames={s23.durationFrames + 12}>
          <SplitRecipeCompareHud durationFrames={s23.durationFrames} />
        </Sequence>
      )}
      {s24 && (
        <Sequence from={s24.localStart} durationInFrames={s24.durationFrames + 96}>
          <ConclusionEndBridge durationFrames={s24.durationFrames} />
        </Sequence>
      )}
    </AbsoluteFill>
  );
};

const HighwayLightStreaks: React.FC = () => {
  const frame = useCurrentFrame();
  return (
    <AbsoluteFill style={{ pointerEvents: "none", overflow: "hidden" }}>
      {Array.from({ length: 6 }).map((_, i) => {
        const p = ((frame * 0.032 + i * 0.17) % 1);
        const y = interpolate(p, [0, 1], [380, 120]);
        const leftX = interpolate(p, [0, 1], [820, 40]);
        const rightX = interpolate(p, [0, 1], [1100, 1880]);
        const w = interpolate(p, [0, 1], [18, 120]);
        return (
          <React.Fragment key={i}>
            <div style={{ position: "absolute", left: leftX, top: y, width: w, height: 8, borderRadius: 4, backgroundColor: THEME.amberSoft, opacity: 0.48 }} />
            <div style={{ position: "absolute", left: rightX - w, top: y, width: w, height: 8, borderRadius: 4, backgroundColor: THEME.amberSoft, opacity: 0.48 }} />
          </React.Fragment>
        );
      })}
    </AbsoluteFill>
  );
};

/** Scene #23: Barber Chair vs Steering Wheel Identical Recipe HUD */
const SplitRecipeCompareHud: React.FC<{ durationFrames: number }> = ({ durationFrames }) => {
  const frame = useCurrentFrame();
  const t = Math.max(0, Math.min(1, frame / Math.max(1, durationFrames)));
  const activeIdx = t < 0.34 ? 0 : t < 0.67 ? 1 : 2;

  const rows = [
    { left: "吹風機粉紅噪音", right: "引擎與胎噪低頻" },
    { left: "披斗篷靜止姿勢", right: "雙手固定方向盤" },
    { left: "摘眼鏡單調視覺", right: "筆直車道線掠過" },
  ];

  return (
    <AbsoluteFill>
      <NeuralBackdrop accent={THEME.red} />
      <HudTitleBlock
        title="一模一樣的休眠配方"
        subtitle="理髮椅與方向盤共享同套神經開關"
        accent={THEME.red}
      />

      <div
        style={{
          position: "absolute",
          top: 300,
          left: LAYOUT.padX,
          right: LAYOUT.padX,
          display: "flex",
          flexDirection: "column",
          gap: 28,
        }}
      >
        {/* Column headers */}
        <div style={{ display: "flex", alignItems: "center", gap: 36 }}>
          <div style={{ flex: 1, textAlign: "center", fontFamily: FONT_SANS, fontSize: 52, fontWeight: 900, color: THEME.amberSoft }}>
            理髮椅
          </div>
          <div style={{ width: 96 }} />
          <div style={{ flex: 1, textAlign: "center", fontFamily: FONT_SANS, fontSize: 52, fontWeight: 900, color: THEME.red }}>
            方向盤
          </div>
        </div>

        {rows.map((r, idx) => {
          const isAct = idx === activeIdx;
          return (
            <div
              key={idx}
              style={{
                display: "flex",
                alignItems: "center",
                gap: 36,
                opacity: isAct ? 1 : 0.42,
                transform: `scale(${isAct ? 1.02 : 0.98})`,
              }}
            >
              <div
                style={{
                  flex: 1,
                  padding: "30px 28px",
                  borderRadius: 24,
                  backgroundColor: "rgba(120, 53, 15, 0.35)",
                  border: `4px solid ${isAct ? THEME.amber : "rgba(245,158,11,0.3)"}`,
                  textAlign: "center",
                  fontFamily: FONT_SANS,
                  fontSize: 46,
                  fontWeight: 900,
                  color: THEME.text,
                }}
              >
                {r.left}
              </div>
              <div
                style={{
                  width: 96,
                  textAlign: "center",
                  fontFamily: FONT_SANS,
                  fontSize: 64,
                  fontWeight: 900,
                  color: isAct ? "#FFFFFF" : THEME.slate,
                }}
              >
                =
              </div>
              <div
                style={{
                  flex: 1,
                  padding: "30px 28px",
                  borderRadius: 24,
                  backgroundColor: "rgba(127, 29, 29, 0.38)",
                  border: `4px solid ${isAct ? THEME.red : "rgba(239,68,68,0.3)"}`,
                  textAlign: "center",
                  fontFamily: FONT_SANS,
                  fontSize: 46,
                  fontWeight: 900,
                  color: THEME.text,
                }}
              >
                {r.right}
              </div>
            </div>
          );
        })}
      </div>
    </AbsoluteFill>
  );
};

/** Scene #24: Drowsy Night Driver -> Next Video & Subscribe End Screen */
const ConclusionEndBridge: React.FC<{ durationFrames: number }> = ({ durationFrames }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const showEndCard = frame >= Math.round(durationFrames * 0.62);
  const pop = spring({
    frame: Math.max(0, frame - Math.round(durationFrames * 0.62)),
    fps,
    config: { damping: 18, stiffness: 130 },
  });

  return (
    <AbsoluteFill>
      <CinemaFrame
        src="haircut-sleep/broll/s24_driver_drowsy.png"
        durationFrames={durationFrames + 96}
        motion="zoom_out"
        callout={showEndCard ? undefined : "下一站：高速公路催眠"}
        accent={THEME.red}
        dim={showEndCard ? 0.65 : 0.25}
      />
      {showEndCard && (
        <AbsoluteFill
          style={{
            display: "flex",
            flexDirection: "column",
            alignItems: "center",
            justifyContent: "center",
            paddingBottom: 140,
            opacity: pop,
            transform: `scale(${interpolate(pop, [0, 1], [0.92, 1])})`,
          }}
        >
          <div
            style={{
              padding: "46px 68px",
              borderRadius: 32,
              backgroundColor: "rgba(9, 15, 28, 0.94)",
              border: `4px solid ${THEME.amberSoft}`,
              boxShadow: `0 24px 70px rgba(0,0,0,0.75), 0 0 46px ${THEME.amber}55`,
              textAlign: "center",
              maxWidth: 1360,
            }}
          >
            <div style={{ fontFamily: FONT_SANS, fontSize: 38, fontWeight: 800, color: THEME.amberSoft, marginBottom: 16 }}>
              下一支影片推薦
            </div>
            <div style={{ fontFamily: FONT_SANS, fontSize: 64, fontWeight: 900, color: "#FFFFFF", lineHeight: 1.25 }}>
              高速公路催眠的致命陷阱
            </div>
            <div
              style={{
                marginTop: 34,
                display: "inline-flex",
                alignItems: "center",
                gap: 20,
                padding: "18px 46px",
                borderRadius: 999,
                backgroundColor: THEME.red,
                boxShadow: "0 10px 28px rgba(239,68,68,0.5)",
                fontFamily: FONT_SANS,
                fontSize: 42,
                fontWeight: 900,
                color: "#FFFFFF",
              }}
            >
              訂閱頻道・曹曹瞭事
            </div>
          </div>
        </AbsoluteFill>
      )}
    </AbsoluteFill>
  );
};
