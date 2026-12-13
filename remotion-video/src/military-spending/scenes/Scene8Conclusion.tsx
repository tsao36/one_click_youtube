import React from "react";
import { AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { SceneHeader, StudioBackdrop } from "../components/SharedUI";
import { FONT_MONO, FONT_SANS, LAYOUT, THEME } from "../theme";

interface Scene8ConclusionProps {
  beatFrames: {
    concl_1: number;
    concl_2: number;
    concl_3: number;
    concl_4: number;
    concl_5: number;
    concl_6: number;
    concl_7: number;
  };
}

export const Scene8Conclusion: React.FC<Scene8ConclusionProps> = ({ beatFrames }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const rulers = [
    {
      num: "尺規 01",
      name: "絕對總金額",
      reveal: "全球投射能力",
      examples: "美國 $9,544 億・中國 $3,355 億",
      sub: "衡量硬體採購、研發與跨洲軍事投射規模",
      color: THEME.orange,
      start: beatFrames.concl_2,
    },
    {
      num: "尺規 02",
      name: "GDP 佔比",
      reveal: "經濟極限消耗",
      examples: "烏克蘭 39.6%・俄羅斯 7.5%",
      sub: "衡量備戰與戰爭對整體國民經濟的真實擠壓",
      color: THEME.crimson,
      start: beatFrames.concl_3,
    },
    {
      num: "尺規 03",
      name: "人均支出",
      reveal: "精銳防衛成本",
      examples: "以色列 $5,108・挪威 $3,040・新加坡 $2,980",
      sub: "衡量高所得或高風險小國的人均安全代價",
      color: THEME.cyan,
      start: beatFrames.concl_4,
    },
  ];

  const showQuestions = frame >= beatFrames.concl_5;
  const qSpring = spring({
    frame: Math.max(0, frame - beatFrames.concl_5),
    fps,
    config: { damping: 18, stiffness: 125 },
  });

  const questions = [
    { q: "01｜它佔了多少 GDP？", note: "看清經濟負擔，而非只看名目數字" },
    { q: "02｜平均分攤到每個人頭上是多少？", note: "還原人口基數與國民真實成本" },
    { q: "03｜安全架構靠自己，還是靠盟友？", note: "理解同盟體系與 21 個無軍隊國家的邏輯" },
  ];

  return (
    <AbsoluteFill>
      <StudioBackdrop accent={THEME.orange} />
      <SceneHeader
        eyebrow="三把尺整合框架｜如何正確解讀全球軍費地圖"
        title="把三把尺疊在一起看，才真正讀懂世界局勢"
        badgeText="結論與觀察架構"
        badgeColor={THEME.orange}
      />

      {/* 3-Column Synthesis Matrix */}
      <div
        style={{
          position: "absolute",
          top: 196,
          left: LAYOUT.padX,
          right: LAYOUT.padX,
          display: "grid",
          gridTemplateColumns: "1fr 1fr 1fr",
          gap: 24,
        }}
      >
        {rulers.map((r, idx) => {
          const vis = frame >= r.start;
          const p = spring({
            frame: Math.max(0, frame - r.start),
            fps,
            config: { damping: 18, stiffness: 135 },
          });
          return (
            <div
              key={idx}
              style={{
                backgroundColor: THEME.surface,
                border: `1.5px solid ${vis ? `${r.color}75` : THEME.border}`,
                borderTop: `4px solid ${r.color}`,
                borderRadius: 14,
                padding: "26px 28px",
                opacity: vis ? interpolate(p, [0, 1], [0.15, 1]) : 0.16,
                transform: `translateY(${vis ? interpolate(p, [0, 1], [20, 0]) : 16}px)`,
              }}
            >
              <div style={{ fontFamily: FONT_MONO, fontSize: 15, fontWeight: 700, color: r.color }}>
                {r.num}｜{r.name}
              </div>
              <div style={{ fontFamily: FONT_SANS, fontSize: 34, fontWeight: 800, color: THEME.textPrimary, marginTop: 10 }}>
                看見「{r.reveal}」
              </div>
              <div
                style={{
                  fontFamily: FONT_MONO,
                  fontSize: 16,
                  fontWeight: 700,
                  color: r.color,
                  marginTop: 14,
                  padding: "8px 12px",
                  borderRadius: 6,
                  backgroundColor: `${r.color}15`,
                }}
              >
                {r.examples}
              </div>
              <div style={{ fontFamily: FONT_SANS, fontSize: 16, color: THEME.textSecondary, marginTop: 14, lineHeight: 1.45 }}>
                {r.sub}
              </div>
            </div>
          );
        })}
      </div>

      {/* Bottom 3-Question Geopolitical Checklist */}
      <div
        style={{
          position: "absolute",
          top: 534,
          left: LAYOUT.padX,
          right: LAYOUT.padX,
          backgroundColor: THEME.surface,
          border: `1.5px solid ${showQuestions ? THEME.blueBorder : THEME.border}`,
          borderRadius: 14,
          padding: "24px 30px",
          opacity: showQuestions ? qSpring : 0.14,
          transform: `translateY(${showQuestions ? interpolate(qSpring, [0, 1], [20, 0]) : 20}px)`,
        }}
      >
        <div style={{ fontFamily: FONT_SANS, fontSize: 22, fontWeight: 800, color: THEME.textPrimary, marginBottom: 16 }}>
          下次看到「某國軍費創歷史新高」新聞時，先問自己三個問題：
        </div>
        <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr 1fr", gap: 20 }}>
          {questions.map((item, i) => (
            <div
              key={i}
              style={{
                backgroundColor: THEME.bgElevated,
                border: `1px solid ${THEME.borderLight}`,
                borderRadius: 10,
                padding: "16px 20px",
              }}
            >
              <div style={{ fontFamily: FONT_SANS, fontSize: 20, fontWeight: 800, color: THEME.textPrimary }}>
                {item.q}
              </div>
              <div style={{ fontFamily: FONT_SANS, fontSize: 15, color: THEME.textSecondary, marginTop: 6 }}>
                {item.note}
              </div>
            </div>
          ))}
        </div>

        {/* Source Attribution Line */}
        <div
          style={{
            marginTop: 20,
            paddingTop: 14,
            borderTop: `1px solid ${THEME.border}`,
            display: "flex",
            justifyContent: "space-between",
            fontFamily: FONT_MONO,
            fontSize: 13,
            color: THEME.textMuted,
          }}
        >
          <span>資料來源：SIPRI Military Expenditure Database (2026-04) ・ Visual Capitalist (2026-12-07)</span>
          <span>補充來源：POGO (FY2025) ・ Cornell University Research</span>
        </div>
      </div>
    </AbsoluteFill>
  );
};
