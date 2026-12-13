import React from "react";
import { AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { SceneHeader, StudioBackdrop } from "../components/SharedUI";
import { GLOBAL_STATS } from "../data";
import { FONT_MONO, FONT_SANS, LAYOUT, THEME } from "../theme";

interface Scene2IntroProps {
  beatFrames: {
    intro_1: number;
    intro_2: number;
    intro_3: number;
    intro_4: number;
    intro_5: number;
    intro_6: number;
  };
}

export const Scene2Intro: React.FC<Scene2IntroProps> = ({ beatFrames }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const kpis = [
    {
      value: "$2.887 兆",
      label: "2025 全球軍費總額",
      sub: "SIPRI 有紀錄以來歷史新高",
      color: THEME.orange,
      start: 6,
    },
    {
      value: "連續 11 年",
      label: "全球軍費不間斷成長",
      sub: "冷戰結束後最長擴張週期",
      color: THEME.crimson,
      start: beatFrames.intro_2,
    },
    {
      value: "2.5%",
      label: "佔全球 GDP 總量比例",
      sub: "每 $100 全球產出就有 $2.5 投入國防",
      color: THEME.blue,
      start: beatFrames.intro_3,
    },
  ];

  const showConcentration = frame >= beatFrames.intro_4;
  const concSpring = spring({
    frame: Math.max(0, frame - beatFrames.intro_4),
    fps,
    config: { damping: 20, stiffness: 120 },
  });

  const segments = [
    { label: "美國 33.1%", pct: 33.1, color: THEME.orange },
    { label: "中國 11.6%", pct: 11.6, color: "#EA580C" },
    { label: "俄 5.8%", pct: 5.8, color: "#C2410C" },
    { label: "德 4.0%", pct: 4.0, color: "#9A3412" },
    { label: "印 3.9%", pct: 3.9, color: "#7C2D12" },
    { label: "其餘 146 國合計 41.6%", pct: 41.6, color: "#263244" },
  ];

  return (
    <AbsoluteFill>
      <StudioBackdrop accent={THEME.orange} />
      <SceneHeader
        eyebrow="SIPRI 2025 全球軍費資料庫（涵蓋 151 國）"
        title="2.887 兆美元創歷史新高，但前五強就吃掉 58%"
        badgeText="全球總覽"
        badgeColor={THEME.orange}
      />

      {/* 3-Column KPI Cards (進壘點 signature style) */}
      <div
        style={{
          position: "absolute",
          top: 205,
          left: LAYOUT.padX,
          right: LAYOUT.padX,
          display: "grid",
          gridTemplateColumns: "1fr 1fr 1fr",
          gap: 28,
        }}
      >
        {kpis.map((k, idx) => {
          const p = spring({
            frame: Math.max(0, frame - k.start),
            fps,
            config: { damping: 18, stiffness: 140 },
          });
          const vis = frame >= k.start;
          return (
            <div
              key={idx}
              style={{
                backgroundColor: THEME.surface,
                border: `1.5px solid ${vis ? `${k.color}70` : THEME.border}`,
                borderRadius: 14,
                padding: "34px 32px",
                opacity: vis ? interpolate(p, [0, 1], [0, 1]) : 0.15,
                transform: `translateY(${vis ? interpolate(p, [0, 1], [24, 0]) : 20}px)`,
              }}
            >
              <div
                style={{
                  fontFamily: FONT_MONO,
                  fontSize: 60,
                  fontWeight: 800,
                  color: k.color,
                  lineHeight: 1.1,
                  letterSpacing: "-0.02em",
                }}
              >
                {k.value}
              </div>
              <div
                style={{
                  fontFamily: FONT_SANS,
                  fontSize: 24,
                  fontWeight: 700,
                  color: THEME.textPrimary,
                  marginTop: 16,
                }}
              >
                {k.label}
              </div>
              <div
                style={{
                  fontFamily: FONT_SANS,
                  fontSize: 17,
                  color: THEME.textSecondary,
                  marginTop: 6,
                }}
              >
                {k.sub}
              </div>
            </div>
          );
        })}
      </div>

      {/* Concentration Dominance Strip */}
      <div
        style={{
          position: "absolute",
          top: 495,
          left: LAYOUT.padX,
          right: LAYOUT.padX,
          backgroundColor: THEME.surface,
          border: `1.5px solid ${THEME.border}`,
          borderRadius: 14,
          padding: "30px 34px",
          opacity: showConcentration ? interpolate(concSpring, [0, 1], [0, 1]) : 0,
          transform: `translateY(${showConcentration ? interpolate(concSpring, [0, 1], [28, 0]) : 28}px)`,
        }}
      >
        <div
          style={{
            display: "flex",
            justifyContent: "space-between",
            alignItems: "baseline",
            marginBottom: 18,
          }}
        >
          <div style={{ fontFamily: FONT_SANS, fontSize: 24, fontWeight: 700, color: THEME.textPrimary }}>
            高度集中的軍費版圖：前五大國合計 <span style={{ color: THEME.orange, fontFamily: FONT_MONO }}>$1.686 兆（58%）</span>
          </div>
          <div style={{ fontFamily: FONT_MONO, fontSize: 16, color: THEME.textSecondary }}>
            對照：北約 32 國合計 $1.581 兆（55%）
          </div>
        </div>

        {/* Stacked 100% Bar */}
        <div
          style={{
            width: "100%",
            height: 76,
            borderRadius: 10,
            overflow: "hidden",
            display: "flex",
            border: `1px solid ${THEME.borderLight}`,
          }}
        >
          {segments.map((seg, i) => {
            const w = seg.pct * concSpring;
            return (
              <div
                key={i}
                style={{
                  width: `${w}%`,
                  height: "100%",
                  backgroundColor: seg.color,
                  borderRight: i < segments.length - 1 ? "2px solid #080B10" : "none",
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "center",
                  overflow: "hidden",
                  padding: "0 6px",
                }}
              >
                <span
                  style={{
                    fontFamily: FONT_SANS,
                    fontSize: seg.pct > 10 ? 18 : 14,
                    fontWeight: 700,
                    color: i === 5 ? THEME.textSecondary : "#FFFFFF",
                    whiteSpace: "nowrap",
                  }}
                >
                  {seg.label}
                </span>
              </div>
            );
          })}
        </div>

        {/* Bottom 2-column contrast callouts */}
        <div
          style={{
            display: "grid",
            gridTemplateColumns: "1fr 1fr",
            gap: 20,
            marginTop: 22,
          }}
        >
          <div
            style={{
              backgroundColor: THEME.orangeSoft,
              border: `1px solid ${THEME.orangeBorder}`,
              borderRadius: 10,
              padding: "16px 22px",
              display: "flex",
              justifyContent: "space-between",
              alignItems: "center",
            }}
          >
            <div>
              <div style={{ fontFamily: FONT_SANS, fontSize: 18, fontWeight: 700, color: THEME.orange }}>
                前五大軍費國（美、中、俄、德、印）
              </div>
              <div style={{ fontFamily: FONT_SANS, fontSize: 15, color: THEME.textSecondary, marginTop: 4 }}>
                僅 5 個國家就佔據超過一半的全球國防支出
              </div>
            </div>
            <div style={{ fontFamily: FONT_MONO, fontSize: 34, fontWeight: 800, color: THEME.orange }}>
              {GLOBAL_STATS.top5SharePct}%
            </div>
          </div>

          <div
            style={{
              backgroundColor: THEME.blueSoft,
              border: `1px solid ${THEME.blueBorder}`,
              borderRadius: 10,
              padding: "16px 22px",
              display: "flex",
              justifyContent: "space-between",
              alignItems: "center",
            }}
          >
            <div>
              <div style={{ fontFamily: FONT_SANS, fontSize: 18, fontWeight: 700, color: THEME.blue }}>
                北約 32 個成員國總和
              </div>
              <div style={{ fontFamily: FONT_SANS, fontSize: 15, color: THEME.textSecondary, marginTop: 4 }}>
                合計 $1.581 兆美元，集體安全體系的規模優勢
              </div>
            </div>
            <div style={{ fontFamily: FONT_MONO, fontSize: 34, fontWeight: 800, color: THEME.blue }}>
              {GLOBAL_STATS.nato32SharePct}%
            </div>
          </div>
        </div>
      </div>
    </AbsoluteFill>
  );
};
