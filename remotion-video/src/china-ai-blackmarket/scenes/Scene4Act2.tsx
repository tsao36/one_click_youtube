import React from "react";
import { AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { AiBrollPlate, NewsEvidenceFrame, SceneHeader, TacticalBackdrop } from "../components/SharedHud";
import { ScaleBottleneckViz } from "../components/ScaleBottleneckViz";
import { FONT_MONO, FONT_SANS, LAYOUT, THEME } from "../theme";

interface BeatWindow {
  localStart: number;
  localEnd: number;
  clusterSplit?: number;
  gapYearsSplit?: number;
}

export const Scene4Act2: React.FC<{ beats: Record<string, BeatWindow> }> = ({ beats }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const b2 = beats.act2_2?.localStart ?? 288;
  const b3 = beats.act2_3?.localStart ?? 461;
  const b4 = beats.act2_4?.localStart ?? 685;
  const b5 = beats.act2_5?.localStart ?? 812;
  const b6 = beats.act2_6?.localStart ?? 1382;
  const b7 = beats.act2_7?.localStart ?? 1773;
  const b7Gap = beats.act2_7?.gapYearsSplit ?? 1913;

  const phase =
    frame >= b7
      ? 5
      : frame >= b6
        ? 4
        : frame >= b5
          ? 3
          : frame >= b2
            ? 2
            : 1;

  const activeFlaw = frame >= b4 ? 3 : frame >= b3 ? 2 : 1;

  const headerMap = {
    1: {
      eyebrow: "03 // 國產晶片實測真相",
      title: "買不到也租不到，為何還是不用國產晶片？",
      badge: "四大殘酷理由",
      color: THEME.orange,
    },
    2: {
      eyebrow: "03 // 創業者實測硬傷 (1–3)",
      title:
        activeFlaw === 1
          ? "理由一：前期較便宜，但國產晶片經常出故障"
          : activeFlaw === 2
            ? "理由二：軟體生態極不成熟，運行是工程惡夢"
            : "理由三：性能較好的國產晶片，根本產能不足",
      badge: `硬傷 0${activeFlaw} / 04`,
      color: THEME.crimson,
    },
    3: {
      eyebrow: "03 // 最致命的物理瓶頸 (理由四)",
      title: "10 塊晶片 ≠ 10 萬塊晶片：大規模集群通信鴻溝",
      badge: "硬傷 04 // 集群通信",
      color: THEME.crimson,
    },
    4: {
      eyebrow: "03 // 業界求生折衷方案",
      title: "英偉達負責「讀取與理解」，國產晶片「生成答案」",
      badge: "異構算力分拆",
      color: THEME.cyan,
    },
    5: {
      eyebrow: "03 // 技術與製造時間差",
      title: frame >= b7Gap ? "追趕性能需 3–5 年，底層製造恐需一二十年" : "DeepSeek 雖推支援華為軟體，鴻溝仍巨大",
      badge: "3–5 年 VS 10–20 年",
      color: THEME.amber,
    },
  }[phase]!;

  const gapAnim = spring({
    frame: Math.max(0, frame - b7 - 16),
    fps,
    config: { damping: 20, stiffness: 90 },
  });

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
        {/* PHASE 1: Huawei / Domestic Chip News + 4 Reasons Intro */}
        {phase === 1 && (
          <div style={{ display: "grid", gridTemplateColumns: "1.22fr 1fr", gap: 30, height: "100%" }}>
            <NewsEvidenceFrame
              clipRel="china-ai-blackmarket/clips/news_huawei_ascend.mp4"
              sourceLabel="資料畫面：財經新聞解析"
              caption="實測對比顯示，國產替代晶片與高階算力仍存在結構性代差"
              accent={THEME.orange}
              durationFrames={410}
            />

            <div
              style={{
                backgroundColor: THEME.surface,
                border: `4px solid ${THEME.orange}`,
                borderRadius: 22,
                padding: "42px 40px",
                display: "flex",
                flexDirection: "column",
                justifyContent: "space-between",
              }}
            >
              <div style={{ fontFamily: FONT_MONO, fontSize: 34, fontWeight: 900, color: THEME.orange }}>
                FIELD TEST // 實測結論
              </div>
              <div style={{ fontFamily: FONT_SANS, fontSize: 68, fontWeight: 900, color: THEME.textPrimary, lineHeight: 1.16 }}>
                4 個殘酷理由
                <br />
                逼退 AI 創業者
              </div>
              <div style={{ fontFamily: FONT_SANS, fontSize: 36, fontWeight: 800, color: THEME.amber }}>
                不是不愛用國貨，是用不起試錯代價
              </div>
            </div>
          </div>
        )}

        {/* PHASE 2: First 3 Concrete Reasons (3 large stacked high-contrast cards) */}
        {phase === 2 && (
          <div style={{ display: "grid", gridTemplateColumns: "1.28fr 1fr", gap: 30, height: "100%" }}>
            <div style={{ display: "flex", flexDirection: "column", justifyContent: "space-between", gap: 20 }}>
              {[
                {
                  num: "01",
                  title: "晶片經常出故障",
                  desc: "前期採購雖較便宜，穩定性低拖垮訓練進度",
                  idx: 1,
                },
                {
                  num: "02",
                  title: "軟體生態極度不成熟",
                  desc: "讓現有 AI 軟體順利運行是一場工程惡夢",
                  idx: 2,
                },
                {
                  num: "03",
                  title: "較好晶片產能不足",
                  desc: "表現較佳的國產高階晶片根本交不出貨",
                  idx: 3,
                },
              ].map((item) => {
                const isActive = activeFlaw === item.idx;
                const isSeen = activeFlaw >= item.idx;
                return (
                  <div
                    key={item.num}
                    style={{
                      flex: 1,
                      backgroundColor: isActive ? THEME.crimsonSoft : THEME.surface,
                      border: `4px solid ${isActive ? THEME.crimson : isSeen ? THEME.orangeBorder : THEME.border}`,
                      borderLeft: `12px solid ${isActive ? THEME.amber : THEME.crimson}`,
                      borderRadius: 18,
                      padding: "20px 32px",
                      display: "flex",
                      flexDirection: "column",
                      justifyContent: "center",
                      opacity: isSeen ? 1 : 0.35,
                    }}
                  >
                    <div style={{ display: "flex", alignItems: "baseline", gap: 18 }}>
                      <span style={{ fontFamily: FONT_MONO, fontSize: 44, fontWeight: 900, color: THEME.amber }}>
                        {item.num}
                      </span>
                      <span style={{ fontFamily: FONT_SANS, fontSize: 48, fontWeight: 900, color: THEME.textPrimary }}>
                        {item.title}
                      </span>
                    </div>
                    <div style={{ fontFamily: FONT_SANS, fontSize: 34, fontWeight: 700, color: THEME.textSecondary, marginTop: 6 }}>
                      {item.desc}
                    </div>
                  </div>
                );
              })}
            </div>

            <AiBrollPlate
              imgRel="china-ai-blackmarket/broll/broll_05_silicon_bottleneck.png"
              tag="硬體故障與產能困局"
              accent={THEME.crimson}
              localFrame={frame - b2}
              spanFrames={Math.max(200, b5 - b2)}
            />
          </div>
        )}

        {/* PHASE 3: 10 vs 100,000 Cluster Scaling Bottleneck Topology */}
        {phase === 3 && (
          <ScaleBottleneckViz mode="scaling" />
        )}

        {/* PHASE 4: Hybrid Inference Compromise + Engineer B-roll */}
        {phase === 4 && (
          <div style={{ display: "grid", gridTemplateColumns: "1.35fr 1fr", gap: 28, height: "100%" }}>
            <ScaleBottleneckViz mode="hybrid" />

            <AiBrollPlate
              imgRel="china-ai-blackmarket/broll/broll_03_cluster_engineer.png"
              tag="工程師調試混合分拆架構"
              accent={THEME.cyan}
              localFrame={frame - b6}
              spanFrames={Math.max(180, b7 - b6)}
            />
          </div>
        )}

        {/* PHASE 5: 3-5 Years vs 10-20 Years Bottleneck Gap Bars */}
        {phase === 5 && (
          <div style={{ display: "flex", flexDirection: "column", justifyContent: "space-between", gap: 26, height: "100%" }}>
            <div
              style={{
                backgroundColor: THEME.surface,
                border: `4px solid ${THEME.cyan}`,
                borderRadius: 20,
                padding: "26px 38px",
                display: "flex",
                justifyContent: "space-between",
                alignItems: "center",
              }}
            >
              <span style={{ fontFamily: FONT_SANS, fontSize: 44, fontWeight: 900, color: THEME.textPrimary }}>
                即便 DeepSeek 近期推出支援華為晶片的軟體...
              </span>
              <span style={{ fontFamily: FONT_MONO, fontSize: 36, fontWeight: 900, color: THEME.amber }}>
                業界普遍評估現實落差 ▼
              </span>
            </div>

            <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 32, flex: 1 }}>
              <div
                style={{
                  backgroundColor: THEME.surface,
                  border: `4px solid ${THEME.amber}`,
                  borderRadius: 22,
                  padding: "36px 40px",
                  display: "flex",
                  flexDirection: "column",
                  justifyContent: "space-between",
                }}
              >
                <div style={{ fontFamily: FONT_MONO, fontSize: 34, fontWeight: 900, color: THEME.amber }}>
                  PERFORMANCE CATCH-UP // 算力性能追趕
                </div>
                <div style={{ fontFamily: FONT_MONO, fontSize: 108, fontWeight: 900, color: THEME.amber, lineHeight: 1 }}>
                  3 – 5 年
                </div>
                <div style={{ height: 32, backgroundColor: "rgba(250,204,21,0.16)", borderRadius: 12, overflow: "hidden" }}>
                  <div
                    style={{
                      width: `${interpolate(gapAnim, [0, 1], [6, 30])}%`,
                      height: "100%",
                      backgroundColor: THEME.amber,
                      borderRadius: 12,
                    }}
                  />
                </div>
                <div style={{ fontFamily: FONT_SANS, fontSize: 38, fontWeight: 800, color: THEME.textPrimary }}>
                  僅能追上英偉達「目前」的水平
                </div>
              </div>

              <div
                style={{
                  backgroundColor: THEME.crimsonSoft,
                  border: `5px solid ${THEME.crimson}`,
                  borderRadius: 22,
                  padding: "36px 40px",
                  display: "flex",
                  flexDirection: "column",
                  justifyContent: "space-between",
                }}
              >
                <div style={{ fontFamily: FONT_MONO, fontSize: 34, fontWeight: 900, color: THEME.crimson }}>
                  FABRICATION BOTTLENECK // 底層製造瓶頸
                </div>
                <div style={{ fontFamily: FONT_MONO, fontSize: 108, fontWeight: 900, color: "#FFFFFF", lineHeight: 1 }}>
                  10 – 20 年
                </div>
                <div style={{ height: 32, backgroundColor: "rgba(239,68,68,0.22)", borderRadius: 12, overflow: "hidden" }}>
                  <div
                    style={{
                      width: `${interpolate(gapAnim, [0, 1], [10, 100])}%`,
                      height: "100%",
                      backgroundColor: THEME.crimson,
                      borderRadius: 12,
                    }}
                  />
                </div>
                <div style={{ fontFamily: FONT_SANS, fontSize: 38, fontWeight: 800, color: "#FCA5A5" }}>
                  才可能徹底解開先進製程封鎖
                </div>
              </div>
            </div>
          </div>
        )}
      </div>
    </AbsoluteFill>
  );
};
