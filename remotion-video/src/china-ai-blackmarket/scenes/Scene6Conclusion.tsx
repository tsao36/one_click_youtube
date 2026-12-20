import React from "react";
import { AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { AiBrollPlate, SceneHeader, TacticalBackdrop } from "../components/SharedHud";
import { FONT_DISPLAY, FONT_MONO, FONT_SANS, LAYOUT, THEME } from "../theme";

interface BeatWindow {
  localStart: number;
  localEnd: number;
  punchlineSplit?: number;
}

export const Scene6Conclusion: React.FC<{ beats: Record<string, BeatWindow> }> = ({ beats }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const b2 = beats.concl_2?.localStart ?? 320;
  const b3 = beats.concl_3?.localStart ?? 625;
  const b4 = beats.concl_4?.localStart ?? 920;
  const punch = beats.concl_4?.punchlineSplit ?? b4 + 70;

  const phase = frame >= b3 ? 2 : 1;
  const showPunchline = frame >= punch;

  const headerInfo =
    phase === 1
      ? {
          eyebrow: "05 // 夾縫中的結構性困境",
          title: frame >= b2 ? "對北京戒慎依賴，對華盛頓成國安威脅" : "美國技術資本 × 中國市場的夢想已碎",
          badge: "四面受困",
          color: THEME.amber,
        }
      : {
          eyebrow: "05 // 新加坡咖啡座的無奈自白",
          title: showPunchline ? "「我們當然會有情緒，但能怎麼辦呢？」" : "「我們中國人很務實，不會情緒化。」",
          badge: showPunchline ? "無力破局的現實" : "停頓幾秒後...",
          color: showPunchline ? THEME.crimson : THEME.cyan,
        };

  const p2Anim = spring({
    frame: Math.max(0, frame - punch),
    fps,
    config: { damping: 18, stiffness: 100 },
  });

  return (
    <AbsoluteFill>
      <TacticalBackdrop accent={headerInfo.color} />
      <SceneHeader
        eyebrow={headerInfo.eyebrow}
        title={headerInfo.title}
        badgeText={headerInfo.badge}
        badgeColor={headerInfo.color}
      />

      <div
        style={{
          position: "absolute",
          top: LAYOUT.stageTop,
          left: LAYOUT.padX,
          right: LAYOUT.padX,
          bottom: LAYOUT.stageBottom,
        }}
      >
        {/* PHASE 1: Trapped Between Beijing and Washington */}
        {phase === 1 && (
          <div style={{ display: "grid", gridTemplateColumns: "1fr 0.72fr 1fr", gap: 28, height: "100%", alignItems: "stretch" }}>
            <div
              style={{
                backgroundColor: THEME.surface,
                border: `4px solid ${frame >= b2 ? THEME.orange : THEME.borderLight}`,
                borderRadius: 22,
                padding: "40px 36px",
                display: "flex",
                flexDirection: "column",
                justifyContent: "space-between",
              }}
            >
              <div style={{ fontFamily: FONT_MONO, fontSize: 34, fontWeight: 900, color: THEME.orange }}>
                SIDE A // 北京
              </div>
              <div style={{ fontFamily: FONT_SANS, fontSize: 64, fontWeight: 900, color: THEME.textPrimary, lineHeight: 1.18 }}>
                既戒慎恐懼
                <br />
                又依賴補貼訂單
              </div>
              <div style={{ fontFamily: FONT_SANS, fontSize: 36, fontWeight: 800, color: THEME.amber }}>
                必須回應國產自主政治壓力
              </div>
            </div>

            <div
              style={{
                backgroundColor: THEME.crimsonSoft,
                border: `5px solid ${THEME.crimson}`,
                borderRadius: 22,
                padding: "32px 24px",
                display: "flex",
                flexDirection: "column",
                justifyContent: "center",
                alignItems: "center",
                textAlign: "center",
                gap: 18,
              }}
            >
              <div style={{ fontFamily: FONT_MONO, fontSize: 34, fontWeight: 900, color: THEME.amber }}>
                ◀ 夾縫 ▶
              </div>
              <div style={{ fontFamily: FONT_SANS, fontSize: 64, fontWeight: 900, color: THEME.textPrimary, lineHeight: 1.15 }}>
                中國 AI
                <br />
                創業者
              </div>
              <div style={{ fontFamily: FONT_SANS, fontSize: 36, fontWeight: 800, color: "#FCA5A5" }}>
                四面受困
              </div>
            </div>

            <div
              style={{
                backgroundColor: THEME.surface,
                border: `4px solid ${frame >= b2 ? THEME.cyan : THEME.borderLight}`,
                borderRadius: 22,
                padding: "40px 36px",
                display: "flex",
                flexDirection: "column",
                justifyContent: "space-between",
              }}
            >
              <div style={{ fontFamily: FONT_MONO, fontSize: 34, fontWeight: 900, color: THEME.cyan }}>
                SIDE B // 華盛頓
              </div>
              <div style={{ fontFamily: FONT_SANS, fontSize: 64, fontWeight: 900, color: THEME.textPrimary, lineHeight: 1.18 }}>
                被視為潛在
                <br />
                國家安全威脅
              </div>
              <div style={{ fontFamily: FONT_SANS, fontSize: 36, fontWeight: 800, color: "#A5F3FC" }}>
                晶片・算力・蒸餾全面封鎖
              </div>
            </div>
          </div>
        )}

        {/* PHASE 2: Singapore Coffee Confession */}
        {phase === 2 && (
          <div style={{ display: "grid", gridTemplateColumns: "1.05fr 1.15fr", gap: 32, height: "100%" }}>
            <AiBrollPlate
              imgRel="china-ai-blackmarket/broll/broll_06_singapore_coffee_dusk.png"
              tag="新加坡咖啡座 // 訪談現場"
              accent={showPunchline ? THEME.crimson : THEME.cyan}
              localFrame={frame - b3}
              spanFrames={450}
            />

            <div style={{ display: "flex", flexDirection: "column", justifyContent: "space-between", gap: 24 }}>
              <div
                style={{
                  flex: 0.9,
                  backgroundColor: THEME.surface,
                  border: `4px solid ${THEME.cyan}`,
                  borderRadius: 22,
                  padding: "32px 38px",
                  display: "flex",
                  flexDirection: "column",
                  justifyContent: "center",
                }}
              >
                <div style={{ fontFamily: FONT_MONO, fontSize: 34, fontWeight: 900, color: THEME.cyan }}>
                  FIRST RESPONSE // 第一反應
                </div>
                <div style={{ fontFamily: FONT_DISPLAY, fontSize: 54, fontWeight: 900, color: THEME.textPrimary, marginTop: 10, lineHeight: 1.25 }}>
                  「我們中國人很務實，不會情緒化。」
                </div>
              </div>

              <div
                style={{
                  flex: 1.15,
                  backgroundColor: showPunchline ? THEME.crimsonSoft : THEME.surfaceDark,
                  border: `5px solid ${showPunchline ? THEME.amber : THEME.border}`,
                  borderRadius: 22,
                  padding: "34px 38px",
                  display: "flex",
                  flexDirection: "column",
                  justifyContent: "center",
                  opacity: showPunchline ? interpolate(p2Anim, [0, 1], [0.15, 1]) : 0.35,
                  transform: `translateY(${showPunchline ? interpolate(p2Anim, [0, 1], [16, 0]) : 8}px)`,
                }}
              >
                <div style={{ fontFamily: FONT_MONO, fontSize: 34, fontWeight: 900, color: THEME.amber }}>
                  AFTER A PAUSE // 停頓幾秒後
                </div>
                <div style={{ fontFamily: FONT_DISPLAY, fontSize: 64, fontWeight: 900, color: THEME.amber, marginTop: 12, lineHeight: 1.2 }}>
                  「我們當然會有情緒，
                  <br />
                  但我們能怎麼辦呢？」
                </div>
              </div>
            </div>
          </div>
        )}
      </div>
    </AbsoluteFill>
  );
};
