import React from "react";
import { AbsoluteFill, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { AiBrollPlate, NewsEvidenceFrame, SceneHeader, TacticalBackdrop } from "../components/SharedHud";
import { FONT_MONO, FONT_SANS, LAYOUT, THEME } from "../theme";

interface BeatWindow {
  localStart: number;
  localEnd: number;
  collideSplit?: number;
}

export const Scene4Act2: React.FC<{ beats: Record<string, BeatWindow> }> = ({ beats }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const b2 = beats.act2_2?.localStart ?? 296;
  const b3 = beats.act2_3?.localStart ?? 558;
  const b3b = beats.act2_3?.collideSplit ?? (b3 + 135);
  const b4 = beats.act2_4?.localStart ?? 1166;
  const b5 = beats.act2_5?.localStart ?? 1640;

  const phase =
    frame >= b5 ? 5 : frame >= b4 ? 4 : frame >= b3b ? 3 : frame >= b3 ? 2 : 1;

  const headerMap = {
    1: {
      eyebrow: "03 // 政治人物最精準的本能",
      title: "趨吉避凶：盧秀燕沒有十足把握，絕不賭身家",
      badge: "RISK AVERSION",
      color: THEME.orange,
    },
    2: {
      eyebrow: "03 // 盧秀燕的戰功破口",
      title: "2026 台中交棒失敗，重創戰功與氣勢",
      badge: "失去本命護城河",
      color: THEME.orange,
    },
    3: {
      eyebrow: "03 // 恐懼正面對撞",
      title: "若與鄭麗文初選血流成河，恐賠掉十年聲望",
      badge: "不敢承擔風險",
      color: THEME.crimson,
    },
    4: {
      eyebrow: "03 // 蔣萬安的 2026 台北硬仗",
      title: "78 萬票、53.7% 驚險連任，已嚇出一身冷汗",
      badge: "苦戰創傷未癒",
      color: THEME.amber,
    },
    5: {
      eyebrow: "03 // 落跑魔咒與世代算盤",
      title: "承諾做好做滿：2032 是安全牌，2028 當砲灰",
      badge: "2032 安全牌",
      color: THEME.cyan,
    },
  }[phase]!;

  const barAnim = spring({
    frame: Math.max(0, frame - b4 - 12),
    fps,
    config: { damping: 20, stiffness: 110 },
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
        {/* PHASE 1: CTS Cheng-Lu Meeting Footage + Lu's Risk-Averse Instinct */}
        {phase === 1 && (
          <div style={{ display: "grid", gridTemplateColumns: "1.18fr 1fr", gap: 30, height: "100%" }}>
            <NewsEvidenceFrame
              clipRel="hou-2028/clips/news_cts_zheng_lu.mp4"
              sourceLabel="資料畫面：華視新聞 CH52 (2026-12-16)"
              caption="鄭麗文直奔台中會見盧秀燕，表面團結背後暗潮洶湧"
              accent={THEME.orange}
              durationFrames={255}
            />

            <div style={{ display: "flex", flexDirection: "column", justifyContent: "space-between", gap: 22 }}>
              <div
                style={{
                  flex: 1,
                  backgroundColor: THEME.surface,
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
                  政治本能法則
                </div>
                <div style={{ fontFamily: FONT_SANS, fontSize: 64, fontWeight: 900, color: THEME.textPrimary, marginTop: 10 }}>
                  趨吉避凶
                </div>
                <div style={{ fontFamily: FONT_SANS, fontSize: 36, color: THEME.textSecondary, marginTop: 10 }}>
                  沒有十足把握，絕不輕易押上全部身家
                </div>
              </div>

              <div
                style={{
                  flex: 0.9,
                  backgroundColor: frame >= b2 ? THEME.orangeSoft : THEME.surface,
                  border: `3px solid ${THEME.amber}`,
                  borderRadius: 20,
                  padding: "28px 36px",
                  display: "flex",
                  flexDirection: "column",
                  justifyContent: "center",
                }}
              >
                <div style={{ fontFamily: FONT_SANS, fontSize: 46, fontWeight: 900, color: THEME.amber }}>
                  盧秀燕人設：穩健 × 母性光環
                </div>
                <div style={{ fontFamily: FONT_SANS, fontSize: 36, color: THEME.textPrimary, marginTop: 10 }}>
                  一旦勝算動搖，第一反應就是收手觀望
                </div>
              </div>
            </div>
          </div>
        )}

        {/* PHASE 2: Taichung Failure Impact */}
        {phase === 2 && (
          <div style={{ display: "grid", gridTemplateColumns: "1.18fr 1fr", gap: 30, height: "100%" }}>
            <NewsEvidenceFrame
              clipRel="hou-2028/clips/news_cna_taichung_flip.mp4"
              sourceLabel="資料畫面：中央社 CNA (2026-11-28)"
              caption="2026 台中市長交棒失利，重創盧秀燕戰功與黨內氣勢"
              accent={THEME.orange}
              durationFrames={250}
            />

            <div style={{ display: "flex", flexDirection: "column", justifyContent: "center", gap: 26 }}>
              <div
                style={{
                  backgroundColor: THEME.crimsonSoft,
                  border: `4px solid ${THEME.crimson}`,
                  borderRadius: 20,
                  padding: "40px 40px",
                }}
              >
                <div style={{ fontFamily: FONT_MONO, fontSize: 34, fontWeight: 900, color: THEME.crimson }}>
                  GUARD BROKEN // 護城河失守
                </div>
                <div style={{ fontFamily: FONT_SANS, fontSize: 64, fontWeight: 900, color: THEME.textPrimary, marginTop: 14 }}>
                  戰功與氣勢遭重創
                </div>
                <div style={{ fontFamily: FONT_SANS, fontSize: 38, color: THEME.textSecondary, marginTop: 14, lineHeight: 1.4 }}>
                  連本命區都無法順利交棒，挑戰全國大選的正當性瞬間大打折扣。
                </div>
              </div>
            </div>
          </div>
        )}

        {/* PHASE 3: Lu vs Cheng Collision Risk */}
        {phase === 3 && (
          <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 32, height: "100%", alignItems: "center" }}>
            <div
              style={{
                height: "100%",
                backgroundColor: THEME.surface,
                border: `4px solid ${THEME.orange}`,
                borderTop: `10px solid ${THEME.orange}`,
                borderRadius: 22,
                padding: "44px 40px",
                display: "flex",
                flexDirection: "column",
                justifyContent: "space-between",
              }}
            >
              <div style={{ fontFamily: FONT_MONO, fontSize: 34, fontWeight: 900, color: THEME.orange }}>
                衝突代價 01 // 黨機器對撞
              </div>
              <div style={{ fontFamily: FONT_SANS, fontSize: 64, fontWeight: 900, color: THEME.textPrimary, lineHeight: 1.15 }}>
                與鄭麗文正面對撞
                <br />
                初選必血流成河
              </div>
              <div style={{ fontFamily: FONT_SANS, fontSize: 38, color: THEME.textSecondary, lineHeight: 1.4 }}>
                手握黨權的鄭麗文絕不退讓，硬搶提名只會把初選打成全面內戰。
              </div>
            </div>

            <div
              style={{
                height: "100%",
                backgroundColor: THEME.crimsonSoft,
                border: `4px solid ${THEME.crimson}`,
                borderTop: `10px solid ${THEME.crimson}`,
                borderRadius: 22,
                padding: "44px 40px",
                display: "flex",
                flexDirection: "column",
                justifyContent: "space-between",
              }}
            >
              <div style={{ fontFamily: FONT_MONO, fontSize: 34, fontWeight: 900, color: THEME.crimson }}>
                衝突代價 02 // 風險核算
              </div>
              <div style={{ fontFamily: FONT_SANS, fontSize: 64, fontWeight: 900, color: THEME.amber, lineHeight: 1.15 }}>
                贏不了大選＋
                <br />
                賠光十年政治聲望
              </div>
              <div style={{ fontFamily: FONT_SANS, fontSize: 38, color: THEME.textPrimary, lineHeight: 1.4 }}>
                算盤打得精的盧秀燕，根本不敢貿然承擔這種毀滅性風險。
              </div>
            </div>
          </div>
        )}

        {/* PHASE 4: Chiang Wan-an TVBS Clip + Official CEC 781,665 vs 664,586 Scoreboard */}
        {phase === 4 && (
          <div style={{ display: "grid", gridTemplateColumns: "1.12fr 1fr", gap: 30, height: "100%" }}>
            <NewsEvidenceFrame
              clipRel="hou-2028/clips/news_tvbs_chiang_win.mp4"
              sourceLabel="資料畫面：TVBS 新聞 (2026-11-28)"
              caption="2026 台北苦戰：蔣萬安雨夜驚險連任"
              accent={THEME.amber}
              durationFrames={265}
            />

            <div
              style={{
                backgroundColor: THEME.surfaceDark,
                border: `4px solid ${THEME.amber}`,
                borderRadius: 20,
                padding: "36px 38px",
                display: "flex",
                flexDirection: "column",
                justifyContent: "space-between",
              }}
            >
              <div style={{ fontFamily: FONT_MONO, fontSize: 34, fontWeight: 900, color: THEME.amber }}>
                2026 台北市長選舉實績（中選會）
              </div>

              <div>
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "baseline" }}>
                  <span style={{ fontFamily: FONT_SANS, fontSize: 44, fontWeight: 900, color: THEME.blue }}>
                    蔣萬安
                  </span>
                  <span style={{ fontFamily: FONT_MONO, fontSize: 72, fontWeight: 900, color: THEME.textPrimary }}>
                    53.74%
                  </span>
                </div>
                <div style={{ fontFamily: FONT_MONO, fontSize: 36, color: THEME.textSecondary, marginBottom: 12 }}>
                  781,665 票（險勝連任）
                </div>
                <div style={{ height: 28, borderRadius: 99, backgroundColor: "rgba(255,255,255,0.08)", overflow: "hidden" }}>
                  <div style={{ width: `${53.74 * barAnim}%`, height: "100%", backgroundColor: THEME.blue, borderRadius: 99 }} />
                </div>
              </div>

              <div>
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "baseline" }}>
                  <span style={{ fontFamily: FONT_SANS, fontSize: 44, fontWeight: 900, color: THEME.emerald }}>
                    沈伯洋
                  </span>
                  <span style={{ fontFamily: FONT_MONO, fontSize: 72, fontWeight: 900, color: THEME.emerald }}>
                    45.69%
                  </span>
                </div>
                <div style={{ fontFamily: FONT_MONO, fontSize: 36, color: THEME.textSecondary, marginBottom: 12 }}>
                  664,586 票（一路緊咬）
                </div>
                <div style={{ height: 28, borderRadius: 99, backgroundColor: "rgba(255,255,255,0.08)", overflow: "hidden" }}>
                  <div style={{ width: `${45.69 * barAnim}%`, height: "100%", backgroundColor: THEME.emerald, borderRadius: 99 }} />
                </div>
              </div>

              <div style={{ fontFamily: FONT_SANS, fontSize: 38, fontWeight: 900, color: THEME.amber }}>
                選戰極為慘烈 → 蔣萬安已被嚇出冷汗
              </div>
            </div>
          </div>
        )}

        {/* PHASE 5: Runaway Curse & 2032 Safe Play */}
        {phase === 5 && (
          <div style={{ display: "grid", gridTemplateColumns: "1.08fr 1fr", gap: 30, height: "100%" }}>
            <AiBrollPlate
              imgRel="hou-2028/broll/broll_04_taipei_campaign_aftermath.png"
              tag="台北苦戰餘波 // 落跑魔咒"
              caption="已公開承諾第二任做好做滿，背負落跑標籤代價過高"
              accent={THEME.cyan}
              localFrame={frame - b5}
              spanFrames={Math.max(120, 440)}
            />

            <div style={{ display: "flex", flexDirection: "column", justifyContent: "space-between", gap: 24 }}>
              <div
                style={{
                  flex: 1,
                  backgroundColor: THEME.crimsonSoft,
                  border: `4px solid ${THEME.crimson}`,
                  borderRadius: 20,
                  padding: "32px 36px",
                  display: "flex",
                  flexDirection: "column",
                  justifyContent: "center",
                }}
              >
                <div style={{ fontFamily: FONT_MONO, fontSize: 82, fontWeight: 900, color: THEME.crimson, lineHeight: 1 }}>
                  2028 衝出去
                </div>
                <div style={{ fontFamily: FONT_SANS, fontSize: 48, fontWeight: 900, color: THEME.textPrimary, marginTop: 14 }}>
                  背負落跑魔咒 ＝ 當砲灰
                </div>
              </div>

              <div
                style={{
                  flex: 1,
                  backgroundColor: THEME.cyanSoft,
                  border: `4px solid ${THEME.cyan}`,
                  borderRadius: 20,
                  padding: "32px 36px",
                  display: "flex",
                  flexDirection: "column",
                  justifyContent: "center",
                }}
              >
                <div style={{ fontFamily: FONT_MONO, fontSize: 82, fontWeight: 900, color: THEME.cyan, lineHeight: 1 }}>
                  2032 安全牌
                </div>
                <div style={{ fontFamily: FONT_SANS, fontSize: 48, fontWeight: 900, color: THEME.textPrimary, marginTop: 14 }}>
                  做好做滿兩任 ・ 穩健接班
                </div>
              </div>
            </div>
          </div>
        )}
      </div>
    </AbsoluteFill>
  );
};
