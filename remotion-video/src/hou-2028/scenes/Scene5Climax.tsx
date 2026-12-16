import React from "react";
import { AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { AiBrollPlate, NewsEvidenceFrame, SceneHeader, TacticalBackdrop } from "../components/SharedHud";
import { FONT_MONO, FONT_SANS, LAYOUT, THEME } from "../theme";

interface BeatWindow {
  localStart: number;
  localEnd: number;
}

export const Scene5Climax: React.FC<{ beats: Record<string, BeatWindow> }> = ({ beats }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const b2 = beats.climax_2?.localStart ?? 376;
  const b3 = beats.climax_3?.localStart ?? 712;
  const b4 = beats.climax_4?.localStart ?? 1016;
  const b5 = beats.climax_5?.localStart ?? 1380;

  const phase = frame >= b5 ? 4 : frame >= b3 ? 3 : frame >= b2 ? 2 : 1;

  const headerMap = {
    1: {
      eyebrow: "04 // 侯友宜最恐怖的戰略位置",
      title: "三人各有致命包袱，唯有侯友宜零瑕疵",
      badge: "四強條件盤點",
      color: THEME.cyan,
    },
    2: {
      eyebrow: "04 // 12 月 25 日卸任後的最大籌碼",
      title: "唯一無官職包袱，剛守住 400 萬人最大票倉",
      badge: "400 萬票倉戰功",
      color: THEME.emerald,
    },
    3: {
      eyebrow: "04 // 2024 學費 → 2026 韜光養晦",
      title: "冷眼看三強自我毀滅與猶豫，絕不早表態",
      badge: "戰略隱忍術",
      color: THEME.amber,
    },
    4: {
      eyebrow: "04 // 2027 戰場硝煙散盡後",
      title: "陣營無人可用：務實安全 × 親美路線收拾殘局",
      badge: "共識收割大局",
      color: THEME.cyan,
    },
  }[phase]!;

  const p4Local = Math.max(0, frame - b5);
  const ringT = spring({ frame: Math.max(0, p4Local - 10), fps, config: { damping: 18, stiffness: 110 } });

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
        {/* PHASE 1: 2x2 Big Elimination Card Matrix (Mobile-First, NO tiny table!) */}
        {phase === 1 && (
          <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gridTemplateRows: "1fr 1fr", gap: 24, height: "100%" }}>
            {[
              {
                name: "鄭麗文",
                badge: "淘汰 // 原罪過重",
                detail: "背負親外部勢力原罪，大選必遭反彈",
                color: THEME.crimson,
                bg: THEME.surface,
              },
              {
                name: "盧秀燕",
                badge: "受創 // 本命失守",
                detail: "2026 丟失台中護城河，不敢賭身家",
                color: THEME.orange,
                bg: THEME.surface,
              },
              {
                name: "蔣萬安",
                badge: "綁死 // 任期受限",
                detail: "台北剛險勝＋承諾做滿，退守 2032",
                color: THEME.amber,
                bg: THEME.surface,
              },
              {
                name: "侯友宜",
                badge: "鎖定 // 唯一滿血",
                detail: "無親外原罪・無敗績・無任期包袱",
                color: THEME.cyan,
                bg: THEME.cyanSoft,
              },
            ].map((item, idx) => {
              const p = spring({
                frame: Math.max(0, frame - idx * 8),
                fps,
                config: { damping: 18, stiffness: 150 },
              });
              return (
                <div
                  key={idx}
                  style={{
                    backgroundColor: item.bg,
                    border: `4px solid ${item.color}`,
                    borderRadius: 20,
                    padding: "28px 36px",
                    display: "flex",
                    flexDirection: "column",
                    justifyContent: "center",
                    opacity: p,
                    transform: `scale(${interpolate(p, [0, 1], [0.95, 1])})`,
                  }}
                >
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                    <span style={{ fontFamily: FONT_SANS, fontSize: 56, fontWeight: 900, color: THEME.textPrimary }}>
                      {item.name}
                    </span>
                    <span
                      style={{
                        padding: "8px 18px",
                        borderRadius: 10,
                        backgroundColor: `${item.color}28`,
                        border: `2px solid ${item.color}`,
                        fontFamily: FONT_SANS,
                        fontSize: 34,
                        fontWeight: 900,
                        color: item.color,
                      }}
                    >
                      {item.badge}
                    </span>
                  </div>
                  <div style={{ fontFamily: FONT_SANS, fontSize: 36, fontWeight: 700, color: THEME.textSecondary, marginTop: 14 }}>
                    {item.detail}
                  </div>
                </div>
              );
            })}
          </div>
        )}

        {/* PHASE 2: 4 Million Voter Base + Zero Office Burden */}
        {phase === 2 && (
          <div style={{ display: "grid", gridTemplateColumns: "1.12fr 1fr", gap: 30, height: "100%" }}>
            <AiBrollPlate
              imgRel="hou-2028/broll/broll_03_new_taipei_corridor.png"
              tag="12 月 25 日卸任 // 市政完美交棒"
              caption="8 年兩任期滿交接李四川，全身而退無落跑包袱"
              accent={THEME.emerald}
              localFrame={frame - b2}
              spanFrames={Math.max(120, b3 - b2)}
            />

            <div style={{ display: "flex", flexDirection: "column", justifyContent: "space-between", gap: 24 }}>
              <div
                style={{
                  flex: 1.1,
                  backgroundColor: THEME.emeraldSoft,
                  border: `4px solid ${THEME.emerald}`,
                  borderRadius: 20,
                  padding: "32px 38px",
                  display: "flex",
                  flexDirection: "column",
                  justifyContent: "center",
                }}
              >
                <div style={{ fontFamily: FONT_MONO, fontSize: 34, fontWeight: 900, color: THEME.emerald }}>
                  全台最大票倉戰功
                </div>
                <div style={{ fontFamily: FONT_MONO, fontSize: 96, fontWeight: 900, color: THEME.textPrimary, lineHeight: 1.05, marginTop: 8 }}>
                  400 萬+
                </div>
                <div style={{ fontFamily: FONT_SANS, fontSize: 40, fontWeight: 800, color: THEME.emerald, marginTop: 10 }}>
                  剛證明能守住新北最大票倉
                </div>
              </div>

              <div
                style={{
                  flex: 0.9,
                  backgroundColor: THEME.surface,
                  border: `3px solid ${THEME.cyan}`,
                  borderRadius: 20,
                  padding: "28px 38px",
                  display: "flex",
                  flexDirection: "column",
                  justifyContent: "center",
                }}
              >
                <div style={{ fontFamily: FONT_SANS, fontSize: 48, fontWeight: 900, color: THEME.cyan }}>
                  全台唯一「無官職包袱」實力派
                </div>
                <div style={{ fontFamily: FONT_SANS, fontSize: 36, color: THEME.textSecondary, marginTop: 10 }}>
                  進可攻 2028 大選，退無任何市政牽絆
                </div>
              </div>
            </div>
          </div>
        )}

        {/* PHASE 3: 2024 Lesson vs 2026 Patience + Real FTV Hou Clip */}
        {phase === 3 && (
          <div style={{ display: "grid", gridTemplateColumns: "1.15fr 1fr", gap: 30, height: "100%" }}>
            <NewsEvidenceFrame
              clipRel="hou-2028/clips/news_ftv_hou_speech.mp4"
              sourceLabel="資料畫面：民視新聞網"
              caption="卸任前不鬆口 2028：徹底韜光養晦，冷眼靜待戰局"
              accent={THEME.amber}
              durationFrames={240}
            />

            <div style={{ display: "flex", flexDirection: "column", justifyContent: "space-between", gap: 22 }}>
              <div
                style={{
                  flex: 1,
                  backgroundColor: THEME.surface,
                  border: `3px solid ${THEME.crimson}`,
                  borderLeft: `10px solid ${THEME.crimson}`,
                  borderRadius: 20,
                  padding: "28px 34px",
                  display: "flex",
                  flexDirection: "column",
                  justifyContent: "center",
                }}
              >
                <div style={{ fontFamily: FONT_MONO, fontSize: 34, fontWeight: 900, color: THEME.crimson }}>
                  2024 昂貴學費
                </div>
                <div style={{ fontFamily: FONT_SANS, fontSize: 46, fontWeight: 900, color: THEME.textPrimary, marginTop: 8 }}>
                  太早表態 → 被黨內外聯手打殘
                </div>
              </div>

              <div
                style={{
                  flex: 1,
                  backgroundColor: frame >= b4 ? THEME.amberSoft : THEME.surface,
                  border: `4px solid ${THEME.amber}`,
                  borderLeft: `10px solid ${THEME.amber}`,
                  borderRadius: 20,
                  padding: "28px 34px",
                  display: "flex",
                  flexDirection: "column",
                  justifyContent: "center",
                }}
              >
                <div style={{ fontFamily: FONT_MONO, fontSize: 34, fontWeight: 900, color: THEME.amber }}>
                  2026 徹底韜光養晦
                </div>
                <div style={{ fontFamily: FONT_SANS, fontSize: 42, fontWeight: 900, color: THEME.textPrimary, marginTop: 8, lineHeight: 1.3 }}>
                  冷眼看鄭自毀、盧猶豫、蔣縮回市府
                </div>
              </div>
            </div>
          </div>
        )}

        {/* PHASE 4: 2027 End-Game — Pragmatic Security & Pro-US Line */}
        {phase === 4 && (
          <div style={{ display: "flex", flexDirection: "column", justifyContent: "space-between", gap: 24, height: "100%" }}>
            <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 30, flex: 1 }}>
              <div
                style={{
                  backgroundColor: THEME.surface,
                  border: `4px solid ${THEME.cyan}`,
                  borderTop: `10px solid ${THEME.cyan}`,
                  borderRadius: 22,
                  padding: "38px 40px",
                  display: "flex",
                  flexDirection: "column",
                  justifyContent: "space-between",
                  opacity: ringT,
                }}
              >
                <div style={{ fontFamily: FONT_MONO, fontSize: 34, fontWeight: 900, color: THEME.cyan }}>
                  2027 戰場硝煙散盡
                </div>
                <div style={{ fontFamily: FONT_SANS, fontSize: 64, fontWeight: 900, color: THEME.textPrimary, lineHeight: 1.15 }}>
                  陣營陷入
                  <br />
                  無人可用的焦慮
                </div>
                <div style={{ fontFamily: FONT_SANS, fontSize: 36, color: THEME.textSecondary }}>
                  極端派重傷出局，穩健派急需共主止血
                </div>
              </div>

              <div
                style={{
                  backgroundColor: THEME.cyanSoft,
                  border: `4px solid ${THEME.emerald}`,
                  borderTop: `10px solid ${THEME.emerald}`,
                  borderRadius: 22,
                  padding: "38px 40px",
                  display: "flex",
                  flexDirection: "column",
                  justifyContent: "space-between",
                  opacity: ringT,
                }}
              >
                <div style={{ fontFamily: FONT_MONO, fontSize: 34, fontWeight: 900, color: THEME.emerald }}>
                  自然被推上台面收拾殘局
                </div>
                <div style={{ fontFamily: FONT_SANS, fontSize: 68, fontWeight: 900, color: THEME.amber, lineHeight: 1.15 }}>
                  務實安全
                  <br />
                  × 親美路線
                </div>
                <div style={{ fontFamily: FONT_SANS, fontSize: 36, color: THEME.textPrimary }}>
                  兼具基層實力與中間選民安全感
                </div>
              </div>
            </div>
          </div>
        )}
      </div>
    </AbsoluteFill>
  );
};
