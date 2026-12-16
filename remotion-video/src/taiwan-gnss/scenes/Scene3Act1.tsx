import React from "react";
import { AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { AiBrollPlate, NewsEvidenceFrame, SceneHeader, TacticalBackdrop } from "../components/SharedHud";
import { FONT_MONO, FONT_SANS, LAYOUT, THEME } from "../theme";

interface BeatWindow {
  localStart: number;
  localEnd: number;
}

export const Scene3Act1: React.FC<{ beats: Record<string, BeatWindow> }> = ({ beats }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const b2 = beats.act1_2?.localStart ?? 273;
  const b3 = beats.act1_3?.localStart ?? 679;
  const b4 = beats.act1_4?.localStart ?? 1001;

  const phase = frame >= b4 ? 4 : frame >= b3 ? 3 : frame >= b2 ? 2 : 1;

  const headerMap = {
    1: {
      eyebrow: "02 // 破除迷思：不是普通接收器",
      title: "「不就是個接收訊號的小盒子？」——最危險的技術盲區",
      badge: "迷思拆解",
      color: THEME.orange,
    },
    2: {
      eyebrow: "02 // RTK 即時動態定位物理原理",
      title: "地面基準站如何把大氣誤差壓縮至「公分等級」",
      badge: "RTK // ±1–2 CM",
      color: THEME.cyan,
    },
    3: {
      eyebrow: "02 // 精準打擊軍事衝擊",
      title: "北斗飛彈與無人機精準度升級：打客廳絕不偏到臥室",
      badge: "CM-LEVEL TARGETING",
      color: THEME.crimson,
    },
    4: {
      eyebrow: "02 // 核心高層與軍工鏈起底",
      title: "技術主管 Yudan Yi 出身「千尋時空」——北斗地基核心供應商",
      badge: "軍工體系關聯實證",
      color: THEME.crimson,
    },
  }[phase]!;

  // RTK animation variables
  const p2Local = Math.max(0, frame - b2);
  const pulsePhase = (p2Local % 60) / 60;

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
        {/* PHASE 1: Myth vs Reality + Rooftop Antenna Plate */}
        {phase === 1 && (
          <div style={{ display: "grid", gridTemplateColumns: "1fr 1.12fr", gap: 28, height: "100%" }}>
            <div style={{ display: "flex", flexDirection: "column", gap: 22, justifyContent: "center" }}>
              <div
                style={{
                  backgroundColor: THEME.surface,
                  border: "1.5px solid #334155",
                  borderRadius: 14,
                  padding: "28px 30px",
                }}
              >
                <div style={{ fontFamily: FONT_MONO, fontSize: 14, color: THEME.textMuted, fontWeight: 700 }}>
                  COMMON MISCONCEPTION // 一般屋主誤解
                </div>
                <div style={{ fontFamily: FONT_SANS, fontSize: 28, fontWeight: 800, color: THEME.textSecondary, marginTop: 10 }}>
                  「只是被動收衛星訊號的小盒子，能有多嚴重？」
                </div>
                <div style={{ fontFamily: FONT_SANS, fontSize: 17, color: THEME.textMuted, marginTop: 10, lineHeight: 1.5 }}>
                  誤以為和手機 GPS 一樣只有被動位置顯示功能，對周邊環境與戰場毫無影響。
                </div>
              </div>

              <div
                style={{
                  backgroundColor: THEME.crimsonSoft,
                  border: `1.5px solid ${THEME.crimsonBorder}`,
                  borderLeft: `6px solid ${THEME.crimson}`,
                  borderRadius: 14,
                  padding: "28px 30px",
                }}
              >
                <div style={{ fontFamily: FONT_MONO, fontSize: 14, color: THEME.crimson, fontWeight: 700 }}>
                  TECHNICAL REALITY // 技術盲區真相
                </div>
                <div style={{ fontFamily: FONT_SANS, fontSize: 28, fontWeight: 800, color: THEME.textPrimary, marginTop: 10 }}>
                  即時誤差校準站 ＋ 寬頻數據回傳節點
                </div>
                <div style={{ fontFamily: FONT_SANS, fontSize: 17, color: THEME.textSecondary, marginTop: 10, lineHeight: 1.55 }}>
                  它能將已知精確座標與衛星觀測偏差比對並即時輸出修正值，直接賦予周邊載具軍規公分級導航能力。
                </div>
              </div>
            </div>

            <AiBrollPlate
              imgRel="taiwan-gnss/broll/broll_01_taiwan_rooftop.png"
              tag="實景示意 // 屋頂三頻天線設備"
              caption="體積僅約 15 公分的白色圓盤天線，卻掌握即時載波相位誤差修正能力"
              accent={THEME.orange}
              zoomDir="in"
              localFrame={frame}
              spanFrames={Math.max(120, b2)}
            />
          </div>
        )}

        {/* PHASE 2: Full-Stage RTK Physics Animation */}
        {phase === 2 && (
          <div style={{ display: "flex", flexDirection: "column", gap: 20, height: "100%" }}>
            <div
              style={{
                flex: 1,
                backgroundColor: THEME.surfaceDark,
                border: `1.5px solid ${THEME.cyanBorder}`,
                borderRadius: 16,
                padding: "18px 26px",
                position: "relative",
                overflow: "hidden",
              }}
            >
              <svg width="100%" height="100%" viewBox="0 0 1680 520" style={{ display: "block" }}>
                {/* Orbital Satellites */}
                <g transform="translate(840, 62)">
                  <rect x="-110" y="-22" width="220" height="44" rx="8" fill="#162238" stroke={THEME.cyan} strokeWidth="2" />
                  <text x="0" y="7" textAnchor="middle" fill={THEME.textPrimary} fontFamily={FONT_MONO} fontSize="18" fontWeight="800">
                    GNSS / 北斗衛星軌道
                  </text>
                </g>

                {/* Ionosphere Distortion Band */}
                <rect x="120" y="138" width="1440" height="58" rx="28" fill="rgba(249, 115, 22, 0.10)" stroke={THEME.orangeBorder} strokeDasharray="8 6" />
                <text x="840" y="173" textAnchor="middle" fill={THEME.orange} fontFamily={FONT_SANS} fontSize="20" fontWeight="800">
                  大氣層電離層 / 對流層折射干擾（造成原始衛星定位 ±3–10 公尺漂移誤差）
                </text>

                {/* Left Path: Standard Phone GPS */}
                <line x1="760" y1="84" x2="360" y2="355" stroke="#64748B" strokeWidth="2.5" strokeDasharray="8 6" />
                <g transform="translate(360, 405)">
                  <circle cx="0" cy="-22" r="54" fill="rgba(148,163,184,0.08)" stroke="#64748B" strokeDasharray="5 4" strokeWidth="2" />
                  <rect x="-140" y="-42" width="280" height="84" rx="12" fill={THEME.surface} stroke="#475569" strokeWidth="1.5" />
                  <text x="0" y="-8" textAnchor="middle" fill={THEME.textSecondary} fontFamily={FONT_SANS} fontSize="21" fontWeight="800">
                    一般手機 GPS 定位
                  </text>
                  <text x="0" y="22" textAnchor="middle" fill="#94A3B8" fontFamily={FONT_MONO} fontSize="20" fontWeight="700">
                    誤差範圍：± 3.0m – 10.0m
                  </text>
                </g>

                {/* Right Path: RTK Reference Station -> Correction -> Target */}
                <line x1="890" y1="84" x2="1040" y2="355" stroke={THEME.cyan} strokeWidth="3" />
                {/* Signal pulse traveling from satellite to RTK station */}
                <circle
                  cx={interpolate(pulsePhase, [0, 1], [890, 1040])}
                  cy={interpolate(pulsePhase, [0, 1], [84, 355])}
                  r="7"
                  fill={THEME.cyan}
                />

                {/* Rooftop RTK Reference Base Station */}
                <g transform="translate(1040, 405)">
                  <rect x="-155" y="-46" width="310" height="92" rx="12" fill="#0F1F36" stroke={THEME.cyan} strokeWidth="2" />
                  <text x="0" y="-12" textAnchor="middle" fill={THEME.cyan} fontFamily={FONT_SANS} fontSize="21" fontWeight="800">
                    民宅屋頂 RTK 基準站
                  </text>
                  <text x="0" y="18" textAnchor="middle" fill={THEME.textPrimary} fontFamily={FONT_SANS} fontSize="16">
                    已知精確固定座標 → 即時計算大氣誤差
                  </text>
                </g>

                {/* Correction Vector Arrow from RTK Station to Missile/UAV */}
                <line x1="1195" y1="405" x2="1325" y2="405" stroke={THEME.crimson} strokeWidth="3.5" />
                <circle
                  cx={interpolate(pulsePhase, [0, 1], [1200, 1320])}
                  cy={405}
                  r="6"
                  fill={THEME.crimson}
                />
                <text x="1260" y="384" textAnchor="middle" fill={THEME.crimson} fontFamily={FONT_SANS} fontSize="15" fontWeight="800">
                  即時誤差修正
                </text>

                {/* Precision Locked Target */}
                <g transform="translate(1485, 405)">
                  <rect x="-155" y="-46" width="310" height="92" rx="12" fill="rgba(239,68,68,0.16)" stroke={THEME.crimson} strokeWidth="2.5" />
                  <text x="0" y="-12" textAnchor="middle" fill={THEME.textPrimary} fontFamily={FONT_SANS} fontSize="21" fontWeight="800">
                    終端載具精準鎖定
                  </text>
                  <text x="0" y="18" textAnchor="middle" fill={THEME.crimson} fontFamily={FONT_MONO} fontSize="22" fontWeight="900">
                    精度：± 1 – 2 公分
                  </text>
                </g>
              </svg>
            </div>

            <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr 1fr", gap: 20 }}>
              {[
                { k: "STEP 01", t: "固定基準座標", d: "預先鎖定台灣沿海民宅屋頂絕對經緯高程", c: THEME.cyan },
                { k: "STEP 02", t: "即時差分計算", d: "連續接收載波相位，實時反推大氣層折射誤差", c: THEME.orange },
                { k: "STEP 03", t: "公分級輸出", d: "透過網路或無線回傳修正向量，消除數公尺漂移", c: THEME.crimson },
              ].map((card, i) => (
                <div
                  key={i}
                  style={{
                    backgroundColor: THEME.surface,
                    border: `1.5px solid ${card.c}55`,
                    borderTop: `4px solid ${card.c}`,
                    borderRadius: 12,
                    padding: "16px 22px",
                  }}
                >
                  <div style={{ fontFamily: FONT_MONO, fontSize: 13, fontWeight: 700, color: card.c }}>{card.k}</div>
                  <div style={{ fontFamily: FONT_SANS, fontSize: 21, fontWeight: 800, color: THEME.textPrimary, marginTop: 4 }}>{card.t}</div>
                  <div style={{ fontFamily: FONT_SANS, fontSize: 15, color: THEME.textSecondary, marginTop: 4 }}>{card.d}</div>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* PHASE 3: Dr. Su Tzu-yun News Feed + Window Precision Matrix */}
        {phase === 3 && (
          <div style={{ display: "grid", gridTemplateColumns: "1.25fr 1fr", gap: 28, height: "100%" }}>
            <NewsEvidenceFrame
              clipRel="taiwan-gnss/clips/news_su_rtk.mp4"
              sourceLabel="資料畫面：三立新聞LIVE (2026-12-14)"
              caption="蘇紫雲所長警告：RTK 技術可讓載具精準鎖定特定建築物窗戶"
              accent={THEME.crimson}
              durationFrames={290}
            />

            <div style={{ display: "flex", flexDirection: "column", gap: 18, justifyContent: "center" }}>
              <div
                style={{
                  backgroundColor: THEME.surface,
                  border: `1.5px solid ${THEME.crimsonBorder}`,
                  borderRadius: 14,
                  padding: "26px 28px",
                }}
              >
                <div style={{ fontFamily: FONT_MONO, fontSize: 14, color: THEME.crimson, fontWeight: 700 }}>
                  BEIDOU + RTK WEAPONIZATION
                </div>
                <div style={{ fontFamily: FONT_SANS, fontSize: 30, fontWeight: 900, color: THEME.textPrimary, marginTop: 10 }}>
                  「打客廳，絕不偏到臥室」
                </div>
                <div style={{ fontFamily: FONT_SANS, fontSize: 17, color: THEME.textSecondary, marginTop: 10, lineHeight: 1.55 }}>
                  一旦台灣沿海密集佈建基準站，外部敵對勢力的北斗導引飛彈與自殺無人機，便能從區域打擊升級為單一門窗級的精準獵殺。
                </div>
              </div>

              <div
                style={{
                  backgroundColor: THEME.surface,
                  border: `1.5px solid ${THEME.borderLight}`,
                  borderRadius: 14,
                  padding: "22px 26px",
                  display: "grid",
                  gridTemplateColumns: "1fr 1fr",
                  gap: 16,
                }}
              >
                <div>
                  <div style={{ fontFamily: FONT_SANS, fontSize: 15, color: THEME.textMuted }}>一般衛星導引</div>
                  <div style={{ fontFamily: FONT_MONO, fontSize: 34, fontWeight: 800, color: THEME.textSecondary, marginTop: 4 }}>± 5.0 m</div>
                </div>
                <div>
                  <div style={{ fontFamily: FONT_SANS, fontSize: 15, color: THEME.crimson }}>結合屋頂 RTK 後</div>
                  <div style={{ fontFamily: FONT_MONO, fontSize: 34, fontWeight: 900, color: THEME.crimson, marginTop: 4 }}>± 0.02 m</div>
                </div>
              </div>
            </div>
          </div>
        )}

        {/* PHASE 4: Yudan Yi Evidence Clip + Supply Chain Lineage */}
        {phase === 4 && (
          <div style={{ display: "grid", gridTemplateColumns: "1fr 1.15fr", gap: 28, height: "100%" }}>
            <NewsEvidenceFrame
              clipRel="taiwan-gnss/clips/news_yudan_yi.mp4"
              sourceLabel="資料畫面：三立新聞LIVE (2026-12-14)"
              caption="起底核心人員：Yudan Yi（易玉丹）過往履歷曝光"
              accent={THEME.crimson}
              durationFrames={132}
            />

            <div style={{ display: "flex", flexDirection: "column", justifyContent: "space-between", gap: 14 }}>
              {[
                {
                  node: "GEODNET 共同創辦人兼 GNSS 部門主管",
                  title: "Yudan Yi（易玉丹）",
                  sub: "主導核心衛星定位演算法與基準站系統架構",
                  color: THEME.orange,
                },
                {
                  node: "出身關鍵企業",
                  title: "千尋位置（千尋時空）",
                  sub: "正是北斗衛星「地基增強系統」核心供應商",
                  color: THEME.crimson,
                },
                {
                  node: "背後出資背景",
                  title: "境外兵器工業集團出資成立",
                  sub: "直接連結敵對軍事工業體系與精準武器導航鏈",
                  color: THEME.crimson,
                },
              ].map((item, idx) => {
                const p = spring({
                  frame: Math.max(0, frame - b4 - idx * 14),
                  fps,
                  config: { damping: 18, stiffness: 140 },
                });
                return (
                  <React.Fragment key={idx}>
                    <div
                      style={{
                        flex: 1,
                        backgroundColor: THEME.surface,
                        border: `1.5px solid ${item.color}66`,
                        borderLeft: `5px solid ${item.color}`,
                        borderRadius: 14,
                        padding: "18px 24px",
                        display: "flex",
                        flexDirection: "column",
                        justifyContent: "center",
                        opacity: p,
                        transform: `translateX(${interpolate(p, [0, 1], [20, 0])}px)`,
                      }}
                    >
                      <div style={{ fontFamily: FONT_MONO, fontSize: 13, fontWeight: 700, color: item.color }}>{item.node}</div>
                      <div style={{ fontFamily: FONT_SANS, fontSize: 26, fontWeight: 800, color: THEME.textPrimary, marginTop: 4 }}>
                        {item.title}
                      </div>
                      <div style={{ fontFamily: FONT_SANS, fontSize: 16, color: THEME.textSecondary, marginTop: 4 }}>
                        {item.sub}
                      </div>
                    </div>
                    {idx < 2 && (
                      <div style={{ textAlign: "center", fontFamily: FONT_MONO, fontSize: 18, fontWeight: 900, color: THEME.crimson, lineHeight: 0.7 }}>
                        ▲ 技術與背景鏈結 ▲
                      </div>
                    )}
                  </React.Fragment>
                );
              })}
            </div>
          </div>
        )}
      </div>
    </AbsoluteFill>
  );
};
