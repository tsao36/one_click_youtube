import React from "react";
import { AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { AiBrollPlate, NewsEvidenceFrame, SceneHeader, TacticalBackdrop } from "../components/SharedHud";
import { FONT_MONO, FONT_SANS, LAYOUT, THEME } from "../theme";

interface BeatWindow {
  localStart: number;
  localEnd: number;
}

export const Scene1Hook: React.FC<{ beats: Record<string, BeatWindow> }> = ({ beats }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const b2 = beats.hook_2?.localStart ?? 335;
  const b3 = beats.hook_3?.localStart ?? 651;
  const b4 = beats.hook_4?.localStart ?? 820;

  const phase = frame >= b3 ? 3 : frame >= b2 ? 2 : 1;

  const headerInfo =
    phase === 1
      ? {
          eyebrow: "PROLOGUE // 2028 藍營出線預言大翻轉",
          title: "盧鄭對決？蔣萬安接班？名嘴全看錯了",
          badge: "錯判主流劇本",
          color: THEME.crimson,
        }
      : phase === 2
        ? {
            eyebrow: "PROLOGUE // 2028 最大黑馬浮現",
            title: "低調到幾乎消失的侯友宜，才是最大贏家",
            badge: "實力派隱身術",
            color: THEME.cyan,
          }
        : {
            eyebrow: "PROLOGUE // 政治淘汰賽實況",
            title: "三強互咬消耗，唯一沒沾血的老刑警等清場",
            badge: "等待戰場清理",
            color: THEME.amber,
          };

  // Phase 3 animated battlefield clearance progress
  const p3Local = Math.max(0, frame - b3);
  const clearT = spring({ frame: Math.max(0, p3Local - 12), fps, config: { damping: 20, stiffness: 100 } });
  const mudPulse = Math.sin(p3Local * 0.14) * 6;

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
        {/* PHASE 1: Mainstream Illusion Crossed Out + Chessboard AI B-Roll */}
        {phase === 1 && (
          <div style={{ display: "grid", gridTemplateColumns: "1fr 1.12fr", gap: 32, height: "100%" }}>
            <div style={{ display: "flex", flexDirection: "column", justifyContent: "space-between", gap: 24 }}>
              <div
                style={{
                  flex: 1,
                  backgroundColor: THEME.surface,
                  border: `3px solid ${THEME.crimson}`,
                  borderRadius: 20,
                  padding: "32px 36px",
                  display: "flex",
                  flexDirection: "column",
                  justifyContent: "center",
                  position: "relative",
                }}
              >
                <div style={{ fontFamily: FONT_MONO, fontSize: 34, fontWeight: 800, color: THEME.crimson }}>
                  01 // 盧秀燕 × 鄭麗文
                </div>
                <div
                  style={{
                    fontFamily: FONT_SANS,
                    fontSize: 58,
                    fontWeight: 900,
                    color: THEME.textMuted,
                    marginTop: 12,
                    textDecoration: "line-through",
                    textDecorationColor: THEME.crimson,
                    textDecorationThickness: "6px",
                  }}
                >
                  兩個女人的戰爭
                </div>
                <div style={{ fontFamily: FONT_SANS, fontSize: 36, color: THEME.textSecondary, marginTop: 10 }}>
                  名嘴只盯著黨權正面對撞
                </div>
              </div>

              <div
                style={{
                  flex: 1,
                  backgroundColor: THEME.surface,
                  border: `3px solid ${THEME.orange}`,
                  borderRadius: 20,
                  padding: "32px 36px",
                  display: "flex",
                  flexDirection: "column",
                  justifyContent: "center",
                }}
              >
                <div style={{ fontFamily: FONT_MONO, fontSize: 34, fontWeight: 800, color: THEME.orange }}>
                  02 // 蔣萬安 2028
                </div>
                <div
                  style={{
                    fontFamily: FONT_SANS,
                    fontSize: 58,
                    fontWeight: 900,
                    color: THEME.textMuted,
                    marginTop: 12,
                    textDecoration: "line-through",
                    textDecorationColor: THEME.orange,
                    textDecorationThickness: "6px",
                  }}
                >
                  幻想提前接班出征
                </div>
                <div style={{ fontFamily: FONT_SANS, fontSize: 36, color: THEME.textSecondary, marginTop: 10 }}>
                  忽略連任苦戰與任期死結
                </div>
              </div>
            </div>

            <AiBrollPlate
              imgRel="hou-2028/broll/broll_01_political_chessboard.png"
              tag="戰場沙盤 // 三強互耗"
              accent={THEME.crimson}
              localFrame={frame}
              spanFrames={Math.max(120, b2)}
            />
          </div>
        )}

        {/* PHASE 2: Hou Yu-ih True Contender + FTV Real News Footage */}
        {phase === 2 && (
          <div style={{ display: "grid", gridTemplateColumns: "1fr 1.18fr", gap: 32, height: "100%" }}>
            <div style={{ display: "flex", flexDirection: "column", justifyContent: "space-between", gap: 24 }}>
              <div
                style={{
                  flex: 1.15,
                  backgroundColor: THEME.cyanSoft,
                  border: `4px solid ${THEME.cyan}`,
                  borderRadius: 20,
                  padding: "36px 40px",
                  display: "flex",
                  flexDirection: "column",
                  justifyContent: "center",
                }}
              >
                <div style={{ fontFamily: FONT_MONO, fontSize: 34, fontWeight: 900, color: THEME.cyan }}>
                  2028 TRUE CONTENDER
                </div>
                <div style={{ fontFamily: FONT_SANS, fontSize: 104, fontWeight: 900, color: THEME.textPrimary, lineHeight: 1.05, marginTop: 12 }}>
                  侯友宜
                </div>
                <div style={{ fontFamily: FONT_SANS, fontSize: 40, fontWeight: 800, color: THEME.amber, marginTop: 14 }}>
                  低調隱身 → 極大機率代表出征
                </div>
              </div>

              <div
                style={{
                  flex: 0.85,
                  backgroundColor: THEME.surface,
                  border: `3px solid ${THEME.borderLight}`,
                  borderRadius: 20,
                  padding: "28px 36px",
                  display: "flex",
                  flexDirection: "column",
                  justifyContent: "center",
                }}
              >
                <div style={{ fontFamily: FONT_SANS, fontSize: 44, fontWeight: 900, color: THEME.textPrimary }}>
                  為何不是檯面那三人？
                </div>
                <div style={{ fontFamily: FONT_SANS, fontSize: 36, color: THEME.textSecondary, marginTop: 10, lineHeight: 1.35 }}>
                  路線原罪 × 失去地盤 × 任期綁死，全在原地內耗。
                </div>
              </div>
            </div>

            <NewsEvidenceFrame
              clipRel="hou-2028/clips/news_ftv_hou_speech.mp4"
              sourceLabel="資料畫面：民視新聞網"
              caption="侯友宜選後保持低調：專注市政交接，對 2028 不鬆口"
              accent={THEME.cyan}
              durationFrames={240}
            />
          </div>
        )}

        {/* PHASE 3: Battlefield Elimination Topology SVG (Thick >= 5px lines, >= 34px labels) */}
        {phase === 3 && (
          <div style={{ display: "flex", flexDirection: "column", gap: 24, height: "100%" }}>
            <div
              style={{
                flex: 1,
                backgroundColor: THEME.surfaceDark,
                border: `3px solid ${THEME.amber}`,
                borderRadius: 20,
                padding: "16px 24px",
                position: "relative",
              }}
            >
              <svg width="100%" height="100%" viewBox="0 0 1720 580" style={{ display: "block" }}>
                {/* Left Mud Attrition Ring */}
                <ellipse
                  cx="540"
                  cy="290"
                  rx="455"
                  ry="235"
                  fill="rgba(239, 68, 68, 0.12)"
                  stroke={THEME.crimson}
                  strokeWidth="6"
                  strokeDasharray="16 10"
                />
                <text x="540" y="95" textAnchor="middle" fill={THEME.crimson} fontFamily={FONT_SANS} fontSize="42" fontWeight="900">
                  泥巴互咬消耗區（路線與權力內耗）
                </text>

                {/* Three contenders inside attrition zone */}
                <g transform={`translate(${320 + mudPulse}, 230)`}>
                  <rect x="-155" y="-56" width="310" height="112" rx="16" fill={THEME.surface} stroke={THEME.crimson} strokeWidth="5" />
                  <text x="0" y="-4" textAnchor="middle" fill={THEME.textPrimary} fontFamily={FONT_SANS} fontSize="44" fontWeight="900">
                    鄭麗文
                  </text>
                  <text x="0" y="40" textAnchor="middle" fill={THEME.crimson} fontFamily={FONT_SANS} fontSize="34" fontWeight="800">
                    親外路線箭靶
                  </text>
                </g>

                <g transform={`translate(${760 - mudPulse}, 230)`}>
                  <rect x="-155" y="-56" width="310" height="112" rx="16" fill={THEME.surface} stroke={THEME.orange} strokeWidth="5" />
                  <text x="0" y="-4" textAnchor="middle" fill={THEME.textPrimary} fontFamily={FONT_SANS} fontSize="44" fontWeight="900">
                    盧秀燕
                  </text>
                  <text x="0" y="40" textAnchor="middle" fill={THEME.orange} fontFamily={FONT_SANS} fontSize="34" fontWeight="800">
                    台中失守受創
                  </text>
                </g>

                {/* Clash arrows */}
                <line x1="480" y1="230" x2="600" y2="230" stroke={THEME.crimson} strokeWidth="7" />

                <g transform="translate(540, 415)">
                  <rect x="-175" y="-56" width="350" height="112" rx="16" fill={THEME.surface} stroke={THEME.amber} strokeWidth="5" />
                  <text x="0" y="-4" textAnchor="middle" fill={THEME.textPrimary} fontFamily={FONT_SANS} fontSize="44" fontWeight="900">
                    蔣萬安
                  </text>
                  <text x="0" y="40" textAnchor="middle" fill={THEME.amber} fontFamily={FONT_SANS} fontSize="34" fontWeight="800">
                    苦戰任期綁死
                  </text>
                </g>

                {/* Thick arrow to Survivor */}
                <line
                  x1="1010"
                  y1="290"
                  x2={interpolate(clearT, [0, 1], [1030, 1170])}
                  y2="290"
                  stroke={THEME.cyan}
                  strokeWidth="8"
                />

                {/* Right: Untouched Veteran Survivor */}
                <g transform="translate(1435, 290)" opacity={clearT}>
                  <rect
                    x="-245"
                    y="-175"
                    width="490"
                    height="350"
                    rx="24"
                    fill="rgba(34, 211, 238, 0.14)"
                    stroke={THEME.cyan}
                    strokeWidth="6"
                  />
                  <text x="0" y="-95" textAnchor="middle" fill={THEME.cyan} fontFamily={FONT_MONO} fontSize="34" fontWeight="900">
                    ZERO CASUALTY
                  </text>
                  <text x="0" y="-12" textAnchor="middle" fill={THEME.textPrimary} fontFamily={FONT_SANS} fontSize="72" fontWeight="900">
                    侯友宜
                  </text>
                  <text x="0" y="55" textAnchor="middle" fill={THEME.emerald} fontFamily={FONT_SANS} fontSize="38" fontWeight="900">
                    ✔ 唯一沒沾到血
                  </text>
                  <text x="0" y="112" textAnchor="middle" fill={THEME.amber} fontFamily={FONT_SANS} fontSize="38" fontWeight="900">
                    ✔ 剛守住新北地盤
                  </text>
                </g>
              </svg>
            </div>

            {frame >= b4 && (
              <div
                style={{
                  backgroundColor: THEME.cyanSoft,
                  border: `3px solid ${THEME.cyan}`,
                  borderRadius: 16,
                  padding: "20px 36px",
                  display: "flex",
                  justifyContent: "space-between",
                  alignItems: "center",
                }}
              >
                <span style={{ fontFamily: FONT_SANS, fontSize: 42, fontWeight: 900, color: THEME.textPrimary }}>
                  老刑警戰略：先等戰場清理完畢，再出面收割大局
                </span>
                <span style={{ fontFamily: FONT_MONO, fontSize: 38, fontWeight: 900, color: THEME.cyan }}>
                  CLEAN SWEEP
                </span>
              </div>
            )}
          </div>
        )}
      </div>
    </AbsoluteFill>
  );
};
