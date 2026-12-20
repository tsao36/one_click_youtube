import React from "react";
import { AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { AiBrollPlate, NewsEvidenceFrame, SceneHeader, TacticalBackdrop } from "../components/SharedHud";
import { FONT_DISPLAY, FONT_MONO, FONT_SANS, LAYOUT, THEME } from "../theme";

interface BeatWindow {
  localStart: number;
  localEnd: number;
  distillBanSplit?: number;
}

export const Scene5Climax: React.FC<{ beats: Record<string, BeatWindow> }> = ({ beats }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const b2 = beats.climax_2?.localStart ?? 193;
  const b3 = beats.climax_3?.localStart ?? 557;
  const b4 = beats.climax_4?.localStart ?? 935;
  const b5 = beats.climax_5?.localStart ?? 1267;

  const phase = frame >= b4 ? 3 : frame >= b3 ? 2 : 1;

  const headerMap = {
    1: {
      eyebrow: "04 // 硬體之外的另一條捷徑也斷了",
      title: "數億美元「模型蒸餾」通道在 2026 年遭封死",
      badge: "數據蒸餾遭切斷",
      color: THEME.orange,
    },
    2: {
      eyebrow: "04 // 美國定性國安威脅・CNBC 報導",
      title: "Anthropic 與 OpenAI 大幅收緊訪問限制",
      badge: "AI 實驗室反制",
      color: THEME.crimson,
    },
    3: {
      eyebrow: "04 // 算力基建創業者的真實心聲",
      title: frame >= b5 ? "「我們沒必要去當國產晶片的炮灰或墊腳石」" : "「如果沒有政府補貼，絕不會碰國產晶片」",
      badge: "業界最真實自白",
      color: THEME.crimson,
    },
  }[phase]!;

  const quotePop = spring({
    frame: Math.max(0, frame - b5),
    fps,
    config: { damping: 16, stiffness: 110 },
  });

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
        {/* PHASE 1: Model Distillation Shortcut Cut Off */}
        {phase === 1 && (
          <div style={{ display: "grid", gridTemplateColumns: "1.2fr 1fr", gap: 30, height: "100%" }}>
            <div style={{ display: "flex", flexDirection: "column", justifyContent: "space-between", gap: 22 }}>
              <div
                style={{
                  flex: 1,
                  backgroundColor: THEME.surface,
                  border: `4px solid ${THEME.orange}`,
                  borderRadius: 22,
                  padding: "34px 38px",
                  display: "flex",
                  flexDirection: "column",
                  justifyContent: "center",
                }}
              >
                <div style={{ fontFamily: FONT_MONO, fontSize: 34, fontWeight: 900, color: THEME.orange }}>
                  MODEL DISTILLATION // 模型蒸餾捷徑
                </div>
                <div style={{ fontFamily: FONT_SANS, fontSize: 64, fontWeight: 900, color: THEME.textPrimary, marginTop: 10 }}>
                  曾砸數億美元存取美國模型
                </div>
                <div style={{ fontFamily: FONT_SANS, fontSize: 36, fontWeight: 800, color: THEME.textSecondary, marginTop: 10 }}>
                  直接用頂尖模型生成數據，低成本訓練自家產品
                </div>
              </div>

              <div
                style={{
                  flex: 0.9,
                  backgroundColor: frame >= b2 ? THEME.crimsonSoft : THEME.surfaceDark,
                  border: `4px solid ${THEME.crimson}`,
                  borderRadius: 22,
                  padding: "30px 38px",
                  display: "flex",
                  flexDirection: "column",
                  justifyContent: "center",
                }}
              >
                <div style={{ fontFamily: FONT_SANS, fontSize: 52, fontWeight: 900, color: THEME.amber }}>
                  ✕ 2026 雙重斷鏈：算力封鎖 ＋ 數據斷供
                </div>
              </div>
            </div>

            <AiBrollPlate
              imgRel="china-ai-blackmarket/broll/broll_04_washington_silicon_valley.png"
              tag="華盛頓 × 矽谷聯手圍堵"
              accent={THEME.orange}
              localFrame={frame}
              spanFrames={Math.max(180, b3)}
            />
          </div>
        )}

        {/* PHASE 2: CNBC Distillation News Clip + OpenAI/Anthropic Restrictions */}
        {phase === 2 && (
          <div style={{ display: "grid", gridTemplateColumns: "1.24fr 1fr", gap: 30, height: "100%" }}>
            <NewsEvidenceFrame
              clipRel="china-ai-blackmarket/clips/news_cnbc_distillation.mp4"
              sourceLabel="資料畫面：CNBC 財經新聞"
              caption="Anthropic 與 OpenAI 追查工業級蒸餾並大幅收緊訪問限制"
              accent={THEME.crimson}
              durationFrames={340}
            />

            <div style={{ display: "flex", flexDirection: "column", justifyContent: "space-between", gap: 22 }}>
              <div
                style={{
                  flex: 1,
                  backgroundColor: THEME.crimsonSoft,
                  border: `4px solid ${THEME.crimson}`,
                  borderRadius: 22,
                  padding: "32px 36px",
                  display: "flex",
                  flexDirection: "column",
                  justifyContent: "center",
                }}
              >
                <div style={{ fontFamily: FONT_MONO, fontSize: 34, fontWeight: 900, color: THEME.crimson }}>
                  NATIONAL SECURITY // 國安威脅定性
                </div>
                <div style={{ fontFamily: FONT_SANS, fontSize: 54, fontWeight: 900, color: THEME.textPrimary, marginTop: 10, lineHeight: 1.18 }}>
                  Anthropic × OpenAI
                  <br />
                  全面收緊訪問限制
                </div>
              </div>

              <div
                style={{
                  flex: 0.9,
                  backgroundColor: THEME.surface,
                  border: `4px solid ${THEME.amber}`,
                  borderRadius: 22,
                  padding: "28px 36px",
                  display: "flex",
                  flexDirection: "column",
                  justifyContent: "center",
                }}
              >
                <div style={{ fontFamily: FONT_SANS, fontSize: 44, fontWeight: 900, color: THEME.amber }}>
                  直接拖慢中國新模型發布節奏
                </div>
              </div>
            </div>
          </div>
        )}

        {/* PHASE 3: Climax Core Quote ("No government subsidies = no touch; no need to be cannon fodder") */}
        {phase === 3 && (
          <div style={{ display: "flex", flexDirection: "column", justifyContent: "space-between", gap: 26, height: "100%" }}>
            <div
              style={{
                flex: 0.95,
                backgroundColor: THEME.surface,
                border: `4px solid ${THEME.amber}`,
                borderRadius: 22,
                padding: "34px 48px",
                display: "flex",
                flexDirection: "column",
                justifyContent: "center",
              }}
            >
              <div style={{ fontFamily: FONT_MONO, fontSize: 34, fontWeight: 900, color: THEME.amber }}>
                算力基建創業者 // 業界最真實心聲
              </div>
              <div style={{ fontFamily: FONT_DISPLAY, fontSize: 64, fontWeight: 900, color: THEME.textPrimary, marginTop: 10 }}>
                「如果沒有政府補貼，絕不會碰國產晶片。」
              </div>
            </div>

            <div
              style={{
                flex: 1.15,
                backgroundColor: frame >= b5 ? THEME.crimsonSoft : THEME.surfaceDark,
                border: `6px solid ${frame >= b5 ? THEME.crimson : THEME.border}`,
                borderRadius: 24,
                padding: "38px 48px",
                display: "flex",
                flexDirection: "column",
                justifyContent: "center",
                opacity: frame >= b5 ? interpolate(quotePop, [0, 1], [0.2, 1]) : 0.35,
                transform: `scale(${frame >= b5 ? interpolate(quotePop, [0, 1], [0.97, 1]) : 0.98})`,
              }}
            >
              <div style={{ fontFamily: FONT_MONO, fontSize: 36, fontWeight: 900, color: THEME.crimson }}>
                CORE VERDICT // 拒絕試錯代價
              </div>
              <div style={{ fontFamily: FONT_DISPLAY, fontSize: 78, fontWeight: 900, color: THEME.amber, marginTop: 12, lineHeight: 1.16 }}>
                「我們沒必要為了國產晶片的進步，
                <br />
                去當『炮灰』或『墊腳石』。」
              </div>
            </div>
          </div>
        )}
      </div>
    </AbsoluteFill>
  );
};
