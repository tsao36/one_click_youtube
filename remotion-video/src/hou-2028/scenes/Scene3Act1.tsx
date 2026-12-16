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

  const b2 = beats.act1_2?.localStart ?? 446;
  const b3 = beats.act1_3?.localStart ?? 923;
  const b4 = beats.act1_4?.localStart ?? 1251;

  const phase = frame >= b4 ? 4 : frame >= b3 ? 3 : frame >= b2 ? 2 : 1;

  const headerMap = {
    1: {
      eyebrow: "02 // 為何鄭麗文必敗",
      title: "親外部敵對勢力路線：把低頭包裝成和平",
      badge: "極端妥協路線",
      color: THEME.crimson,
    },
    2: {
      eyebrow: "02 // 2026 地方選舉殘酷檢驗",
      title: "不滿意度飆破 58%！候選人選前急切割",
      badge: "民意劇烈反彈",
      color: THEME.crimson,
    },
    3: {
      eyebrow: "02 // 台灣面臨的真實威脅",
      title: "選民很清楚：沒有實力的妥協只會換來吞併",
      badge: "安全警覺觸發",
      color: THEME.orange,
    },
    4: {
      eyebrow: "02 // 路線天花板效應",
      title: "越拒絕退讓黨權，全國支持度越撞進死胡同",
      badge: "死胡同天花板",
      color: THEME.crimson,
    },
  }[phase]!;

  // Animated curve progress for Phase 4
  const p4Local = Math.max(0, frame - b4);
  const curveT = spring({ frame: Math.max(0, p4Local - 10), fps, config: { damping: 20, stiffness: 90 } });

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
        {/* PHASE 1: Party HQ Tension B-Roll + Two Appeasement Reality Cards */}
        {phase === 1 && (
          <div style={{ display: "grid", gridTemplateColumns: "1.12fr 1fr", gap: 32, height: "100%" }}>
            <AiBrollPlate
              imgRel="hou-2028/broll/broll_02_party_hq_tension.png"
              tag="黨中央會議室 // 路線對峙"
              caption="深層結構或許有票，卻完全背離台灣主流民意"
              accent={THEME.crimson}
              localFrame={frame}
              spanFrames={Math.max(120, b2)}
            />

            <div style={{ display: "flex", flexDirection: "column", justifyContent: "space-between", gap: 24 }}>
              <div
                style={{
                  flex: 1,
                  backgroundColor: THEME.surface,
                  border: `3px solid ${THEME.crimson}`,
                  borderLeft: `10px solid ${THEME.crimson}`,
                  borderRadius: 20,
                  padding: "32px 36px",
                  display: "flex",
                  flexDirection: "column",
                  justifyContent: "center",
                }}
              >
                <div style={{ fontFamily: FONT_MONO, fontSize: 34, fontWeight: 900, color: THEME.crimson }}>
                  政治主張標籤
                </div>
                <div style={{ fontFamily: FONT_SANS, fontSize: 54, fontWeight: 900, color: THEME.textPrimary, marginTop: 12 }}>
                  高喊一中框架・反對台獨
                </div>
                <div style={{ fontFamily: FONT_SANS, fontSize: 36, color: THEME.textSecondary, marginTop: 10 }}>
                  直接踩中中間選民最敏感的國安紅線
                </div>
              </div>

              <div
                style={{
                  flex: 1,
                  backgroundColor: THEME.crimsonSoft,
                  border: `3px solid ${THEME.orange}`,
                  borderLeft: `10px solid ${THEME.orange}`,
                  borderRadius: 20,
                  padding: "32px 36px",
                  display: "flex",
                  flexDirection: "column",
                  justifyContent: "center",
                }}
              >
                <div style={{ fontFamily: FONT_MONO, fontSize: 34, fontWeight: 900, color: THEME.orange }}>
                  包裝話術破功
                </div>
                <div style={{ fontFamily: FONT_SANS, fontSize: 54, fontWeight: 900, color: THEME.textPrimary, marginTop: 12 }}>
                  向威脅低頭 ≠ 真正和平
                </div>
                <div style={{ fontFamily: FONT_SANS, fontSize: 36, color: THEME.textSecondary, marginTop: 10 }}>
                  一進全國大選立刻變成全黨票房毒藥
                </div>
              </div>
            </div>
          </div>
        )}

        {/* PHASE 2: Real CTS News Poll (20% Approve / 58% Disapprove!) + Cutting Ties */}
        {phase === 2 && (
          <div style={{ display: "grid", gridTemplateColumns: "1.22fr 1fr", gap: 30, height: "100%" }}>
            <NewsEvidenceFrame
              clipRel="hou-2028/clips/news_cts_poll.mp4"
              sourceLabel="資料畫面：華視新聞 CH52 (2026-12-16)"
              caption="選後民調：鄭麗文滿意度僅 20%，不滿意度高達 58%"
              accent={THEME.crimson}
              durationFrames={195}
            />

            <div style={{ display: "flex", flexDirection: "column", justifyContent: "space-between", gap: 22 }}>
              <div
                style={{
                  flex: 1.1,
                  backgroundColor: THEME.crimsonSoft,
                  border: `4px solid ${THEME.crimson}`,
                  borderRadius: 20,
                  padding: "30px 36px",
                  display: "flex",
                  flexDirection: "column",
                  justifyContent: "center",
                }}
              >
                <div style={{ fontFamily: FONT_MONO, fontSize: 34, fontWeight: 900, color: THEME.crimson }}>
                  不滿意度過半
                </div>
                <div style={{ display: "flex", alignItems: "baseline", gap: 18, marginTop: 8 }}>
                  <span style={{ fontFamily: FONT_MONO, fontSize: 108, fontWeight: 900, color: THEME.amber, lineHeight: 1 }}>
                    58%
                  </span>
                  <span style={{ fontFamily: FONT_SANS, fontSize: 42, fontWeight: 900, color: THEME.textPrimary }}>
                    對比僅 20% 滿意
                  </span>
                </div>
              </div>

              <div
                style={{
                  flex: 0.9,
                  backgroundColor: THEME.surface,
                  border: `3px solid ${THEME.orange}`,
                  borderRadius: 20,
                  padding: "28px 36px",
                  display: "flex",
                  flexDirection: "column",
                  justifyContent: "center",
                }}
              >
                <div style={{ fontFamily: FONT_SANS, fontSize: 48, fontWeight: 900, color: THEME.textPrimary }}>
                  地方候選人選前刻意切割
                </div>
                <div style={{ fontFamily: FONT_SANS, fontSize: 36, color: THEME.textSecondary, marginTop: 10 }}>
                  就怕沾上親外部勢力標籤嚇跑中間選民
                </div>
              </div>
            </div>
          </div>
        )}

        {/* PHASE 3: Strait Threat Reality B-Roll + 3 Thick Threat Cards */}
        {phase === 3 && (
          <div style={{ display: "grid", gridTemplateColumns: "1.1fr 1fr", gap: 30, height: "100%" }}>
            <AiBrollPlate
              imgRel="hou-2028/broll/broll_05_strait_deterrence.png"
              tag="台海現實 // 外部敵對壓力"
              caption="台灣長期面對軍事、灰區與經濟三重脅迫"
              accent={THEME.orange}
              localFrame={frame - b3}
              spanFrames={Math.max(120, b4 - b3)}
            />

            <div style={{ display: "flex", flexDirection: "column", justifyContent: "space-between", gap: 20 }}>
              {[
                { label: "01 // 軍事威嚇", text: "常態化軍機艦擾台與封鎖演練", color: THEME.crimson },
                { label: "02 // 灰區滲透", text: "假訊息、認知作戰與基礎設施滲透", color: THEME.orange },
                { label: "03 // 經濟脅迫", text: "單方面中止關稅優惠與貿易施壓", color: THEME.amber },
              ].map((row, idx) => (
                <div
                  key={idx}
                  style={{
                    flex: 1,
                    backgroundColor: THEME.surface,
                    border: `3px solid ${row.color}`,
                    borderLeft: `10px solid ${row.color}`,
                    borderRadius: 18,
                    padding: "22px 32px",
                    display: "flex",
                    flexDirection: "column",
                    justifyContent: "center",
                  }}
                >
                  <div style={{ fontFamily: FONT_MONO, fontSize: 34, fontWeight: 900, color: row.color }}>
                    {row.label}
                  </div>
                  <div style={{ fontFamily: FONT_SANS, fontSize: 38, fontWeight: 800, color: THEME.textPrimary, marginTop: 6 }}>
                    {row.text}
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* PHASE 4: Divergence Ceiling Chart SVG (Thick >= 6px lines, >= 36px labels) */}
        {phase === 4 && (
          <div style={{ display: "flex", flexDirection: "column", gap: 22, height: "100%" }}>
            <div
              style={{
                flex: 1,
                backgroundColor: THEME.surfaceDark,
                border: `3px solid ${THEME.crimson}`,
                borderRadius: 20,
                padding: "24px 32px",
              }}
            >
              <svg width="100%" height="100%" viewBox="0 0 1720 560" style={{ display: "block" }}>
                {/* Axes */}
                <line x1="140" y1="470" x2="1580" y2="470" stroke={THEME.borderLight} strokeWidth="5" />
                <line x1="140" y1="60" x2="140" y2="470" stroke={THEME.borderLight} strokeWidth="5" />

                {/* X-Axis Labels (>= 34px) */}
                <text x="200" y="530" fill={THEME.textSecondary} fontFamily={FONT_SANS} fontSize="36" fontWeight="800">
                  黨內初選
                </text>
                <text x="820" y="530" fill={THEME.textSecondary} fontFamily={FONT_SANS} fontSize="36" fontWeight="800">
                  2026 檢驗
                </text>
                <text x="1400" y="530" fill={THEME.crimson} fontFamily={FONT_SANS} fontSize="36" fontWeight="900">
                  2028 大選
                </text>

                {/* Ceiling Wall */}
                <line x1="140" y1="210" x2="1580" y2="210" stroke={THEME.amber} strokeWidth="5" strokeDasharray="16 10" />
                <text x="165" y="185" fill={THEME.amber} fontFamily={FONT_SANS} fontSize="38" fontWeight="900">
                  路線天花板（深層基本盤極限）
                </text>

                {/* National Support Curve plunging */}
                <path
                  d="M 220 270 Q 650 300, 920 355 T 1480 440"
                  fill="none"
                  stroke={THEME.crimson}
                  strokeWidth="9"
                  strokeDasharray="1600"
                  strokeDashoffset={interpolate(curveT, [0, 1], [1600, 0])}
                />
                <circle cx="1480" cy="440" r="14" fill={THEME.crimson} opacity={curveT} />
                <text x="1080" y="345" fill={THEME.crimson} fontFamily={FONT_SANS} fontSize="42" fontWeight="900" opacity={curveT}>
                  全國支持度走進死胡同 ↓
                </text>

                {/* Deep Base Line staying flat */}
                <path
                  d="M 220 270 L 880 250 L 1480 245"
                  fill="none"
                  stroke={THEME.cyan}
                  strokeWidth="6"
                  strokeDasharray="1400"
                  strokeDashoffset={interpolate(curveT, [0, 1], [1400, 0])}
                />
                <text x="1060" y="125" fill={THEME.cyan} fontFamily={FONT_SANS} fontSize="38" fontWeight="900" opacity={curveT}>
                  拒退黨權 → 淪為反彈力量箭靶
                </text>
              </svg>
            </div>
          </div>
        )}
      </div>
    </AbsoluteFill>
  );
};
