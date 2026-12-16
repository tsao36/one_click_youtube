import React from "react";
import { AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { AiBrollPlate, NewsEvidenceFrame, SceneHeader, TacticalBackdrop } from "../components/SharedHud";
import { FONT_MONO, FONT_SANS, LAYOUT, THEME } from "../theme";

interface BeatWindow {
  localStart: number;
  localEnd: number;
}

export const Scene2Intro: React.FC<{ beats: Record<string, BeatWindow> }> = ({ beats }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const b2 = beats.intro_2?.localStart ?? 258;
  const b3 = beats.intro_3?.localStart ?? 675;
  const b4 = beats.intro_4?.localStart ?? 981;

  const phase = frame >= b4 ? 4 : frame >= b3 ? 3 : frame >= b2 ? 2 : 1;

  const headerMap = {
    1: {
      eyebrow: "01 // 滲透業者起底",
      title: "幕後推手：境外高精度定位服務商 GEODNET",
      badge: "TARGET ENTITY: GEODNET",
      color: THEME.orange,
    },
    2: {
      eyebrow: "01 // 精準廣告誘募手法",
      title: "狂打簡體中文廣告：年領 500 美元＋免費高精度定位",
      badge: "社群廣告誘餌",
      color: THEME.amber,
    },
    3: {
      eyebrow: "01 // WEB3 挖礦商業外衣",
      title: "美國・新加坡雙重註冊，包裝成最潮 Web3 DePIN 專案",
      badge: "DePIN 商業包裝",
      color: THEME.cyan,
    },
    4: {
      eyebrow: "01 // 國安情資比對警報",
      title: "比對站點座標與沿海登陸熱區，立即拉響最高作戰警報",
      badge: "LEVEL RED // 作戰警報",
      color: THEME.crimson,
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
        {/* PHASE 1: SetNews MGW200 Hardware + Entity Dossier */}
        {phase === 1 && (
          <div style={{ display: "grid", gridTemplateColumns: "1.35fr 1fr", gap: 28, height: "100%" }}>
            <NewsEvidenceFrame
              clipRel="taiwan-gnss/clips/news_mgw200_dish.mp4"
              sourceLabel="資料畫面：三立新聞LIVE (2026-12-14)"
              caption="新聞畫面揭露實體三頻 GNSS 圓盤天線（MGW200）與接收主機"
              accent={THEME.orange}
              durationFrames={112}
            />

            <div style={{ display: "flex", flexDirection: "column", gap: 18, justifyContent: "center" }}>
              <div
                style={{
                  backgroundColor: THEME.surface,
                  border: `1.5px solid ${THEME.orangeBorder}`,
                  borderTop: `4px solid ${THEME.orange}`,
                  borderRadius: 14,
                  padding: "26px 28px",
                }}
              >
                <div style={{ fontFamily: FONT_MONO, fontSize: 14, color: THEME.orange, fontWeight: 700 }}>
                  ENTITY PROFILE // 境外業者
                </div>
                <div style={{ fontFamily: FONT_MONO, fontSize: 44, fontWeight: 900, color: THEME.textPrimary, marginTop: 8 }}>
                  GEODNET
                </div>
                <div style={{ fontFamily: FONT_SANS, fontSize: 18, color: THEME.textSecondary, marginTop: 8, lineHeight: 1.55 }}>
                  自稱去中心化高精度定位服務商，專門誘募民眾於住宅屋頂架設三頻 GNSS 基準站。
                </div>
              </div>

              <div
                style={{
                  backgroundColor: THEME.surface,
                  border: `1.5px solid ${THEME.borderLight}`,
                  borderRadius: 14,
                  padding: "22px 26px",
                }}
              >
                <div style={{ fontFamily: FONT_MONO, fontSize: 13, color: THEME.textMuted, marginBottom: 10 }}>
                  法定屬性（《電信管理法》）
                </div>
                <div style={{ fontFamily: FONT_SANS, fontSize: 22, fontWeight: 800, color: THEME.crimson }}>
                  電信管制射頻器材（未經 NCC 審驗）
                </div>
                <div style={{ fontFamily: FONT_SANS, fontSize: 16, color: THEME.textSecondary, marginTop: 8 }}>
                  持續接收多頻段衛星訊號並即時計算修正參數，絕非一般消費性電子產品。
                </div>
              </div>
            </div>
          </div>
        )}

        {/* PHASE 2: Homeowner Phone AI B-Roll + Ad Bait Dissection */}
        {phase === 2 && (
          <div style={{ display: "grid", gridTemplateColumns: "1.15fr 1fr", gap: 28, height: "100%" }}>
            <AiBrollPlate
              imgRel="taiwan-gnss/broll/broll_02_homeowner_phone.png"
              tag="現場情境還原 // 社群廣告滲透"
              caption="屋主滑手機看見高報酬租賃天台廣告，未察覺背後國安破口"
              accent={THEME.amber}
              localFrame={frame - b2}
              spanFrames={Math.max(120, b3 - b2)}
            />

            <div style={{ display: "flex", flexDirection: "column", gap: 18 }}>
              <div
                style={{
                  backgroundColor: THEME.surface,
                  border: `1.5px solid ${THEME.amber}70`,
                  borderRadius: 14,
                  padding: "24px 28px",
                }}
              >
                <div style={{ fontFamily: FONT_MONO, fontSize: 13, color: THEME.amber, fontWeight: 700 }}>
                  TARGETED AD DISSECTION // 廣告話術拆解
                </div>
                <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 16, marginTop: 14 }}>
                  <div style={{ padding: "14px 16px", borderRadius: 10, backgroundColor: "rgba(245,158,11,0.12)" }}>
                    <div style={{ fontFamily: FONT_SANS, fontSize: 14, color: THEME.textSecondary }}>投放平台</div>
                    <div style={{ fontFamily: FONT_SANS, fontSize: 22, fontWeight: 800, color: THEME.textPrimary, marginTop: 4 }}>
                      臉書 / YouTube
                    </div>
                  </div>
                  <div style={{ padding: "14px 16px", borderRadius: 10, backgroundColor: "rgba(239,68,68,0.14)" }}>
                    <div style={{ fontFamily: FONT_SANS, fontSize: 14, color: THEME.textSecondary }}>廣告語系異常</div>
                    <div style={{ fontFamily: FONT_SANS, fontSize: 22, fontWeight: 800, color: THEME.crimson, marginTop: 4 }}>
                      簡體中文廣告
                    </div>
                  </div>
                </div>
              </div>

              {[
                { label: "誘餌條件 01", value: "每年 500 美元現金酬勞（約 NT$16,500）", accent: THEME.orange },
                { label: "誘餌條件 02", value: "免費提供高精度衛星定位 RTK 服務", accent: THEME.cyan },
                { label: "鎖定目標點位", value: "台灣民宅屋頂 · 必須聯網回傳數據", accent: THEME.crimson },
              ].map((item, idx) => {
                const p = spring({
                  frame: Math.max(0, frame - b2 - idx * 14),
                  fps,
                  config: { damping: 18, stiffness: 140 },
                });
                return (
                  <div
                    key={idx}
                    style={{
                      flex: 1,
                      backgroundColor: THEME.surface,
                      border: `1.5px solid ${item.accent}55`,
                      borderLeft: `5px solid ${item.accent}`,
                      borderRadius: 12,
                      padding: "16px 24px",
                      display: "flex",
                      flexDirection: "column",
                      justifyContent: "center",
                      opacity: p,
                      transform: `translateX(${interpolate(p, [0, 1], [18, 0])}px)`,
                    }}
                  >
                    <div style={{ fontFamily: FONT_MONO, fontSize: 13, color: item.accent, fontWeight: 700 }}>{item.label}</div>
                    <div style={{ fontFamily: FONT_SANS, fontSize: 21, fontWeight: 800, color: THEME.textPrimary, marginTop: 4 }}>
                      {item.value}
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        )}

        {/* PHASE 3: Web3 DePIN Wrapper + SetNews Hex Console */}
        {phase === 3 && (
          <div style={{ display: "grid", gridTemplateColumns: "1.28fr 1fr", gap: 28, height: "100%" }}>
            <NewsEvidenceFrame
              clipRel="taiwan-gnss/clips/news_geodnet_hex.mp4"
              sourceLabel="資料畫面：三立新聞LIVE (2026-12-14)"
              caption="GEODNET 六邊形網格控制台：以「6 倍代幣獎勵」包裝地面測繪佈點"
              accent={THEME.cyan}
              durationFrames={74}
            />

            <div style={{ display: "flex", flexDirection: "column", gap: 18, justifyContent: "center" }}>
              {[
                {
                  step: "STEP 01 // 離岸註冊背書",
                  title: "美國・新加坡公司註冊",
                  desc: "利用美星合規外殼降低台灣民眾警覺，營造跨國 Web3 新創形象。",
                  color: THEME.blue,
                },
                {
                  step: "STEP 02 // DePIN 挖礦話術",
                  title: "去中心化物理基礎設施",
                  desc: "將敏感地面感測與衛星校準設備，包裝成「向天空挖礦」賺代幣。",
                  color: THEME.cyan,
                },
                {
                  step: "STEP 03 // 民間低成本滲透",
                  title: "讓屋主以為純出租天台",
                  desc: "無需動用情治人員，只靠極低商業成本便完成沿岸高密度佈站。",
                  color: THEME.orange,
                },
              ].map((s, idx) => {
                const p = spring({
                  frame: Math.max(0, frame - b3 - idx * 12),
                  fps,
                  config: { damping: 18, stiffness: 140 },
                });
                return (
                  <div
                    key={idx}
                    style={{
                      backgroundColor: THEME.surface,
                      border: `1.5px solid ${s.color}55`,
                      borderTop: `4px solid ${s.color}`,
                      borderRadius: 14,
                      padding: "20px 24px",
                      opacity: p,
                      transform: `translateY(${interpolate(p, [0, 1], [16, 0])}px)`,
                    }}
                  >
                    <div style={{ fontFamily: FONT_MONO, fontSize: 13, fontWeight: 700, color: s.color }}>{s.step}</div>
                    <div style={{ fontFamily: FONT_SANS, fontSize: 23, fontWeight: 800, color: THEME.textPrimary, marginTop: 6 }}>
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

        {/* PHASE 4: Intel Ops B-Roll + SetNews Taiwan Hexmap Alert */}
        {phase === 4 && (
          <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 26, height: "100%" }}>
            <AiBrollPlate
              imgRel="taiwan-gnss/broll/broll_03_intel_ops.png"
              tag="國安情資中心示意 // 座標熱區比對"
              caption="國安分析人員比對基準站座標與軍事登陸熱區，立即拉響警報"
              accent={THEME.crimson}
              localFrame={frame - b4}
              spanFrames={240}
            />

            <div style={{ display: "flex", flexDirection: "column", gap: 18 }}>
              <div style={{ flex: 1.35, minHeight: 0 }}>
                <NewsEvidenceFrame
                  clipRel="taiwan-gnss/clips/news_taiwan_hexmap.mp4"
                  sourceLabel="資料畫面：三立新聞LIVE (2026-12-14)"
                  caption="報導實錄：全台已出現 47 處覆蓋網格，遍布沿海都會與灘岸"
                  accent={THEME.crimson}
                  durationFrames={107}
                  style={{ height: "100%" }}
                />
              </div>

              <div
                style={{
                  backgroundColor: THEME.crimsonSoft,
                  border: `1.5px solid ${THEME.crimson}`,
                  borderRadius: 12,
                  padding: "16px 22px",
                  display: "flex",
                  justifyContent: "space-between",
                  alignItems: "center",
                }}
              >
                <div>
                  <div style={{ fontFamily: FONT_MONO, fontSize: 13, fontWeight: 700, color: THEME.crimson }}>
                    OPERATIONAL SECURITY ALERT
                  </div>
                  <div style={{ fontFamily: FONT_SANS, fontSize: 22, fontWeight: 800, color: THEME.textPrimary, marginTop: 2 }}>
                    立即啟動最高級別作戰安全警報
                  </div>
                </div>
                <div style={{ fontFamily: FONT_MONO, fontSize: 26, fontWeight: 900, color: THEME.crimson }}>47 / 台灣</div>
              </div>
            </div>
          </div>
        )}
      </div>
    </AbsoluteFill>
  );
};
