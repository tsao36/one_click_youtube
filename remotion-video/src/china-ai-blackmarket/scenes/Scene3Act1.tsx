import React from "react";
import { AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { AiBrollPlate, NewsEvidenceFrame, SceneHeader, TacticalBackdrop } from "../components/SharedHud";
import { FONT_DISPLAY, FONT_MONO, FONT_SANS, LAYOUT, THEME } from "../theme";

interface BeatWindow {
  localStart: number;
  localEnd: number;
  codeGapSplit?: number;
}

export const Scene3Act1: React.FC<{ beats: Record<string, BeatWindow> }> = ({ beats }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const b3 = beats.act1_3?.localStart ?? 457;
  const b4 = beats.act1_4?.localStart ?? 654;
  const b4Code = beats.act1_4?.codeGapSplit ?? 926;
  const b5 = beats.act1_5?.localStart ?? 1084;

  const phase = frame >= b5 ? 4 : frame >= b4 ? 3 : frame >= b3 ? 2 : 1;

  const headerMap = {
    1: {
      eyebrow: "02 // 一年前的市場神話",
      title: "DeepSeek R1 問世，曾讓英偉達單日暴跌 17%",
      badge: "-17% 單日重挫",
      color: THEME.crimson,
    },
    2: {
      eyebrow: "02 // 曾經的樂觀預言",
      title: "黃仁勛當時甚至公開宣稱：「中國只落後幾納秒」",
      badge: "低算力神話頂峰",
      color: THEME.amber,
    },
    3: {
      eyebrow: "02 // 高管私下承認的真實差距",
      title: frame >= b4Code ? "日常任務接近，但「編寫複雜代碼」差距立刻顯現" : "現實並未照著低算力神話劇本走",
      badge: "高難度任務現形",
      color: THEME.orange,
    },
    4: {
      eyebrow: "02 // 2026.06 DeepSeek 內部講話揭底",
      title: "梁文鋒直言：「真正卡住脖子的，依然是算力資源」",
      badge: "親口打破迷思",
      color: THEME.crimson,
    },
  }[phase]!;

  const crashProgress = spring({
    frame: Math.max(0, frame - 20),
    fps,
    config: { damping: 22, stiffness: 90 },
  });
  const clipDropW = interpolate(crashProgress, [0, 1], [10, 900]);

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
        {/* PHASE 1: DeepSeek R1 Shock & -17% Nvidia Crash Chart */}
        {phase === 1 && (
          <div style={{ display: "grid", gridTemplateColumns: "1.25fr 1fr", gap: 30, height: "100%" }}>
            <div
              style={{
                backgroundColor: THEME.surface,
                border: `4px solid ${THEME.crimson}`,
                borderRadius: 22,
                padding: "30px 36px",
                display: "flex",
                flexDirection: "column",
                justifyContent: "space-between",
              }}
            >
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "baseline" }}>
                <span style={{ fontFamily: FONT_MONO, fontSize: 36, fontWeight: 900, color: THEME.crimson }}>
                  NVDA // 2025.01.27
                </span>
                <span style={{ fontFamily: FONT_MONO, fontSize: 84, fontWeight: 900, color: THEME.crimson, lineHeight: 1 }}>
                  -17%
                </span>
              </div>

              <svg viewBox="0 0 900 360" style={{ width: "100%", height: 360 }}>
                <defs>
                  <clipPath id="crashClip">
                    <rect x={0} y={0} width={clipDropW} height={360} />
                  </clipPath>
                </defs>
                {/* Horizontal reference gridlines */}
                <line x1={40} y1={70} x2={860} y2={70} stroke="#28354E" strokeWidth={3} strokeDasharray="10 8" />
                <line x1={40} y1={190} x2={860} y2={190} stroke="#28354E" strokeWidth={3} strokeDasharray="10 8" />
                <line x1={40} y1={310} x2={860} y2={310} stroke="#28354E" strokeWidth={3} />
                <text x={44} y={56} fill={THEME.textMuted} fontFamily={FONT_MONO} fontSize={34} fontWeight={800}>
                  前日收盤基準
                </text>
                <text x={44} y={295} fill={THEME.crimson} fontFamily={FONT_MONO} fontSize={34} fontWeight={900}>
                  單日暴跌 17%
                </text>

                {/* Crash line */}
                <g clipPath="url(#crashClip)">
                  <polyline
                    points="60,82 220,76 380,88 450,94 520,285 680,276 840,292"
                    fill="none"
                    stroke={THEME.crimson}
                    strokeWidth={8}
                    strokeLinecap="round"
                    strokeLinejoin="round"
                  />
                  <circle cx={520} cy={285} r={14} fill={THEME.amber} stroke="#070B12" strokeWidth={4} />
                </g>
              </svg>

              <div style={{ fontFamily: FONT_SANS, fontSize: 36, fontWeight: 800, color: THEME.textSecondary }}>
                DeepSeek R1 證明低算力也能媲美美國頂尖模型
              </div>
            </div>

            <NewsEvidenceFrame
              clipRel="china-ai-blackmarket/clips/news_deepseek_crash.mp4"
              sourceLabel="資料畫面：Bloomberg 財經報導"
              caption="2025年初低算力神話一度重創英偉達市值"
              accent={THEME.crimson}
              durationFrames={324}
            />
          </div>
        )}

        {/* PHASE 2: Jensen Huang "Nanoseconds Behind" Quote */}
        {phase === 2 && (
          <div style={{ display: "grid", gridTemplateColumns: "1fr 1.12fr", gap: 32, height: "100%" }}>
            <div
              style={{
                backgroundColor: THEME.surface,
                border: `4px solid ${THEME.amber}`,
                borderLeft: `12px solid ${THEME.amber}`,
                borderRadius: 22,
                padding: "42px 42px",
                display: "flex",
                flexDirection: "column",
                justifyContent: "space-between",
              }}
            >
              <div style={{ fontFamily: FONT_MONO, fontSize: 34, fontWeight: 900, color: THEME.amber }}>
                2025 市場樂觀敘事 // 黃仁勛公開說法
              </div>
              <div style={{ fontFamily: FONT_DISPLAY, fontSize: 68, fontWeight: 900, color: THEME.textPrimary, lineHeight: 1.2 }}>
                「中國只落後幾納秒，
                <br />
                終將贏得這場競賽。」
              </div>
              <div style={{ fontFamily: FONT_SANS, fontSize: 36, fontWeight: 800, color: THEME.textSecondary }}>
                讓外界一度誤以為中國已徹底擺脫算力依賴
              </div>
            </div>

            <AiBrollPlate
              imgRel="china-ai-blackmarket/broll/broll_02_sea_datacenter.png"
              tag="算力迷思與現實落差"
              accent={THEME.amber}
              localFrame={frame - b3}
              spanFrames={Math.max(90, b4 - b3)}
            />
          </div>
        )}

        {/* PHASE 3: Daily Tasks vs Complex Code Reality Check */}
        {phase === 3 && (
          <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 36, height: "100%" }}>
            <div
              style={{
                backgroundColor: THEME.surface,
                border: `4px solid ${THEME.cyan}`,
                borderRadius: 22,
                padding: "44px 42px",
                display: "flex",
                flexDirection: "column",
                justifyContent: "space-between",
              }}
            >
              <div style={{ fontFamily: FONT_MONO, fontSize: 36, fontWeight: 900, color: THEME.cyan }}>
                BENCHMARK 01 // 日常任務
              </div>
              <div style={{ fontFamily: FONT_SANS, fontSize: 72, fontWeight: 900, color: THEME.textPrimary, lineHeight: 1.15 }}>
                一般對話與摘要
                <br />
                與美國不相上下
              </div>
              <div style={{ fontFamily: FONT_SANS, fontSize: 38, fontWeight: 800, color: THEME.emerald }}>
                ✓ 表面體驗幾乎追平
              </div>
            </div>

            <div
              style={{
                backgroundColor: frame >= b4Code ? THEME.crimsonSoft : THEME.surfaceDark,
                border: `5px solid ${frame >= b4Code ? THEME.crimson : THEME.borderLight}`,
                borderRadius: 22,
                padding: "44px 42px",
                display: "flex",
                flexDirection: "column",
                justifyContent: "space-between",
                opacity: frame >= b4Code ? 1 : 0.45,
              }}
            >
              <div style={{ fontFamily: FONT_MONO, fontSize: 36, fontWeight: 900, color: THEME.crimson }}>
                BENCHMARK 02 // 高難度任務
              </div>
              <div style={{ fontFamily: FONT_SANS, fontSize: 72, fontWeight: 900, color: THEME.amber, lineHeight: 1.15 }}>
                編寫複雜代碼等
                <br />
                差距立刻顯現
              </div>
              <div style={{ fontFamily: FONT_SANS, fontSize: 38, fontWeight: 800, color: "#FCA5A5" }}>
                ✕ 多位中國 AI 高管私下承認落差
              </div>
            </div>
          </div>
        )}

        {/* PHASE 4: Liang Wenfeng June 2026 Internal Speech */}
        {phase === 4 && (
          <div style={{ display: "grid", gridTemplateColumns: "1.22fr 1fr", gap: 32, height: "100%" }}>
            <div
              style={{
                backgroundColor: THEME.crimsonSoft,
                border: `5px solid ${THEME.crimson}`,
                borderRadius: 22,
                padding: "44px 44px",
                display: "flex",
                flexDirection: "column",
                justifyContent: "space-between",
              }}
            >
              <div style={{ fontFamily: FONT_MONO, fontSize: 36, fontWeight: 900, color: THEME.amber }}>
                2026.06 內部講話 // DeepSeek 創始人 梁文鋒
              </div>
              <div style={{ fontFamily: FONT_DISPLAY, fontSize: 70, fontWeight: 900, color: "#FFFFFF", lineHeight: 1.18 }}>
                「真正卡住脖子的，
                <br />
                <span style={{ color: THEME.amber }}>依然是算力資源。</span>」
              </div>
              <div style={{ fontFamily: FONT_SANS, fontSize: 38, fontWeight: 800, color: THEME.textSecondary }}>
                團隊清楚方向也懂訓練——但沒有算力就是無法突破
              </div>
            </div>

            <AiBrollPlate
              imgRel="china-ai-blackmarket/broll/broll_05_silicon_bottleneck.png"
              tag="物理上限 // 算力資源瓶頸"
              accent={THEME.crimson}
              localFrame={frame - b5}
              spanFrames={340}
            />
          </div>
        )}
      </div>
    </AbsoluteFill>
  );
};
