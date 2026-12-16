import React from "react";
import { AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { AiBrollPlate, NewsEvidenceFrame, SceneHeader, TacticalBackdrop } from "../components/SharedHud";
import { TaiwanStrategicMap } from "../components/TaiwanStrategicMap";
import { FONT_MONO, FONT_SANS, LAYOUT, THEME } from "../theme";

interface BeatWindow {
  localStart: number;
  localEnd: number;
}

export const Scene1Hook: React.FC<{ beats: Record<string, BeatWindow> }> = ({ beats }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const b2 = beats.hook_2?.localStart ?? 544;
  const b3 = beats.hook_3?.localStart ?? 906;

  const phase = frame >= b3 ? 3 : frame >= b2 ? 2 : 1;

  const headerInfo =
    phase === 1
      ? {
          eyebrow: "PROLOGUE // 2026.12 台灣國安情資警報",
          title: "全台 47 座神秘屋頂天線，高度重疊「紅色登陸沙灘」",
          badge: "作戰安全警報：47 站點",
          color: THEME.crimson,
        }
      : phase === 2
        ? {
            eyebrow: "PROLOGUE // 民宅屋頂的隱形破口",
            title: "不是特務偷裝——是屋主為年賺一萬六千五親手架設",
            badge: "年酬 NT$16,500",
            color: THEME.orange,
          }
        : {
            eyebrow: "PROLOGUE // 誤差壓縮效應",
            title: "從「砸在空地」到「精準鑽進客廳窗戶」",
            badge: "誤差壓縮至公分級",
            color: THEME.crimson,
          };

  const countAnim = interpolate(frame, [160, 320], [1, 47], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  // Missile convergence animation during Phase 3
  const p3Local = Math.max(0, frame - b3);
  const convT = spring({ frame: Math.max(0, p3Local - 35), fps, config: { damping: 20, stiffness: 90 } });
  const scatterR = interpolate(convT, [0, 1], [118, 12]);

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
        {/* PHASE 1: Taiwan Strategic Map + 47 Red Stations Telemetry */}
        {phase === 1 && (
          <div style={{ display: "grid", gridTemplateColumns: "1.42fr 1fr", gap: 28, height: "100%" }}>
            <div
              style={{
                backgroundColor: "rgba(11, 16, 25, 0.85)",
                border: `1.5px solid ${THEME.borderLight}`,
                borderRadius: 16,
                overflow: "hidden",
                position: "relative",
              }}
            >
              <TaiwanStrategicMap
                width={1000}
                height={750}
                mode="coast_47"
                revealProgress={interpolate(frame, [140, 310], [0.1, 1], {
                  extrapolateLeft: "clamp",
                  extrapolateRight: "clamp",
                })}
              />
              <div
                style={{
                  position: "absolute",
                  top: 16,
                  left: 18,
                  padding: "7px 14px",
                  borderRadius: 8,
                  backgroundColor: "rgba(7,10,15,0.88)",
                  border: `1px solid ${THEME.crimsonBorder}`,
                  fontFamily: FONT_MONO,
                  fontSize: 14,
                  fontWeight: 700,
                  color: THEME.crimson,
                }}
              >
                LIVE TRACKING // COASTAL RED BEACH OVERLAY
              </div>
            </div>

            <div style={{ display: "flex", flexDirection: "column", gap: 18 }}>
              <div
                style={{
                  backgroundColor: THEME.surface,
                  border: `1.5px solid ${THEME.crimsonBorder}`,
                  borderTop: `4px solid ${THEME.crimson}`,
                  borderRadius: 14,
                  padding: "24px 28px",
                }}
              >
                <div style={{ fontFamily: FONT_MONO, fontSize: 15, color: THEME.crimson, fontWeight: 700 }}>
                  已掌握非法基準站總數
                </div>
                <div style={{ display: "flex", alignItems: "baseline", gap: 12, marginTop: 8 }}>
                  <span style={{ fontFamily: FONT_MONO, fontSize: 72, fontWeight: 900, color: THEME.textPrimary, lineHeight: 1 }}>
                    {Math.round(countAnim)}
                  </span>
                  <span style={{ fontFamily: FONT_SANS, fontSize: 28, fontWeight: 800, color: THEME.crimson }}>
                    座民宅屋頂天線
                  </span>
                </div>
                <div style={{ fontFamily: FONT_SANS, fontSize: 17, color: THEME.textSecondary, marginTop: 10 }}>
                  集中於桃園、高雄、宜蘭等西部及東北部戰略沿海
                </div>
              </div>

              <div
                style={{
                  backgroundColor: THEME.surface,
                  border: `1.5px solid ${THEME.borderLight}`,
                  borderRadius: 14,
                  padding: "20px 26px",
                  display: "flex",
                  flexDirection: "column",
                  gap: 12,
                }}
              >
                <div style={{ fontFamily: FONT_MONO, fontSize: 14, color: THEME.orange, fontWeight: 700 }}>
                  KEY INTELLIGENCE FINDINGS
                </div>
                {[
                  { k: "戰略重疊", v: "高度貼合專家評估之潛在紅色登陸沙灘" },
                  { k: "時間基準", v: "截至 2026 年 12 月國安單位清查掌握" },
                  { k: "風險本質", v: "未經審驗射頻站直接暴露海岸座標參數" },
                ].map((row, idx) => (
                  <div
                    key={idx}
                    style={{
                      display: "flex",
                      alignItems: "center",
                      gap: 12,
                      padding: "10px 14px",
                      borderRadius: 8,
                      backgroundColor: "rgba(255,255,255,0.03)",
                    }}
                  >
                    <span style={{ fontFamily: FONT_SANS, fontSize: 15, fontWeight: 800, color: THEME.orange, minWidth: 74 }}>
                      {row.k}
                    </span>
                    <span style={{ fontFamily: FONT_SANS, fontSize: 16, color: THEME.textPrimary }}>{row.v}</span>
                  </div>
                ))}
              </div>
            </div>
          </div>
        )}

        {/* PHASE 2: Taiwan Rooftop AI B-Roll + NT$16,500 Money Bait */}
        {phase === 2 && (
          <div style={{ display: "grid", gridTemplateColumns: "1.18fr 1fr", gap: 28, height: "100%" }}>
            <AiBrollPlate
              imgRel="taiwan-gnss/broll/broll_01_taiwan_rooftop.png"
              tag="現場情境還原 // 台灣沿海公寓頂樓"
              caption="水塔旁突兀架設的小型白色三頻 GNSS 圓盤天線與黑色同軸電纜"
              accent={THEME.orange}
              localFrame={frame - b2}
              spanFrames={Math.max(120, b3 - b2)}
            />

            <div style={{ display: "flex", flexDirection: "column", justifyContent: "space-between", gap: 18 }}>
              {[
                {
                  tag: "01 // NOT COVERT ESPIONAGE",
                  title: "並非境外特務潛入偷裝",
                  val: "47 戶",
                  desc: "由台灣本地屋主親自在自家水泥頂樓與女兒牆施工架設。",
                  color: THEME.crimson,
                },
                {
                  tag: "02 // ANNUAL CASH BAIT",
                  title: "每戶年度租金報酬",
                  val: "NT$16,500",
                  desc: "折合約 500 美元（平均每月僅約 1,375 元台幣）。",
                  color: THEME.orange,
                },
                {
                  tag: "03 // COGNITIVE TRAP",
                  title: "屋主以為的「被動收入」",
                  val: "飛彈校準點",
                  desc: "以為只是單純出租頂樓空間與網路，實則替敵方精準校準定位。",
                  color: THEME.amber,
                },
              ].map((card, i) => {
                const p = spring({
                  frame: Math.max(0, frame - b2 - i * 12),
                  fps,
                  config: { damping: 18, stiffness: 140 },
                });
                return (
                  <div
                    key={i}
                    style={{
                      flex: 1,
                      backgroundColor: THEME.surface,
                      border: `1.5px solid ${card.color}55`,
                      borderLeft: `5px solid ${card.color}`,
                      borderRadius: 14,
                      padding: "22px 26px",
                      display: "flex",
                      flexDirection: "column",
                      justifyContent: "center",
                      opacity: p,
                      transform: `translateY(${interpolate(p, [0, 1], [18, 0])}px)`,
                    }}
                  >
                    <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                      <span style={{ fontFamily: FONT_MONO, fontSize: 13, fontWeight: 700, color: card.color }}>
                        {card.tag}
                      </span>
                      <span style={{ fontFamily: FONT_MONO, fontSize: 28, fontWeight: 900, color: card.color }}>
                        {card.val}
                      </span>
                    </div>
                    <div style={{ fontFamily: FONT_SANS, fontSize: 25, fontWeight: 800, color: THEME.textPrimary, marginTop: 6 }}>
                      {card.title}
                    </div>
                    <div style={{ fontFamily: FONT_SANS, fontSize: 17, color: THEME.textSecondary, marginTop: 6, lineHeight: 1.45 }}>
                      {card.desc}
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        )}

        {/* PHASE 3: Error Compression HUD + Authentic SetNews Dr. Su Clip */}
        {phase === 3 && (
          <div style={{ display: "grid", gridTemplateColumns: "1.12fr 1fr", gap: 26, height: "100%" }}>
            {/* Animated Ballistic Error Compression Diagram */}
            <div
              style={{
                backgroundColor: THEME.surfaceDark,
                border: `1.5px solid ${THEME.crimsonBorder}`,
                borderRadius: 16,
                padding: "22px 26px",
                display: "flex",
                flexDirection: "column",
                justifyContent: "space-between",
              }}
            >
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                <div>
                  <div style={{ fontFamily: FONT_MONO, fontSize: 14, color: THEME.crimson, fontWeight: 700 }}>
                    CEP ERROR COMPRESSION SIMULATION
                  </div>
                  <div style={{ fontFamily: FONT_SANS, fontSize: 24, fontWeight: 800, color: THEME.textPrimary, marginTop: 4 }}>
                    誤差半徑收斂示意：空地 → 客廳窗戶
                  </div>
                </div>
                <div
                  style={{
                    padding: "6px 14px",
                    borderRadius: 8,
                    backgroundColor: convT > 0.7 ? THEME.crimsonSoft : "rgba(148,163,184,0.12)",
                    border: `1px solid ${convT > 0.7 ? THEME.crimson : THEME.borderLight}`,
                    fontFamily: FONT_MONO,
                    fontSize: 18,
                    fontWeight: 800,
                    color: convT > 0.7 ? THEME.crimson : THEME.textSecondary,
                  }}
                >
                  {convT > 0.7 ? "CEP ≈ 公分級" : "CEP ≈ 公尺級"}
                </div>
              </div>

              <svg width="100%" height="430" viewBox="0 0 820 430" style={{ display: "block" }}>
                {/* Tactical floorplan / building outline */}
                <rect x="60" y="50" width="700" height="330" rx="12" fill="#0B1220" stroke="#1E293B" strokeWidth="1.5" />
                {/* Empty courtyard zone */}
                <rect x="95" y="90" width="240" height="250" rx="8" fill="rgba(148,163,184,0.05)" stroke="#334155" strokeDasharray="6 4" />
                <text x="215" y="122" textAnchor="middle" fill="#64748B" fontFamily={FONT_SANS} fontSize="16" fontWeight="700">
                  建物旁空地（無修正落點）
                </text>

                {/* Apartment structure with living room & bedroom */}
                <rect x="380" y="90" width="340" height="250" rx="6" fill="#131E33" stroke="#475569" strokeWidth="2" />
                <line x1="550" y1="90" x2="550" y2="340" stroke="#475569" strokeWidth="2" />
                <text x="465" y="130" textAnchor="middle" fill={THEME.textPrimary} fontFamily={FONT_SANS} fontSize="18" fontWeight="800">
                  住戶客廳
                </text>
                <text x="635" y="130" textAnchor="middle" fill={THEME.textMuted} fontFamily={FONT_SANS} fontSize="18" fontWeight="700">
                  臥室
                </text>

                {/* Living room window frame */}
                <rect x="420" y="210" width="90" height="58" rx="4" fill="rgba(6,182,212,0.16)" stroke={THEME.cyan} strokeWidth="2.5" />
                <text x="465" y="294" textAnchor="middle" fill={THEME.cyan} fontFamily={FONT_MONO} fontSize="14" fontWeight="700">
                  客廳窗戶座標
                </text>

                {/* Uncorrected scatter ring */}
                <circle
                  cx={285}
                  cy={225}
                  r={105}
                  fill="rgba(148,163,184,0.06)"
                  stroke="#64748B"
                  strokeWidth="1.5"
                  strokeDasharray="6 5"
                  opacity={1 - convT * 0.65}
                />

                {/* Animated converging CEP circle locking onto living room window */}
                {(() => {
                  const cx = interpolate(convT, [0, 1], [285, 465]);
                  const cy = interpolate(convT, [0, 1], [225, 239]);
                  return (
                    <g>
                      <circle
                        cx={cx}
                        cy={cy}
                        r={scatterR}
                        fill="rgba(239,68,68,0.14)"
                        stroke={THEME.crimson}
                        strokeWidth="2.5"
                      />
                      <line x1={cx - 24} y1={cy} x2={cx + 24} y2={cy} stroke={THEME.crimson} strokeWidth="2" />
                      <line x1={cx} y1={cy - 24} x2={cx} y2={cy + 24} stroke={THEME.crimson} strokeWidth="2" />
                      <circle cx={cx} cy={cy} r={5} fill={THEME.crimson} />
                    </g>
                  );
                })()}
              </svg>

              <div
                style={{
                  display: "grid",
                  gridTemplateColumns: "1fr 1fr",
                  gap: 14,
                }}
              >
                <div style={{ padding: "12px 16px", borderRadius: 10, backgroundColor: "rgba(255,255,255,0.03)", border: "1px solid #1E293B" }}>
                  <div style={{ fontFamily: FONT_MONO, fontSize: 13, color: THEME.textMuted }}>一般衛星誤差</div>
                  <div style={{ fontFamily: FONT_SANS, fontSize: 18, fontWeight: 700, color: THEME.textSecondary, marginTop: 4 }}>
                    原本只會砸在空地
                  </div>
                </div>
                <div style={{ padding: "12px 16px", borderRadius: 10, backgroundColor: THEME.crimsonSoft, border: `1px solid ${THEME.crimsonBorder}` }}>
                  <div style={{ fontFamily: FONT_MONO, fontSize: 13, color: THEME.crimson }}>裝設地面基準站後</div>
                  <div style={{ fontFamily: FONT_SANS, fontSize: 18, fontWeight: 800, color: THEME.textPrimary, marginTop: 4 }}>
                    誤差壓縮至公分等級
                  </div>
                </div>
              </div>
            </div>

            {/* Right: Authentic SetNews INDSR Expert Clip */}
            <NewsEvidenceFrame
              clipRel="taiwan-gnss/clips/news_su_rtk.mp4"
              sourceLabel="資料畫面：三立新聞LIVE (2026-12-14)"
              caption="國防安全研究院 蘇紫雲所長受訪解析精準度衝擊"
              accent={THEME.crimson}
              durationFrames={290}
            />
          </div>
        )}
      </div>
    </AbsoluteFill>
  );
};
