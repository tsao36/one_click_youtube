import React from "react";
import { AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { AiBrollPlate, NewsEvidenceFrame, SceneHeader, TacticalBackdrop } from "../components/SharedHud";
import { FONT_DISPLAY, FONT_MONO, FONT_SANS, LAYOUT, THEME } from "../theme";

interface BeatWindow {
  localStart: number;
  localEnd: number;
}

export const Scene6Conclusion: React.FC<{ beats: Record<string, BeatWindow> }> = ({ beats }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const b2 = beats.concl_2?.localStart ?? 277;
  const b3 = beats.concl_3?.localStart ?? 603;
  const b4 = beats.concl_4?.localStart ?? 879;
  const b5 = beats.concl_5?.localStart ?? 1149;

  const phase = frame >= b5 ? 5 : frame >= b4 ? 4 : frame >= b3 ? 3 : frame >= b2 ? 2 : 1;

  const headerMap = {
    1: {
      eyebrow: "05 // 每個台灣人的切身利害",
      title: "這件事跟你我有關的三件大事：荷包、屋頂、全家性命",
      badge: "切身三大衝擊",
      color: THEME.orange,
    },
    2: {
      eyebrow: "05 // 明確違法罰則警告",
      title: "依《電信管理法》第 66 條：最高重罰 20 萬元且可按次連罰",
      badge: "法定最高罰 NT$200,000",
      color: THEME.crimson,
    },
    3: {
      eyebrow: "05 // 得失帳算給你看",
      title: "區區一萬六誘餌 vs 二十萬罰單＋引導飛彈的屋頂燈塔",
      badge: "RISK–REWARD IMBALANCE",
      color: THEME.crimson,
    },
    4: {
      eyebrow: "05 // 全民立刻檢查與檢舉行動",
      title: "別信「純商業挖礦」話術：立即巡檢頂樓天台並檢舉不明天線",
      badge: "CITIZEN ACTION CHECKLIST",
      color: THEME.emerald,
    },
    5: {
      eyebrow: "05 // 結語",
      title: "現代戰爭的國安防線，就在你我頭頂上那片屋瓦",
      badge: "守住頭頂國安防線",
      color: THEME.crimson,
    },
  }[phase]!;

  return (
    <AbsoluteFill>
      <TacticalBackdrop accent={headerMap.color} />
      {phase !== 5 && (
        <SceneHeader
          eyebrow={headerMap.eyebrow}
          title={headerMap.title}
          badgeText={headerMap.badge}
          badgeColor={headerMap.color}
        />
      )}

      <div
        style={{
          position: "absolute",
          top: phase === 5 ? 0 : LAYOUT.stageTop,
          left: phase === 5 ? 0 : LAYOUT.padX,
          right: phase === 5 ? 0 : LAYOUT.padX,
          bottom: phase === 5 ? 0 : LAYOUT.stageBottom,
        }}
      >
        {/* PHASE 1: Three Stakes */}
        {phase === 1 && (
          <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr 1fr", gap: 26, height: "100%", alignItems: "center" }}>
            {[
              {
                num: "01",
                title: "你的荷包",
                metric: "罰款 20 萬",
                desc: "年賺一萬六千五看似補貼電費，實則觸犯《電信管理法》面臨最高二十萬元重罰。",
                color: THEME.orange,
              },
              {
                num: "02",
                title: "你的屋頂",
                metric: "駭客跳板",
                desc: "非法射頻設備直連家中網路，自家屋頂與路由器淪為境外軍工鏈據點。",
                color: THEME.amber,
              },
              {
                num: "03",
                title: "全家的性命",
                metric: "飛彈校準點",
                desc: "戰時親手替敵方導彈壓縮誤差，將自家公寓變成高價值精準打擊座標。",
                color: THEME.crimson,
              },
            ].map((c, i) => {
              const p = spring({ frame: Math.max(0, frame - i * 12), fps, config: { damping: 18, stiffness: 140 } });
              return (
                <div
                  key={i}
                  style={{
                    height: 500,
                    backgroundColor: THEME.surface,
                    border: `2px solid ${c.color}70`,
                    borderTop: `5px solid ${c.color}`,
                    borderRadius: 16,
                    padding: "36px 30px",
                    display: "flex",
                    flexDirection: "column",
                    justifyContent: "space-between",
                    opacity: p,
                    transform: `translateY(${interpolate(p, [0, 1], [20, 0])}px)`,
                  }}
                >
                  <div>
                    <div style={{ fontFamily: FONT_MONO, fontSize: 18, fontWeight: 900, color: c.color }}>STAKE {c.num}</div>
                    <div style={{ fontFamily: FONT_SANS, fontSize: 38, fontWeight: 900, color: THEME.textPrimary, marginTop: 10 }}>
                      {c.title}
                    </div>
                    <div style={{ fontFamily: FONT_MONO, fontSize: 36, fontWeight: 900, color: c.color, marginTop: 14 }}>
                      {c.metric}
                    </div>
                  </div>
                  <div style={{ fontFamily: FONT_SANS, fontSize: 19, color: THEME.textSecondary, lineHeight: 1.6 }}>
                    {c.desc}
                  </div>
                </div>
              );
            })}
          </div>
        )}

        {/* PHASE 2: Legal Authority Card */}
        {phase === 2 && (
          <div style={{ display: "grid", gridTemplateColumns: "1.2fr 1fr", gap: 28, height: "100%", alignItems: "center" }}>
            <div
              style={{
                height: 530,
                backgroundColor: THEME.surfaceDark,
                border: `2px solid ${THEME.crimson}`,
                borderRadius: 18,
                padding: "38px 36px",
                display: "flex",
                flexDirection: "column",
                justifyContent: "space-between",
              }}
            >
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                <span style={{ fontFamily: FONT_MONO, fontSize: 15, fontWeight: 800, color: THEME.crimson }}>
                  TAIWAN STATUTE // 台灣法條明文規範
                </span>
                <span
                  style={{
                    padding: "6px 14px",
                    borderRadius: 8,
                    backgroundColor: THEME.crimson,
                    color: "#FFFFFF",
                    fontFamily: FONT_SANS,
                    fontSize: 15,
                    fontWeight: 900,
                  }}
                >
                  違法罰鍰
                </span>
              </div>

              <div>
                <div style={{ fontFamily: FONT_SANS, fontSize: 34, fontWeight: 900, color: THEME.textPrimary }}>
                  《電信管理法》第 66 條第 1 項
                </div>
                <div style={{ fontFamily: FONT_SANS, fontSize: 20, color: THEME.textSecondary, marginTop: 14, lineHeight: 1.65 }}>
                  未經國家通訊傳播委員會（NCC）審驗合格即私自裝設電信管制射頻器材，依法處罰鍰並限期改正。
                </div>
              </div>

              <div
                style={{
                  backgroundColor: THEME.crimsonSoft,
                  border: `1.5px solid ${THEME.crimsonBorder}`,
                  borderRadius: 14,
                  padding: "22px 26px",
                  display: "flex",
                  justifyContent: "space-between",
                  alignItems: "center",
                }}
              >
                <div>
                  <div style={{ fontFamily: FONT_SANS, fontSize: 16, color: THEME.textSecondary }}>法定罰鍰區間</div>
                  <div style={{ fontFamily: FONT_MONO, fontSize: 40, fontWeight: 900, color: THEME.crimson, marginTop: 4 }}>
                    NT$ 1 萬 ～ 20 萬
                  </div>
                </div>
                <div style={{ textAlign: "right" }}>
                  <div style={{ fontFamily: FONT_SANS, fontSize: 22, fontWeight: 900, color: THEME.textPrimary }}>未限期改正</div>
                  <div style={{ fontFamily: FONT_SANS, fontSize: 22, fontWeight: 900, color: THEME.orange }}>得按次連續處罰</div>
                </div>
              </div>
            </div>

            <AiBrollPlate
              imgRel="taiwan-gnss/broll/broll_01_taiwan_rooftop.png"
              tag="管制對象 // 未審驗射頻基準站"
              caption="未經 NCC 審驗合格之 GNSS 基準站即屬違法管制射頻器材"
              accent={THEME.crimson}
              localFrame={frame - b2}
              spanFrames={Math.max(120, b3 - b2)}
              style={{ height: 530 }}
            />
          </div>
        )}

        {/* PHASE 3: Risk vs Reward Cost Comparison */}
        {phase === 3 && (
          <div style={{ display: "flex", flexDirection: "column", justifyContent: "space-between", height: "100%", gap: 26 }}>
            <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 30, flex: 1 }}>
              <div
                style={{
                  backgroundColor: THEME.surface,
                  border: `1.5px solid ${THEME.orangeBorder}`,
                  borderRadius: 16,
                  padding: "36px",
                  display: "flex",
                  flexDirection: "column",
                  justifyContent: "space-between",
                }}
              >
                <div style={{ fontFamily: FONT_MONO, fontSize: 15, fontWeight: 700, color: THEME.orange }}>ADVERTISEMENT BAIT // 誘餌報酬</div>
                <div>
                  <div style={{ fontFamily: FONT_MONO, fontSize: 72, fontWeight: 900, color: THEME.orange }}>+ NT$16,500</div>
                  <div style={{ fontFamily: FONT_SANS, fontSize: 24, fontWeight: 700, color: THEME.textPrimary, marginTop: 8 }}>
                    每年區區一萬六千多元廣告誘餌
                  </div>
                </div>
                <div style={{ height: 22, borderRadius: 99, backgroundColor: "rgba(255,255,255,0.06)", overflow: "hidden" }}>
                  <div style={{ width: "8.25%", height: "100%", backgroundColor: THEME.orange, borderRadius: 99 }} />
                </div>
              </div>

              <div
                style={{
                  backgroundColor: THEME.crimsonSoft,
                  border: `2px solid ${THEME.crimson}`,
                  borderRadius: 16,
                  padding: "36px",
                  display: "flex",
                  flexDirection: "column",
                  justifyContent: "space-between",
                }}
              >
                <div style={{ fontFamily: FONT_MONO, fontSize: 15, fontWeight: 700, color: THEME.crimson }}>ACTUAL COST // 慘痛代價</div>
                <div>
                  <div style={{ fontFamily: FONT_MONO, fontSize: 72, fontWeight: 900, color: THEME.crimson }}>- NT$200,000+</div>
                  <div style={{ fontFamily: FONT_SANS, fontSize: 24, fontWeight: 800, color: THEME.textPrimary, marginTop: 8 }}>
                    20 萬連罰罰單 ＋ 自家屋頂變飛彈燈塔
                  </div>
                </div>
                <div style={{ height: 22, borderRadius: 99, backgroundColor: "rgba(255,255,255,0.06)", overflow: "hidden" }}>
                  <div style={{ width: "100%", height: "100%", backgroundColor: THEME.crimson, borderRadius: 99 }} />
                </div>
              </div>
            </div>

            <div
              style={{
                backgroundColor: THEME.surfaceDark,
                borderLeft: `6px solid ${THEME.crimson}`,
                borderRadius: 12,
                padding: "22px 30px",
                fontFamily: FONT_SANS,
                fontSize: 24,
                fontWeight: 800,
                color: THEME.textPrimary,
              }}
            >
              賠了十二倍罰金還賠上身家安全——世上沒有比這更虧本的「被動收入」
            </div>
          </div>
        )}

        {/* PHASE 4: Citizen Inspection Checklist + MGW200 ID */}
        {phase === 4 && (
          <div style={{ display: "grid", gridTemplateColumns: "1.15fr 1fr", gap: 28, height: "100%" }}>
            <NewsEvidenceFrame
              clipRel="taiwan-gnss/clips/news_mgw200_dish.mp4"
              sourceLabel="特徵辨識實物 // 三立新聞LIVE (2026-12-14)"
              caption="外觀特徵：白色小圓盤／蘑菇頭室外天線 ＋ 銀色小型連網主機"
              accent={THEME.emerald}
              durationFrames={112}
            />

            <div style={{ display: "flex", flexDirection: "column", justifyContent: "space-between", gap: 16 }}>
              {[
                {
                  step: "ACTION 01",
                  title: "拒信「純商業挖礦」溫吞話術",
                  desc: "凡以現金或加密貨幣誘募架設屋頂天線、要求連家用寬頻者，皆應高度警戒。",
                  color: THEME.orange,
                },
                {
                  step: "ACTION 02",
                  title: "立刻巡檢自家頂樓與社區天台",
                  desc: "檢查水塔旁、女兒牆是否出現不明白色圓盤天線與拉入屋內的同軸電纜。",
                  color: THEME.cyan,
                },
                {
                  step: "ACTION 03",
                  title: "發現不明天線馬上通報檢舉",
                  desc: "立即通知管委會並向 NCC（國家通訊傳播委員會）或國安／警政單位檢舉查處。",
                  color: THEME.emerald,
                },
              ].map((s, idx) => {
                const p = spring({
                  frame: Math.max(0, frame - b4 - idx * 12),
                  fps,
                  config: { damping: 18, stiffness: 140 },
                });
                return (
                  <div
                    key={idx}
                    style={{
                      flex: 1,
                      backgroundColor: THEME.surface,
                      border: `1.5px solid ${s.color}66`,
                      borderLeft: `5px solid ${s.color}`,
                      borderRadius: 14,
                      padding: "20px 24px",
                      display: "flex",
                      flexDirection: "column",
                      justifyContent: "center",
                      opacity: p,
                      transform: `translateX(${interpolate(p, [0, 1], [18, 0])}px)`,
                    }}
                  >
                    <div style={{ fontFamily: FONT_MONO, fontSize: 13, fontWeight: 800, color: s.color }}>{s.step}</div>
                    <div style={{ fontFamily: FONT_SANS, fontSize: 23, fontWeight: 800, color: THEME.textPrimary, marginTop: 4 }}>
                      {s.title}
                    </div>
                    <div style={{ fontFamily: FONT_SANS, fontSize: 16, color: THEME.textSecondary, marginTop: 6, lineHeight: 1.5 }}>
                      {s.desc}
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        )}

        {/* PHASE 5: Final Cinematic Rooftop Skyline + Thesis Banner */}
        {phase === 5 && (
          <AbsoluteFill>
            <AiBrollPlate
              imgRel="taiwan-gnss/broll/broll_05_coastal_beach_dusk.png"
              tag="END BRIEFING"
              accent={THEME.crimson}
              zoomDir="out"
              localFrame={frame - b5}
              spanFrames={240}
              style={{ position: "absolute", inset: 0, borderRadius: 0, border: "none" }}
            />
            <div
              style={{
                position: "absolute",
                inset: 0,
                background:
                  "radial-gradient(ellipse 80% 70% at 50% 45%, rgba(7,10,15,0.58) 0%, rgba(7,10,15,0.92) 100%)",
              }}
            />
            <div
              style={{
                position: "absolute",
                inset: 0,
                display: "flex",
                flexDirection: "column",
                alignItems: "center",
                justifyContent: "center",
                padding: "0 140px",
                textAlign: "center",
              }}
            >
              <div
                style={{
                  padding: "8px 20px",
                  borderRadius: 999,
                  backgroundColor: THEME.crimsonSoft,
                  border: `1.5px solid ${THEME.crimson}`,
                  fontFamily: FONT_MONO,
                  fontSize: 15,
                  fontWeight: 800,
                  color: THEME.crimson,
                  letterSpacing: "0.08em",
                  marginBottom: 24,
                }}
              >
                NATIONAL SECURITY BEGINS ON YOUR ROOFTOP
              </div>
              <div
                style={{
                  fontFamily: FONT_DISPLAY,
                  fontSize: 56,
                  fontWeight: 900,
                  color: THEME.textPrimary,
                  lineHeight: 1.32,
                  textShadow: "0 6px 28px rgba(0,0,0,0.95)",
                }}
              >
                現代戰爭的國安防線，
                <br />
                就在你我頭頂上那片屋瓦。
              </div>
              <div
                style={{
                  marginTop: 42,
                  padding: "12px 24px",
                  borderRadius: 10,
                  backgroundColor: "rgba(11, 16, 25, 0.86)",
                  border: "1px solid #334155",
                  fontFamily: FONT_SANS,
                  fontSize: 15,
                  color: THEME.textSecondary,
                }}
              >
                資料來源：三立新聞LIVE (2026-12-14) · 中央社 CNA · 自由時報 · 華視新聞 · 三立新聞網
              </div>
            </div>
          </AbsoluteFill>
        )}
      </div>
    </AbsoluteFill>
  );
};
