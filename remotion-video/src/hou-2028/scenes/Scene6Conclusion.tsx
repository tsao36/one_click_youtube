import React from "react";
import { AbsoluteFill, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { AiBrollPlate, SceneHeader, TacticalBackdrop } from "../components/SharedHud";
import { FONT_DISPLAY, FONT_MONO, FONT_SANS, LAYOUT, THEME } from "../theme";

interface BeatWindow {
  localStart: number;
  localEnd: number;
}

export const Scene6Conclusion: React.FC<{ beats: Record<string, BeatWindow> }> = ({ beats }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const b2 = beats.concl_2?.localStart ?? 291;
  const b3 = beats.concl_3?.localStart ?? 810;
  const b4 = beats.concl_4?.localStart ?? 1326;

  const phase = frame >= b4 ? 4 : frame >= b3 ? 3 : frame >= b2 ? 2 : 1;

  const headerMap = {
    1: {
      eyebrow: "05 // 2028 政治生存定律",
      title: "共主屬於「最後一個還沒倒下的人」",
      badge: "終局法則",
      color: THEME.amber,
    },
    2: {
      eyebrow: "05 // 台灣唯一的生存活路",
      title: "美國依然無可撼動：全面靠攏並綁定美國",
      badge: "US–TAIWAN ALLIANCE",
      color: THEME.blue,
    },
    3: {
      eyebrow: "05 // 這件事與每個台灣人的關係",
      title: "若妥協派主導：衝擊半導體、台股與下一代自由",
      badge: "切身三大衝擊",
      color: THEME.crimson,
    },
    4: {
      eyebrow: "05 // 結語",
      title: "盯緊誰手裡握著台灣未來的安全閥",
      badge: "SECURITY VALVE",
      color: THEME.cyan,
    },
  }[phase]!;

  const p2T = spring({ frame: Math.max(0, frame - b2), fps, config: { damping: 18, stiffness: 120 } });

  return (
    <AbsoluteFill>
      <TacticalBackdrop accent={headerMap.color} />
      {phase !== 4 && (
        <SceneHeader
          eyebrow={headerMap.eyebrow}
          title={headerMap.title}
          badgeText={headerMap.badge}
          badgeColor={headerMap.color}
        />
      )}

      <div
        style={{
          position: "absolute",
          top: phase === 4 ? 0 : LAYOUT.stageTop,
          left: phase === 4 ? 0 : LAYOUT.padX,
          right: phase === 4 ? 0 : LAYOUT.padX,
          bottom: phase === 4 ? 0 : LAYOUT.stageBottom,
        }}
      >
        {/* PHASE 1: Last Person Standing */}
        {phase === 1 && (
          <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 32, height: "100%", alignItems: "center" }}>
            <div
              style={{
                height: "100%",
                backgroundColor: THEME.surface,
                border: `3px solid ${THEME.borderLight}`,
                borderRadius: 22,
                padding: "44px 40px",
                display: "flex",
                flexDirection: "column",
                justifyContent: "center",
              }}
            >
              <div style={{ fontFamily: FONT_MONO, fontSize: 34, fontWeight: 900, color: THEME.textMuted }}>
                常見誤判迷思
              </div>
              <div
                style={{
                  fontFamily: FONT_SANS,
                  fontSize: 64,
                  fontWeight: 900,
                  color: THEME.textMuted,
                  marginTop: 18,
                  textDecoration: "line-through",
                  textDecorationColor: THEME.crimson,
                  textDecorationThickness: "7px",
                  lineHeight: 1.25,
                }}
              >
                不是聲音最大
                <br />
                或光環最亮的人
              </div>
            </div>

            <div
              style={{
                height: "100%",
                backgroundColor: THEME.cyanSoft,
                border: `4px solid ${THEME.cyan}`,
                borderRadius: 22,
                padding: "44px 40px",
                display: "flex",
                flexDirection: "column",
                justifyContent: "center",
              }}
            >
              <div style={{ fontFamily: FONT_MONO, fontSize: 34, fontWeight: 900, color: THEME.cyan }}>
                2028 鐵律
              </div>
              <div
                style={{
                  fontFamily: FONT_SANS,
                  fontSize: 68,
                  fontWeight: 900,
                  color: THEME.amber,
                  marginTop: 18,
                  lineHeight: 1.25,
                }}
              >
                最後一個
                <br />
                還沒倒下的人
              </div>
            </div>
          </div>
        )}

        {/* PHASE 2: US Global Power & Binding Security */}
        {phase === 2 && (
          <div style={{ display: "grid", gridTemplateColumns: "1.08fr 1fr", gap: 30, height: "100%" }}>
            <AiBrollPlate
              imgRel="hou-2028/broll/broll_06_taiwan_us_semiconductor.png"
              tag="美台供應鏈與防衛連線"
              caption="台灣唯一活路：全面靠攏並綁定美國，強化自身防衛"
              accent={THEME.blue}
              localFrame={frame - b2}
              spanFrames={Math.max(120, b3 - b2)}
            />

            <div style={{ display: "flex", flexDirection: "column", justifyContent: "space-between", gap: 20 }}>
              <div
                style={{
                  backgroundColor: THEME.blueSoft,
                  border: `4px solid ${THEME.blue}`,
                  borderRadius: 20,
                  padding: "30px 36px",
                }}
              >
                <div style={{ fontFamily: FONT_MONO, fontSize: 34, fontWeight: 900, color: THEME.cyan }}>
                  全球無可撼動的最強大國家
                </div>
                <div style={{ fontFamily: FONT_SANS, fontSize: 60, fontWeight: 900, color: THEME.textPrimary, marginTop: 10 }}>
                  軍事 × 科技 × 金融
                </div>
              </div>

              {[
                { label: "美台安全同盟", desc: "維持台海嚇阻力與防衛自主裝備", color: THEME.cyan },
                { label: "科技金融綁定", desc: "守護台灣半導體與全球資本信任", color: THEME.emerald },
              ].map((row, idx) => (
                <div
                  key={idx}
                  style={{
                    flex: 1,
                    backgroundColor: THEME.surface,
                    border: `3px solid ${row.color}`,
                    borderLeft: `10px solid ${row.color}`,
                    borderRadius: 18,
                    padding: "22px 34px",
                    display: "flex",
                    flexDirection: "column",
                    justifyContent: "center",
                    opacity: p2T,
                  }}
                >
                  <div style={{ fontFamily: FONT_SANS, fontSize: 44, fontWeight: 900, color: row.color }}>
                    {row.label}
                  </div>
                  <div style={{ fontFamily: FONT_SANS, fontSize: 36, color: THEME.textPrimary, marginTop: 6 }}>
                    {row.desc}
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* PHASE 3: Direct Impact on Every Taiwanese (2 Big High-Contrast Cards) */}
        {phase === 3 && (
          <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 32, height: "100%", alignItems: "center" }}>
            <div
              style={{
                height: "100%",
                backgroundColor: THEME.crimsonSoft,
                border: `4px solid ${THEME.crimson}`,
                borderTop: `12px solid ${THEME.crimson}`,
                borderRadius: 22,
                padding: "42px 38px",
                display: "flex",
                flexDirection: "column",
                justifyContent: "space-between",
              }}
            >
              <div style={{ fontFamily: FONT_MONO, fontSize: 34, fontWeight: 900, color: THEME.crimson }}>
                若由「妥協派」主導 2028
              </div>
              <div style={{ fontFamily: FONT_SANS, fontSize: 66, fontWeight: 900, color: THEME.textPrimary, lineHeight: 1.2 }}>
                台灣陷入
                <br />
                無止盡防衛內耗
              </div>
              <div style={{ fontFamily: FONT_SANS, fontSize: 38, color: THEME.amber }}>
                直接動搖國際安全信任與防衛韌性
              </div>
            </div>

            <div
              style={{
                height: "100%",
                backgroundColor: THEME.surface,
                border: `4px solid ${THEME.amber}`,
                borderTop: `12px solid ${THEME.amber}`,
                borderRadius: 22,
                padding: "42px 38px",
                display: "flex",
                flexDirection: "column",
                justifyContent: "space-between",
              }}
            >
              <div style={{ fontFamily: FONT_MONO, fontSize: 34, fontWeight: 900, color: THEME.amber }}>
                直擊每個台灣人的切身代價
              </div>
              <div style={{ display: "flex", flexDirection: "column", gap: 18 }}>
                {[
                  "01  外資信心與半導體供應鏈",
                  "02  你的台股投資荷包",
                  "03  台灣下一代的自由與安全",
                ].map((txt, i) => (
                  <div
                    key={i}
                    style={{
                      padding: "18px 24px",
                      borderRadius: 14,
                      backgroundColor: "rgba(250, 204, 21, 0.12)",
                      border: `2px solid ${THEME.amber}`,
                      fontFamily: FONT_SANS,
                      fontSize: 42,
                      fontWeight: 900,
                      color: THEME.textPrimary,
                    }}
                  >
                    {txt}
                  </div>
                ))}
              </div>
            </div>
          </div>
        )}

        {/* PHASE 4: Full-Bleed Closing Thesis & Verified Sources */}
        {phase === 4 && (
          <AbsoluteFill>
            <AiBrollPlate
              imgRel="hou-2028/broll/broll_06_taiwan_us_semiconductor.png"
              accent={THEME.cyan}
              zoomDir="out"
              localFrame={frame - b4}
              spanFrames={Math.max(120, 420)}
              style={{ position: "absolute", inset: 0, borderRadius: 0, border: "none" }}
            />
            <div
              style={{
                position: "absolute",
                inset: 0,
                background:
                  "radial-gradient(ellipse 84% 76% at 50% 45%, rgba(7,11,18,0.68) 0%, rgba(7,11,18,0.95) 100%)",
              }}
            />
            <div
              style={{
                position: "absolute",
                inset: 0,
                display: "flex",
                flexDirection: "column",
                alignItems: "center",
                justifyContent: "center",
                padding: "0 100px 110px 100px",
                textAlign: "center",
              }}
            >
              <div
                style={{
                  padding: "12px 28px",
                  borderRadius: 999,
                  backgroundColor: THEME.cyanSoft,
                  border: `3px solid ${THEME.cyan}`,
                  fontFamily: FONT_MONO,
                  fontSize: 34,
                  fontWeight: 900,
                  color: THEME.cyan,
                  marginBottom: 28,
                }}
              >
                WHO HOLDS TAIWAN’S SECURITY VALVE?
              </div>
              <div
                style={{
                  fontFamily: FONT_DISPLAY,
                  fontSize: 74,
                  fontWeight: 900,
                  color: THEME.textPrimary,
                  lineHeight: 1.28,
                  textShadow: "0 8px 32px rgba(0,0,0,0.98)",
                }}
              >
                看懂誰在清理戰場、誰端出務實親美路線，
                <br />
                是在盯緊<span style={{ color: THEME.amber }}>誰握著台灣未來的安全閥</span>。
              </div>
              <div
                style={{
                  marginTop: 40,
                  padding: "16px 32px",
                  borderRadius: 14,
                  backgroundColor: "rgba(10, 15, 26, 0.90)",
                  border: `2px solid ${THEME.borderLight}`,
                  fontFamily: FONT_SANS,
                  fontSize: 34,
                  fontWeight: 700,
                  color: THEME.textSecondary,
                }}
              >
                資料來源：中央社 CNA · 中選會 · 風傳媒 · 財訊 · 聯合新聞網 · CNEWS · 鏡新聞 · 華視 · 民視 · TVBS
              </div>
            </div>
          </AbsoluteFill>
        )}
      </div>
    </AbsoluteFill>
  );
};
