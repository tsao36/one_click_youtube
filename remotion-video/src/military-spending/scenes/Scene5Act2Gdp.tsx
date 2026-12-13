import React from "react";
import { AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { SceneHeader, StudioBackdrop } from "../components/SharedUI";
import { ALL_151_GDP_PCT, GDP_BURDEN_TOP } from "../data";
import { FONT_MONO, FONT_SANS, LAYOUT, THEME } from "../theme";

interface Scene5Act2GdpProps {
  beatFrames: {
    act2_gdp_1: number;
    act2_gdp_2: number;
    act2_gdp_3: number;
    act2_gdp_4: number;
    act2_gdp_5: number;
    act2_gdp_6: number;
    act2_gdp_7: number;
    act2_gdp_8: number;
    act2_gdp_9: number;
  };
}

export const Scene5Act2Gdp: React.FC<Scene5Act2GdpProps> = ({ beatFrames }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  // Phase A (beats 1..5): 151-Country Cliff Barcode Chart (homage to 進壘點's iconic 151-pitch cliff!)
  // Phase B (beats 6..9): Wartime Ukraine (39.6% + 1.56T UAH) vs Europe Big 3 (2.4% / 2.3% / 2.0%)
  const showPhaseB = frame >= beatFrames.act2_gdp_6;
  const phaseBSpring = spring({
    frame: Math.max(0, frame - beatFrames.act2_gdp_6),
    fps,
    config: { damping: 20, stiffness: 130 },
  });

  const cliffSpring = spring({
    frame: Math.max(0, frame - 8),
    fps,
    config: { damping: 22, stiffness: 110 },
  });

  const showUkraineCallout = frame >= beatFrames.act2_gdp_4;
  const ukraineSpring = spring({
    frame: Math.max(0, frame - beatFrames.act2_gdp_4),
    fps,
    config: { damping: 16, stiffness: 140 },
  });

  const showExtraBudget = frame >= beatFrames.act2_gdp_7;
  const extraSpring = spring({
    frame: Math.max(0, frame - beatFrames.act2_gdp_7),
    fps,
    config: { damping: 18, stiffness: 140 },
  });

  const showEurope = frame >= beatFrames.act2_gdp_8;
  const europeSpring = spring({
    frame: Math.max(0, frame - beatFrames.act2_gdp_8),
    fps,
    config: { damping: 18, stiffness: 130 },
  });

  const chartW = 1660;
  const chartH = 390;
  const maxPct = 42;
  const y10Pct = chartH - (10 / maxPct) * chartH;

  return (
    <AbsoluteFill>
      <StudioBackdrop accent={THEME.crimson} />
      <SceneHeader
        eyebrow="第二把尺｜國防經濟負擔（SIPRI 2025 追蹤全球 151 國 GDP 佔比）"
        title={
          showPhaseB
            ? "戰時經濟 vs 和平時期：烏克蘭 39.6% 對比歐洲三大國 2%"
            : "151 國裡的極端斷崖：除烏克蘭外，沒有任何國家超過 10%"
        }
        badgeText="濾鏡：GDP 佔比 (%)"
        badgeColor={THEME.crimson}
      />

      {!showPhaseB ? (
        <>
          {/* PHASE A: 151-Country Cliff Barcode Chart */}
          <div
            style={{
              position: "absolute",
              top: 188,
              left: LAYOUT.padX,
              right: LAYOUT.padX,
              backgroundColor: THEME.surface,
              border: `1.5px solid ${THEME.border}`,
              borderRadius: 14,
              padding: "24px 34px 26px",
            }}
          >
            <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 14 }}>
              <span style={{ fontFamily: FONT_MONO, fontSize: 15, color: THEME.textSecondary }}>
                全球 151 個統計國家軍費佔 GDP 分布（由高至低排列）
              </span>
              <span style={{ fontFamily: FONT_MONO, fontSize: 15, color: THEME.crimson, fontWeight: 700 }}>
                ■ 烏克蘭 39.6%（極端異常值）  ■ 第 2–4 名（7.5%–8.8%）  ■ 其餘 147 國
              </span>
            </div>

            <svg width={chartW} height={chartH + 30} viewBox={`0 0 ${chartW} ${chartH + 30}`}>
              {/* Horizontal grid lines */}
              {[0, 10, 20, 30, 40].map((v) => {
                const y = chartH - (v / maxPct) * chartH;
                const isTen = v === 10;
                return (
                  <g key={v}>
                    <line
                      x1={46}
                      x2={chartW}
                      y1={y}
                      y2={y}
                      stroke={isTen ? THEME.crimson : "rgba(148,163,184,0.12)"}
                      strokeWidth={isTen ? 2 : 1}
                      strokeDasharray={isTen ? "8 6" : undefined}
                    />
                    <text
                      x={38}
                      y={y + 5}
                      textAnchor="end"
                      fill={isTen ? THEME.crimson : THEME.textMuted}
                      fontFamily={FONT_MONO}
                      fontSize={14}
                      fontWeight={isTen ? 700 : 500}
                    >
                      {v}%
                    </text>
                  </g>
                );
              })}

              {/* 10% Threshold Badge */}
              <g transform={`translate(${chartW - 350}, ${y10Pct - 28})`}>
                <rect x={0} y={0} width={344} height={26} rx={5} fill="rgba(239, 68, 68, 0.22)" stroke={THEME.crimson} strokeWidth={1} />
                <text x={12} y={18} fill="#FCA5A5" fontFamily={FONT_SANS} fontSize={14} fontWeight={700}>
                  10% 警戒線：其餘 150 國全數位於線下
                </text>
              </g>

              {/* 151 Vertical Bars */}
              {ALL_151_GDP_PCT.map((pct, i) => {
                const barAreaW = chartW - 60;
                const step = barAreaW / 151;
                const x = 56 + i * step;
                const w = Math.max(5.5, step - 3.2);
                const fullH = (pct / maxPct) * chartH;
                const delayFrac = Math.min(1, Math.max(0, cliffSpring * 1.25 - (i / 151) * 0.25));
                const h = fullH * delayFrac;
                const y = chartH - h;

                const fill =
                  i === 0
                    ? THEME.crimson
                    : i <= 3
                      ? THEME.orange
                      : "#3B4A62";

                return (
                  <rect
                    key={i}
                    x={x}
                    y={y}
                    width={i === 0 ? w + 3 : w}
                    height={h}
                    rx={2}
                    fill={fill}
                  />
                );
              })}

              {/* Ukraine Outlier Callout Tag */}
              {showUkraineCallout && (
                <g opacity={ukraineSpring}>
                  <line x1={62} y1={chartH - (39.6 / maxPct) * chartH} x2={125} y2={26} stroke={THEME.crimson} strokeWidth={2} />
                  <rect x={125} y={6} width={315} height={54} rx={8} fill="#2A0F14" stroke={THEME.crimson} strokeWidth={1.8} />
                  <text x={140} y={29} fill="#FFFFFF" fontFamily={FONT_SANS} fontSize={18} fontWeight={800}>
                    #1 烏克蘭：39.6% GDP
                  </text>
                  <text x={140} y={50} fill="#FCA5A5" fontFamily={FONT_MONO} fontSize={14} fontWeight={600}>
                    比第 2 名阿爾及利亞（8.8%）高出 4.5 倍
                  </text>
                </g>
              )}

              {/* Rank #2-#4 Bracket */}
              {frame >= beatFrames.act2_gdp_5 && (
                <g>
                  <line x1={82} y1={chartH - (8.8 / maxPct) * chartH - 4} x2={165} y2={185} stroke={THEME.orange} strokeWidth={1.6} />
                  <rect x={165} y={160} width={390} height={66} rx={8} fill="#1E1710" stroke={THEME.orange} strokeWidth={1.5} />
                  <text x={180} y={185} fill={THEME.orange} fontFamily={FONT_SANS} fontSize={16} fontWeight={800}>
                    緊追在後的第 2 – 4 名（全數低於 10%）
                  </text>
                  <text x={180} y={211} fill={THEME.textPrimary} fontFamily={FONT_MONO} fontSize={15} fontWeight={700}>
                    #2 阿爾及利亞 8.8% ｜ #3 以色列 7.8% ｜ #4 俄羅斯 7.5%
                  </text>
                </g>
              )}

              {/* X-axis labels */}
              <text x={56} y={chartH + 22} fill={THEME.crimson} fontFamily={FONT_MONO} fontSize={13} fontWeight={700}>
                #1 烏克蘭
              </text>
              <text x={chartW / 2} y={chartH + 22} textAnchor="middle" fill={THEME.textMuted} fontFamily={FONT_MONO} fontSize={13}>
                ← 151 個 SIPRI 統計國家 →
              </text>
              <text x={chartW} y={chartH + 22} textAnchor="end" fill={THEME.textMuted} fontFamily={FONT_MONO} fontSize={13}>
                #151 最低負擔國
              </text>
            </svg>
          </div>

          {/* Bottom Dual Summary Cards (Exact 進壘點 Frame 1 pattern!) */}
          <div
            style={{
              position: "absolute",
              top: 696,
              left: LAYOUT.padX,
              right: LAYOUT.padX,
              display: "grid",
              gridTemplateColumns: "1fr 1fr",
              gap: 24,
            }}
          >
            <div
              style={{
                backgroundColor: "#1A1014",
                border: `1.5px solid ${THEME.crimsonBorder}`,
                borderRadius: 12,
                padding: "20px 26px",
              }}
            >
              <div style={{ fontFamily: FONT_MONO, fontSize: 18, fontWeight: 800, color: THEME.crimson }}>
                第 1 名 烏克蘭：39.6% GDP（唯一破 10% 國家）
              </div>
              <div style={{ fontFamily: FONT_SANS, fontSize: 16, color: THEME.textSecondary, marginTop: 6 }}>
                將近四成的全國經濟產出直接投入戰場，屬全面戰時經濟狀態
              </div>
            </div>

            <div
              style={{
                backgroundColor: "#141923",
                border: `1.5px solid ${THEME.orangeBorder}`,
                borderRadius: 12,
                padding: "20px 26px",
              }}
            >
              <div style={{ fontFamily: FONT_MONO, fontSize: 18, fontWeight: 800, color: THEME.orange }}>
                第 2–4 名：阿爾及利亞 8.8%・以色列 7.8%・俄羅斯 7.5%
              </div>
              <div style={{ fontFamily: FONT_SANS, fontSize: 16, color: THEME.textSecondary, marginTop: 6 }}>
                其餘 150 個國家無一超過 10%，凸顯烏克蘭數據的極端斷崖
              </div>
            </div>
          </div>
        </>
      ) : (
        /* PHASE B: Wartime Ukraine vs Europe Big 3 Comparison */
        <div
          style={{
            position: "absolute",
            top: 192,
            left: LAYOUT.padX,
            right: LAYOUT.padX,
            display: "grid",
            gridTemplateColumns: "1.15fr 0.85fr",
            gap: 28,
            opacity: phaseBSpring,
            transform: `translateY(${interpolate(phaseBSpring, [0, 1], [18, 0])}px)`,
          }}
        >
          {/* Left: Ranked Comparison Bars */}
          <div
            style={{
              backgroundColor: THEME.surface,
              border: `1.5px solid ${THEME.border}`,
              borderRadius: 14,
              padding: "28px 32px",
            }}
          >
            <div style={{ fontFamily: FONT_MONO, fontSize: 15, color: THEME.textMuted, marginBottom: 18 }}>
              軍費佔 GDP 百分比對比（2025 SIPRI）
            </div>

            <div style={{ display: "flex", flexDirection: "column", gap: 18 }}>
              {GDP_BURDEN_TOP.slice(0, 8).map((item, idx) => {
                const isEuropeBig3 = ["826", "276", "250"].includes(item.iso);
                const p = spring({
                  frame: Math.max(0, frame - beatFrames.act2_gdp_6 - idx * 4),
                  fps,
                  config: { damping: 20, stiffness: 130 },
                });
                const wPct = (item.pct / 40) * 100 * p;
                const fill =
                  item.iso === "804"
                    ? THEME.crimson
                    : isEuropeBig3 && showEurope
                      ? THEME.blue
                      : item.color === "orange"
                        ? THEME.orange
                        : "#475569";

                return (
                  <div
                    key={item.iso}
                    style={{
                      display: "grid",
                      gridTemplateColumns: "110px 1fr 90px",
                      alignItems: "center",
                      gap: 16,
                      opacity: isEuropeBig3 && showEurope ? 1 : item.iso === "804" ? 1 : 0.78,
                    }}
                  >
                    <span
                      style={{
                        fontFamily: FONT_SANS,
                        fontSize: 21,
                        fontWeight: item.iso === "804" || (isEuropeBig3 && showEurope) ? 800 : 600,
                        color: item.iso === "804" ? THEME.crimson : isEuropeBig3 && showEurope ? THEME.blue : THEME.textPrimary,
                      }}
                    >
                      {item.nameZh}
                    </span>
                    <div style={{ height: 32, backgroundColor: "rgba(255,255,255,0.04)", borderRadius: 6, overflow: "hidden" }}>
                      <div style={{ height: "100%", width: `${wPct}%`, backgroundColor: fill, borderRadius: 6 }} />
                    </div>
                    <span
                      style={{
                        fontFamily: FONT_MONO,
                        fontSize: 22,
                        fontWeight: 800,
                        color: fill,
                        textAlign: "right",
                      }}
                    >
                      {item.pct.toFixed(1)}%
                    </span>
                  </div>
                );
              })}
            </div>
          </div>

          {/* Right: 2 Stacked Callout Boxes (Wartime Surge + Europe Big 3 Peacetime) */}
          <div style={{ display: "flex", flexDirection: "column", gap: 24 }}>
            {/* Box 1: Ukraine 2026-06 Supplemental Budget */}
            <div
              style={{
                backgroundColor: "#1B1014",
                border: `1.5px solid ${THEME.crimsonBorder}`,
                borderRadius: 14,
                padding: "28px 30px",
                flex: 1,
              }}
            >
              <div style={{ fontFamily: FONT_MONO, fontSize: 15, color: THEME.crimson, fontWeight: 700 }}>
                WARTIME ECONOMY｜戰時財政極限
              </div>
              <div style={{ fontFamily: FONT_SANS, fontSize: 30, fontWeight: 800, color: THEME.textPrimary, marginTop: 10 }}>
                將近四成 GDP 直接投入戰場
              </div>
              <div style={{ fontFamily: FONT_SANS, fontSize: 17, color: THEME.textSecondary, marginTop: 10, lineHeight: 1.5 }}>
                這已非一般國防預算配置，而是舉國經濟產出的全面戰時消耗。
              </div>

              <div
                style={{
                  marginTop: 22,
                  padding: "16px 20px",
                  borderRadius: 10,
                  backgroundColor: "rgba(239, 68, 68, 0.16)",
                  border: `1px solid ${THEME.crimson}`,
                  opacity: showExtraBudget ? extraSpring : 0.15,
                  transform: `scale(${showExtraBudget ? interpolate(extraSpring, [0, 1], [0.95, 1]) : 0.96})`,
                }}
              >
                <div style={{ fontFamily: FONT_MONO, fontSize: 14, color: "#FCA5A5", fontWeight: 700 }}>
                  2026 年 6 月最新追加
                </div>
                <div style={{ fontFamily: FONT_MONO, fontSize: 32, fontWeight: 800, color: "#FFFFFF", marginTop: 4 }}>
                  +1.56 兆赫里夫納
                </div>
                <div style={{ fontFamily: FONT_SANS, fontSize: 15, color: "#FECACA", marginTop: 4 }}>
                  烏克蘭國會再度追加安全與國防經費
                </div>
              </div>
            </div>

            {/* Box 2: Europe Big 3 Peacetime Baseline */}
            <div
              style={{
                backgroundColor: THEME.surface,
                border: `1.5px solid ${showEurope ? THEME.blueBorder : THEME.border}`,
                borderRadius: 14,
                padding: "26px 30px",
                opacity: showEurope ? europeSpring : 0.2,
                transform: `translateY(${showEurope ? interpolate(europeSpring, [0, 1], [16, 0]) : 16}px)`,
              }}
            >
              <div style={{ fontFamily: FONT_MONO, fontSize: 15, color: THEME.blue, fontWeight: 700 }}>
                PEACETIME BASELINE｜歐洲三大傳統經濟體
              </div>
              <div
                style={{
                  display: "grid",
                  gridTemplateColumns: "1fr 1fr 1fr",
                  gap: 14,
                  marginTop: 18,
                }}
              >
                {[
                  { name: "英國", pct: "2.4%" },
                  { name: "德國", pct: "2.3%" },
                  { name: "法國", pct: "2.0%" },
                ].map((eu) => (
                  <div
                    key={eu.name}
                    style={{
                      backgroundColor: THEME.bgElevated,
                      border: `1px solid ${THEME.borderLight}`,
                      borderRadius: 10,
                      padding: "16px 14px",
                      textAlign: "center",
                    }}
                  >
                    <div style={{ fontFamily: FONT_SANS, fontSize: 18, color: THEME.textSecondary, fontWeight: 700 }}>
                      {eu.name}
                    </div>
                    <div style={{ fontFamily: FONT_MONO, fontSize: 34, fontWeight: 800, color: THEME.blue, marginTop: 6 }}>
                      {eu.pct}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>
      )}
    </AbsoluteFill>
  );
};
