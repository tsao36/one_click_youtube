import React from "react";
import { AbsoluteFill, useCurrentFrame } from "remotion";
import { NewsEvidenceFrame, SceneHeader, TacticalBackdrop } from "../components/SharedHud";
import { SupplyChainMap } from "../components/SupplyChainMap";
import { FONT_DISPLAY, FONT_MONO, FONT_SANS, LAYOUT, THEME } from "../theme";

interface BeatWindow {
  localStart: number;
  localEnd: number;
  tencentSplit?: number;
}

export const Scene2Intro: React.FC<{ beats: Record<string, BeatWindow> }> = ({ beats }) => {
  const frame = useCurrentFrame();

  const b2 = beats.intro_2?.localStart ?? 198;
  const b3 = beats.intro_3?.localStart ?? 624;

  const phase = frame >= b3 ? 3 : frame >= b2 ? 2 : 1;

  const headerMap = {
    1: {
      eyebrow: "01 // 2026.11 算力恐慌導火線",
      title: "華盛頓新一輪封鎖：全面收緊算力出口",
      badge: "2026.11 新禁令",
      color: THEME.crimson,
    },
    2: {
      eyebrow: "01 // 堵死海外租賃漏洞",
      title: "黃仁勛捲入爭議後，東南亞合法算力租用遭切斷",
      badge: "封鎖東南亞節點",
      color: THEME.orange,
    },
    3: {
      eyebrow: "01 // 台灣新聞直擊・大廠高層示警",
      title: "騰訊總裁劉熾平坦言：「讓中國所有人都倒退了」",
      badge: "先進算力全面縮水",
      color: THEME.amber,
    },
  }[phase]!;

  return (
    <AbsoluteFill>
      <TacticalBackdrop accent={headerMap.color} />
      <SceneHeader
        eyebrow={headerMap.eyebrow}
        title={headerMap.title}
        badgeText={headerMap.badge}
        badgeColor={headerMap.color}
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
        {/* PHASE 1: Dynamic SupplyChainMap + Lockdown Trigger */}
        {phase === 1 && (
          <div style={{ display: "grid", gridTemplateColumns: "1.32fr 1fr", gap: 30, height: "100%" }}>
            <SupplyChainMap blockadeActive={true} />

            <div style={{ display: "flex", flexDirection: "column", justifyContent: "space-between", gap: 22 }}>
              <div
                style={{
                  flex: 1,
                  backgroundColor: THEME.crimsonSoft,
                  border: `4px solid ${THEME.crimson}`,
                  borderRadius: 20,
                  padding: "32px 36px",
                  display: "flex",
                  flexDirection: "column",
                  justifyContent: "center",
                }}
              >
                <div style={{ fontFamily: FONT_MONO, fontSize: 34, fontWeight: 900, color: THEME.crimson }}>
                  TIMELINE // 2026年11月
                </div>
                <div style={{ fontFamily: FONT_SANS, fontSize: 64, fontWeight: 900, color: THEME.textPrimary, marginTop: 10 }}>
                  華盛頓新一輪封鎖
                </div>
                <div style={{ fontFamily: FONT_SANS, fontSize: 36, fontWeight: 800, color: THEME.textSecondary, marginTop: 12 }}>
                  正式引爆中國 AI 業界算力恐慌
                </div>
              </div>

              <div
                style={{
                  flex: 0.9,
                  backgroundColor: THEME.surface,
                  border: `3px solid ${THEME.borderLight}`,
                  borderRadius: 20,
                  padding: "28px 36px",
                  display: "flex",
                  flexDirection: "column",
                  justifyContent: "center",
                }}
              >
                <div style={{ fontFamily: FONT_SANS, fontSize: 44, fontWeight: 900, color: THEME.amber }}>
                  封鎖焦點：黑市與海外雲端
                </div>
                <div style={{ fontFamily: FONT_SANS, fontSize: 36, color: THEME.textSecondary, marginTop: 10 }}>
                  不再只管實體晶片，連海外租用也一併切斷
                </div>
              </div>
            </div>
          </div>
        )}

        {/* PHASE 2: Real News Evidence (EBC / TVBS SE Asia Clampdown) + Loophole Cards */}
        {phase === 2 && (
          <div style={{ display: "grid", gridTemplateColumns: "1.22fr 1fr", gap: 30, height: "100%" }}>
            <NewsEvidenceFrame
              clipRel="china-ai-blackmarket/clips/news_seasia_clampdown.mp4"
              sourceLabel="資料畫面：東森新聞 CH51"
              caption="美方緊盯輝達晶片流向，東南亞算力通道全面受阻"
              accent={THEME.orange}
              durationFrames={264}
            />

            <div style={{ display: "flex", flexDirection: "column", justifyContent: "space-between", gap: 22 }}>
              <div
                style={{
                  flex: 1,
                  backgroundColor: THEME.surface,
                  border: `4px solid ${THEME.orange}`,
                  borderLeft: `10px solid ${THEME.orange}`,
                  borderRadius: 20,
                  padding: "30px 34px",
                  display: "flex",
                  flexDirection: "column",
                  justifyContent: "center",
                }}
              >
                <div style={{ fontFamily: FONT_MONO, fontSize: 34, fontWeight: 900, color: THEME.orange }}>
                  TRIGGER // 管制急速收緊
                </div>
                <div style={{ fontFamily: FONT_SANS, fontSize: 52, fontWeight: 900, color: THEME.textPrimary, marginTop: 10, lineHeight: 1.18 }}>
                  黃仁勛捲入爭議後
                  <br />
                  美國火速加嚴審查
                </div>
              </div>

              <div
                style={{
                  flex: 1,
                  backgroundColor: THEME.crimsonSoft,
                  border: `4px solid ${THEME.crimson}`,
                  borderRadius: 20,
                  padding: "30px 34px",
                  display: "flex",
                  flexDirection: "column",
                  justifyContent: "center",
                }}
              >
                <div style={{ fontFamily: FONT_MONO, fontSize: 34, fontWeight: 900, color: THEME.crimson }}>
                  LOOPHOLE CLOSED // 漏洞歸零
                </div>
                <div style={{ fontFamily: FONT_SANS, fontSize: 48, fontWeight: 900, color: THEME.amber, marginTop: 10, lineHeight: 1.2 }}>
                  徹底堵死東南亞數據中心
                  <br />
                  合法租用先進晶片管道
                </div>
              </div>
            </div>
          </div>
        )}

        {/* PHASE 3: TVBS Real Tencent Compute Footage + Martin Lau Quote */}
        {phase === 3 && (
          <div style={{ display: "grid", gridTemplateColumns: "1.18fr 1fr", gap: 30, height: "100%" }}>
            <NewsEvidenceFrame
              clipRel="china-ai-blackmarket/clips/news_tencent_overseas.mp4"
              sourceLabel="資料畫面：TVBS 新聞"
              caption="騰訊等中國大廠原本依賴海外數據中心取得輝達高階算力"
              accent={THEME.amber}
              durationFrames={280}
            />

            <div style={{ display: "flex", flexDirection: "column", justifyContent: "space-between", gap: 22 }}>
              <div
                style={{
                  flex: 1.1,
                  backgroundColor: THEME.surface,
                  border: `4px solid ${THEME.amber}`,
                  borderTop: `10px solid ${THEME.amber}`,
                  borderRadius: 20,
                  padding: "32px 36px",
                  display: "flex",
                  flexDirection: "column",
                  justifyContent: "center",
                }}
              >
                <div style={{ fontFamily: FONT_MONO, fontSize: 34, fontWeight: 900, color: THEME.amber }}>
                  騰訊總裁 劉熾平 // 財報會坦言
                </div>
                <div style={{ fontFamily: FONT_DISPLAY, fontSize: 54, fontWeight: 900, color: THEME.textPrimary, marginTop: 12, lineHeight: 1.22 }}>
                  「這項限制讓中國的
                  <br />
                  所有人都倒退了」
                </div>
              </div>

              <div
                style={{
                  flex: 0.9,
                  backgroundColor: THEME.crimsonSoft,
                  border: `4px solid ${THEME.crimson}`,
                  borderRadius: 20,
                  padding: "28px 36px",
                  display: "flex",
                  flexDirection: "column",
                  justifyContent: "center",
                }}
              >
                <div style={{ fontFamily: FONT_SANS, fontSize: 44, fontWeight: 900, color: "#FCA5A5" }}>
                  全中國先進算力縮水
                </div>
                <div style={{ fontFamily: FONT_SANS, fontSize: 36, fontWeight: 800, color: THEME.textPrimary, marginTop: 10 }}>
                  下一代 AI 模型開發時程被迫拉長
                </div>
              </div>
            </div>
          </div>
        )}
      </div>
    </AbsoluteFill>
  );
};
