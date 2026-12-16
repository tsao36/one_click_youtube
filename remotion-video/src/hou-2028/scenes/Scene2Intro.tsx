import React from "react";
import { AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { AiBrollPlate, NewsEvidenceFrame, SceneHeader, TacticalBackdrop } from "../components/SharedHud";
import { TaiwanSixCapitalsMap } from "../components/TaiwanSixCapitalsMap";
import { FONT_MONO, FONT_SANS, LAYOUT, THEME } from "../theme";

interface BeatWindow {
  localStart: number;
  localEnd: number;
  houSplit?: number;
}

export const Scene2Intro: React.FC<{ beats: Record<string, BeatWindow> }> = ({ beats }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const b2 = beats.intro_2?.localStart ?? 343;
  const b3 = beats.intro_3?.localStart ?? 647;
  const b4 = beats.intro_3?.houSplit ?? (b3 + 485);

  const phase = frame >= b4 ? 4 : frame >= b3 ? 3 : frame >= b2 ? 2 : 1;

  const headerMap = {
    1: {
      eyebrow: "01 // 2026.11.28 九合一開票夜",
      title: "一場地方選舉，徹底打亂 2028 接班梯隊",
      badge: "六都版圖重組",
      color: THEME.amber,
    },
    2: {
      eyebrow: "01 // 地方執政版圖縮水",
      title: "北北桃驚險守住，但「台中失守」引爆究責",
      badge: "台中翻盤破口",
      color: THEME.crimson,
    },
    3: {
      eyebrow: "01 // 選後權力死局",
      title: "距離 2028 只剩一年多：鄭、盧、蔣全陷困局",
      badge: "三強互卡死局",
      color: THEME.orange,
    },
    4: {
      eyebrow: "01 // 12 月 25 日卸任倒數",
      title: "侯友宜交棒李四川：對 2028 隻字不提",
      badge: "只拚市政交接",
      color: THEME.cyan,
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
        {/* PHASE 1: Real Taiwan Six Capitals Map */}
        {phase === 1 && (
          <div style={{ display: "grid", gridTemplateColumns: "1.45fr 1fr", gap: 30, height: "100%" }}>
            <div
              style={{
                backgroundColor: "rgba(10, 15, 26, 0.9)",
                border: `3px solid ${THEME.borderLight}`,
                borderRadius: 20,
                overflow: "hidden",
                position: "relative",
              }}
            >
              <TaiwanSixCapitalsMap width={1040} height={740} highlightTaichung />
            </div>

            <div style={{ display: "flex", flexDirection: "column", justifyContent: "space-between", gap: 22 }}>
              <div
                style={{
                  flex: 1,
                  backgroundColor: THEME.surface,
                  border: `3px solid ${THEME.blue}`,
                  borderRadius: 20,
                  padding: "30px 34px",
                  display: "flex",
                  flexDirection: "column",
                  justifyContent: "center",
                }}
              >
                <div style={{ fontFamily: FONT_MONO, fontSize: 34, fontWeight: 900, color: THEME.blue }}>
                  2026.11.28 // 守住陣地
                </div>
                <div style={{ fontFamily: FONT_SANS, fontSize: 54, fontWeight: 900, color: THEME.textPrimary, marginTop: 10 }}>
                  台北・新北・桃園
                </div>
                <div style={{ fontFamily: FONT_SANS, fontSize: 36, color: THEME.textSecondary, marginTop: 10 }}>
                  表面過關，實則暗潮洶湧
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
                <div style={{ fontFamily: FONT_MONO, fontSize: 34, fontWeight: 900, color: THEME.amber }}>
                  CRITICAL LOSS // 中台灣翻盤
                </div>
                <div style={{ fontFamily: FONT_SANS, fontSize: 58, fontWeight: 900, color: THEME.textPrimary, marginTop: 10 }}>
                  台中失守（何欣純勝）
                </div>
                <div style={{ fontFamily: FONT_SANS, fontSize: 36, color: THEME.amber, marginTop: 10 }}>
                  在野接班梯隊直接被打亂
                </div>
              </div>
            </div>
          </div>
        )}

        {/* PHASE 2: Authentic CNA Taichung Flip Footage + Shrinkage Impact */}
        {phase === 2 && (
          <div style={{ display: "grid", gridTemplateColumns: "1.22fr 1fr", gap: 30, height: "100%" }}>
            <NewsEvidenceFrame
              clipRel="hou-2028/clips/news_cna_taichung_flip.mp4"
              sourceLabel="資料畫面：中央社 CNA (2026-11-28)"
              caption="台中翻盤：何欣純勝選，藍營痛失中台灣執政權"
              accent={THEME.crimson}
              durationFrames={250}
            />

            <div style={{ display: "flex", flexDirection: "column", justifyContent: "space-between", gap: 22 }}>
              {[
                {
                  tag: "IMPACT 01 // 執政縮水",
                  title: "中台灣防線出現破口",
                  desc: "藍營失去台中執政權，六都過半優勢不再。",
                  color: THEME.crimson,
                },
                {
                  tag: "IMPACT 02 // 究責引爆",
                  title: "選後黨內互打浮上檯面",
                  desc: "究責聲浪直指黨中央路線與交棒失敗。",
                  color: THEME.orange,
                },
              ].map((card, idx) => {
                const p = spring({
                  frame: Math.max(0, frame - b2 - idx * 10),
                  fps,
                  config: { damping: 18, stiffness: 140 },
                });
                return (
                  <div
                    key={idx}
                    style={{
                      flex: 1,
                      backgroundColor: THEME.surface,
                      border: `3px solid ${card.color}`,
                      borderLeft: `10px solid ${card.color}`,
                      borderRadius: 20,
                      padding: "32px 36px",
                      display: "flex",
                      flexDirection: "column",
                      justifyContent: "center",
                      opacity: p,
                      transform: `translateX(${interpolate(p, [0, 1], [18, 0])}px)`,
                    }}
                  >
                    <div style={{ fontFamily: FONT_MONO, fontSize: 34, fontWeight: 900, color: card.color }}>
                      {card.tag}
                    </div>
                    <div style={{ fontFamily: FONT_SANS, fontSize: 52, fontWeight: 900, color: THEME.textPrimary, marginTop: 10 }}>
                      {card.title}
                    </div>
                    <div style={{ fontFamily: FONT_SANS, fontSize: 36, color: THEME.textSecondary, marginTop: 10, lineHeight: 1.35 }}>
                      {card.desc}
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        )}

        {/* PHASE 3: MNews Caucus + 3 Deadlocked Leaders */}
        {phase === 3 && (
          <div style={{ display: "grid", gridTemplateColumns: "1.15fr 1fr", gap: 30, height: "100%" }}>
            <NewsEvidenceFrame
              clipRel="hou-2028/clips/news_mnews_fu6.mp4"
              sourceLabel="資料畫面：鏡新聞 (2026-12-16)"
              caption="傅崐萁黨團大會喊話：點名 6 位領袖坐下來談 2028"
              accent={THEME.orange}
              durationFrames={210}
            />

            <div style={{ display: "flex", flexDirection: "column", justifyContent: "space-between", gap: 18 }}>
              {[
                {
                  name: "鄭麗文",
                  issue: "握黨機器・不願只當造王者",
                  color: THEME.crimson,
                },
                {
                  name: "盧秀燕",
                  issue: "卸任在即・失去台中護城河",
                  color: THEME.orange,
                },
                {
                  name: "蔣萬安",
                  issue: "台北打完硬仗・依然驚魂未定",
                  color: THEME.amber,
                },
              ].map((item, idx) => (
                <div
                  key={idx}
                  style={{
                    flex: 1,
                    backgroundColor: THEME.surface,
                    border: `3px solid ${item.color}`,
                    borderLeft: `10px solid ${item.color}`,
                    borderRadius: 18,
                    padding: "22px 32px",
                    display: "flex",
                    flexDirection: "column",
                    justifyContent: "center",
                  }}
                >
                  <div style={{ fontFamily: FONT_SANS, fontSize: 50, fontWeight: 900, color: item.color }}>
                    {item.name}
                  </div>
                  <div style={{ fontFamily: FONT_SANS, fontSize: 36, fontWeight: 800, color: THEME.textPrimary, marginTop: 6 }}>
                    {item.issue}
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* PHASE 4: Hou Yu-ih & Lee Chuan Handover + Corridor B-Roll */}
        {phase === 4 && (
          <div style={{ display: "grid", gridTemplateColumns: "1.15fr 1fr", gap: 30, height: "100%" }}>
            <NewsEvidenceFrame
              clipRel="hou-2028/clips/news_ftv_hou_li.mp4"
              sourceLabel="資料畫面：民視新聞網"
              caption="新北順利交棒給李四川後，侯友宜雙手一攤不提 2028"
              accent={THEME.cyan}
              durationFrames={180}
            />

            <div style={{ display: "flex", flexDirection: "column", justifyContent: "space-between", gap: 20 }}>
              <div
                style={{
                  backgroundColor: THEME.cyanSoft,
                  border: `4px solid ${THEME.cyan}`,
                  borderRadius: 20,
                  padding: "26px 34px",
                  display: "flex",
                  justifyContent: "space-between",
                  alignItems: "center",
                }}
              >
                <div>
                  <div style={{ fontFamily: FONT_MONO, fontSize: 34, fontWeight: 900, color: THEME.cyan }}>
                    2026.12.25 卸任
                  </div>
                  <div style={{ fontFamily: FONT_SANS, fontSize: 48, fontWeight: 900, color: THEME.textPrimary, marginTop: 4 }}>
                    只拚市政交接・對 2028 隻字不提
                  </div>
                </div>
              </div>

              <div style={{ flex: 1, minHeight: 0 }}>
                <AiBrollPlate
                  imgRel="hou-2028/broll/broll_03_new_taipei_corridor.png"
                  tag="新北市府交接走廊"
                  caption="兩任 8 年任滿退居幕後，成功保留完整實力"
                  accent={THEME.cyan}
                  localFrame={frame - b4}
                  spanFrames={240}
                  style={{ height: "100%" }}
                />
              </div>
            </div>
          </div>
        )}
      </div>
    </AbsoluteFill>
  );
};
