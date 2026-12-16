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

  const b2 = beats.climax_2?.localStart ?? 174;
  const b3 = beats.climax_3?.localStart ?? 481;
  const b4 = beats.climax_4?.localStart ?? 878;

  const phase = frame >= b4 ? 4 : frame >= b3 ? 3 : frame >= b2 ? 2 : 1;

  const headerMap = {
    1: {
      eyebrow: "04 // 戰略覺醒轉折點",
      title: "台灣沒有本錢繼續在灰色地帶裝睡",
      badge: "STRATEGIC TURNING POINT",
      color: THEME.crimson,
    },
    2: {
      eyebrow: "04 // 極端不對稱的滲透成本",
      title: "一年 500 美元銅板價，換取戰時飛彈公分級校準點",
      badge: "看清全球真實實力對比",
      color: THEME.orange,
    },
    3: {
      eyebrow: "04 // 全球太空與電戰實力對比",
      title: "軍規導航・太空偵察・低軌通訊・電戰反制——美國絕對領先",
      badge: "US SPACE & EW DOMINANCE",
      color: THEME.blue,
    },
    4: {
      eyebrow: "04 // 台灣唯一務實生存之道",
      title: "全面清查不明射頻設備，鎖進美國乾淨網路與安全同盟",
      badge: "CLEAN NETWORK & ALLIANCE",
      color: THEME.emerald,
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
        {/* PHASE 1: SetNews Minister Wellington Koo Clip + Turning Point Callout */}
        {phase === 1 && (
          <div style={{ display: "grid", gridTemplateColumns: "1.32fr 1fr", gap: 28, height: "100%" }}>
            <NewsEvidenceFrame
              clipRel="taiwan-gnss/clips/news_koo_mnd.mp4"
              sourceLabel="資料畫面：三立新聞LIVE (2026-12-14)"
              caption="國防部長 顧立雄明確呼籲：切勿裝設未經審驗之非法射頻裝備"
              accent={THEME.crimson}
              durationFrames={185}
            />

            <div style={{ display: "flex", flexDirection: "column", justifyContent: "center", gap: 20 }}>
              <div
                style={{
                  backgroundColor: THEME.crimsonSoft,
                  border: `2px solid ${THEME.crimson}`,
                  borderRadius: 16,
                  padding: "32px 30px",
                }}
              >
                <div style={{ fontFamily: FONT_MONO, fontSize: 14, fontWeight: 700, color: THEME.crimson }}>
                  ZERO MARGIN FOR COMPLACENCY
                </div>
                <div style={{ fontFamily: FONT_SANS, fontSize: 34, fontWeight: 900, color: THEME.textPrimary, marginTop: 10 }}>
                  灰色地帶容錯率已歸零
                </div>
                <div style={{ fontFamily: FONT_SANS, fontSize: 18, color: THEME.textSecondary, marginTop: 14, lineHeight: 1.6 }}>
                  當民宅屋頂與家用寬頻直接成為外部敵對勢力作戰系統的延伸感測節點，「純商業」不再是迴避管制的藉口。
                </div>
              </div>
            </div>
          </div>
        )}

        {/* PHASE 2: Asymmetric Cost Ratio HUD */}
        {phase === 2 && (
          <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 30, height: "100%", alignItems: "center" }}>
            <div
              style={{
                height: 490,
                backgroundColor: THEME.surface,
                border: `1.5px solid ${THEME.orangeBorder}`,
                borderTop: `5px solid ${THEME.orange}`,
                borderRadius: 16,
                padding: "36px 34px",
                display: "flex",
                flexDirection: "column",
                justifyContent: "space-between",
              }}
            >
              <div style={{ fontFamily: FONT_MONO, fontSize: 15, fontWeight: 700, color: THEME.orange }}>
                ADVERSARY COST // 敵方滲透代價
              </div>
              <div>
                <div style={{ fontFamily: FONT_MONO, fontSize: 78, fontWeight: 900, color: THEME.orange, lineHeight: 1 }}>
                  $500
                </div>
                <div style={{ fontFamily: FONT_SANS, fontSize: 28, fontWeight: 800, color: THEME.textPrimary, marginTop: 10 }}>
                  美元 / 年（約新台幣 16,500 元）
                </div>
              </div>
              <div style={{ fontFamily: FONT_SANS, fontSize: 19, color: THEME.textSecondary, lineHeight: 1.55 }}>
                用不到一顆傳統導引模組千分之一的銅板價，收買台灣沿海民宅屋頂作為固定座標基準點。
              </div>
            </div>

            <div
              style={{
                height: 490,
                backgroundColor: THEME.surface,
                border: `1.5px solid ${THEME.crimsonBorder}`,
                borderTop: `5px solid ${THEME.crimson}`,
                borderRadius: 16,
                padding: "36px 34px",
                display: "flex",
                flexDirection: "column",
                justifyContent: "space-between",
              }}
            >
              <div style={{ fontFamily: FONT_MONO, fontSize: 15, fontWeight: 700, color: THEME.crimson }}>
                STRATEGIC GAIN // 換取的軍事效益
              </div>
              <div>
                <div style={{ fontFamily: FONT_MONO, fontSize: 74, fontWeight: 900, color: THEME.crimson, lineHeight: 1 }}>
                  公分級
                </div>
                <div style={{ fontFamily: FONT_SANS, fontSize: 28, fontWeight: 800, color: THEME.textPrimary, marginTop: 10 }}>
                  飛彈誤差修正 ＋ 戰時地面備援網
                </div>
              </div>
              <div style={{ fontFamily: FONT_SANS, fontSize: 19, color: THEME.textSecondary, lineHeight: 1.55 }}>
                面對這種低成本滲透，台灣必須跳脫局部思維，看清全球太空與電子戰領域真正的霸權實力對比。
              </div>
            </div>
          </div>
        )}

        {/* PHASE 3: US Orbital Space & EW Dominance */}
        {phase === 3 && (
          <div style={{ display: "grid", gridTemplateColumns: "1.15fr 1fr", gap: 26, height: "100%" }}>
            <AiBrollPlate
              imgRel="taiwan-gnss/broll/broll_06_us_space_shield.png"
              tag="全球戰略太空圖層 // 美國太空與低軌防衛網"
              caption="美國在軍規衛星導航、太空偵察與抗干擾低軌通訊擁有絕對體系優勢"
              accent={THEME.blue}
              localFrame={frame - b3}
              spanFrames={Math.max(120, b4 - b3)}
            />

            <div style={{ display: "flex", flexDirection: "column", justifyContent: "space-between", gap: 14 }}>
              {[
                { label: "01 // 軍規衛星導航", title: "抗干擾軍用 GPS 體系", pct: 96, color: THEME.blue },
                { label: "02 // 太空偵察預警", title: "全天候高軌 / 低軌偵察網", pct: 95, color: THEME.cyan },
                { label: "03 // 低軌衛星通訊", title: "高韌性分散式星鏈通訊", pct: 97, color: THEME.emerald },
                { label: "04 // 電子戰反制領域", title: "壓倒性頻譜控制與反制能力", pct: 94, color: THEME.blue },
              ].map((row, idx) => {
                const p = spring({
                  frame: Math.max(0, frame - b3 - idx * 10),
                  fps,
                  config: { damping: 20, stiffness: 120 },
                });
                return (
                  <div
                    key={idx}
                    style={{
                      flex: 1,
                      backgroundColor: THEME.surface,
                      border: `1.5px solid ${row.color}55`,
                      borderRadius: 12,
                      padding: "16px 22px",
                      display: "flex",
                      flexDirection: "column",
                      justifyContent: "center",
                    }}
                  >
                    <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                      <span style={{ fontFamily: FONT_MONO, fontSize: 13, fontWeight: 700, color: row.color }}>{row.label}</span>
                      <span style={{ fontFamily: FONT_MONO, fontSize: 14, fontWeight: 800, color: THEME.textPrimary }}>
                        美國絕對霸權優勢
                      </span>
                    </div>
                    <div style={{ fontFamily: FONT_SANS, fontSize: 22, fontWeight: 800, color: THEME.textPrimary, marginTop: 4 }}>
                      {row.title}
                    </div>
                    <div style={{ height: 10, borderRadius: 99, backgroundColor: "rgba(255,255,255,0.06)", marginTop: 10, overflow: "hidden" }}>
                      <div
                        style={{
                          height: "100%",
                          width: `${row.pct * p}%`,
                          backgroundColor: row.color,
                          borderRadius: 99,
                        }}
                      />
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        )}

        {/* PHASE 4: US-Taiwan Clean Network & Space Security Alliance */}
        {phase === 4 && (
          <div style={{ display: "flex", flexDirection: "column", justifyContent: "space-between", height: "100%", gap: 22 }}>
            <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr 1fr", gap: 24, flex: 1 }}>
              {[
                {
                  num: "PILLAR 01",
                  title: "全面清查不明射頻設備",
                  desc: "徹查全台未經 NCC 審驗合格之衛星基準站與境外軍工關聯設備，立刻拔除沿岸潛在導引節點。",
                  color: THEME.crimson,
                },
                {
                  num: "PILLAR 02",
                  title: "對齊美國乾淨網路標準",
                  desc: "全面採用美方信任供應鏈與國防科技資安認證，徹底排除灰色通訊與軍工後門器材進入民宅與內網。",
                  color: THEME.blue,
                },
                {
                  num: "PILLAR 03",
                  title: "鎖進美國安全同盟防線",
                  desc: "將台灣電信骨幹、低軌備援與太空防禦標準直接對接美國主導的安全同盟架構，築起不可滲透的護盾。",
                  color: THEME.emerald,
                },
              ].map((card, i) => {
                const p = spring({
                  frame: Math.max(0, frame - b4 - i * 14),
                  fps,
                  config: { damping: 18, stiffness: 135 },
                });
                return (
                  <div
                    key={i}
                    style={{
                      backgroundColor: THEME.surface,
                      border: `1.5px solid ${card.color}70`,
                      borderTop: `5px solid ${card.color}`,
                      borderRadius: 16,
                      padding: "32px 28px",
                      display: "flex",
                      flexDirection: "column",
                      justifyContent: "space-between",
                      opacity: p,
                      transform: `translateY(${interpolate(p, [0, 1], [22, 0])}px)`,
                    }}
                  >
                    <div>
                      <div style={{ fontFamily: FONT_MONO, fontSize: 15, fontWeight: 800, color: card.color }}>{card.num}</div>
                      <div style={{ fontFamily: FONT_SANS, fontSize: 30, fontWeight: 900, color: THEME.textPrimary, marginTop: 12 }}>
                        {card.title}
                      </div>
                    </div>
                    <div style={{ fontFamily: FONT_SANS, fontSize: 19, color: THEME.textSecondary, lineHeight: 1.6 }}>
                      {card.desc}
                    </div>
                  </div>
                );
              })}
            </div>

            <div
              style={{
                backgroundColor: THEME.emeraldSoft,
                border: `1.5px solid ${THEME.emerald}`,
                borderRadius: 12,
                padding: "20px 28px",
                display: "flex",
                justifyContent: "space-between",
                alignItems: "center",
              }}
            >
              <span style={{ fontFamily: FONT_SANS, fontSize: 22, fontWeight: 800, color: THEME.textPrimary }}>
                台灣唯一務實生存之道：清查境內灰色節點 × 鎖進美國主導安全與太空同盟
              </span>
              <span style={{ fontFamily: FONT_MONO, fontSize: 18, fontWeight: 900, color: THEME.emerald }}>
                US–TAIWAN SECURITY LOCK
              </span>
            </div>
          </div>
        )}
      </div>
    </AbsoluteFill>
  );
};
