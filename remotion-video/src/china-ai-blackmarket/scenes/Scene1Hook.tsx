import React from "react";
import { AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { AiBrollPlate, SceneHeader, TacticalBackdrop } from "../components/SharedHud";
import { FONT_MONO, FONT_SANS, LAYOUT, THEME } from "../theme";

interface BeatWindow {
  localStart: number;
  localEnd: number;
  b300CmdSplit?: number;
}

export const Scene1Hook: React.FC<{ beats: Record<string, BeatWindow> }> = ({ beats }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const b1Cmd = beats.hook_1?.b300CmdSplit ?? 260;
  const b2 = beats.hook_2?.localStart ?? 560;
  const b3 = beats.hook_3?.localStart ?? 880;
  const b4 = beats.hook_4?.localStart ?? 990;

  const phase = frame >= b4 ? 4 : frame >= b3 ? 3 : frame >= b2 ? 2 : 1;

  const headerInfo =
    phase === 1
      ? {
          eyebrow: "PROLOGUE // 2026.12 新加坡修道院秘密飯局",
          title: frame >= b1Cmd ? "「只要弄到英偉達 B300 伺服器，一定拿下」" : "出差新加坡的中國 AI 創始人密談",
          badge: frame >= b1Cmd ? "B300 搶貨指令" : "現場直擊",
          color: THEME.amber,
        }
      : phase === 2
        ? {
            eyebrow: "PROLOGUE // 算力黑市價格飆漲",
            title: "海外 50 萬美元 → 中國國內飆升至 320 萬美元",
            badge: "價差超過 6 倍",
            color: THEME.crimson,
          }
        : phase === 3
          ? {
              eyebrow: "PROLOGUE // 地下算力暴利",
              title: "創業者自嘲：這利潤簡直堪比販毒",
              badge: "+540% 黑市溢價",
              color: THEME.crimson,
            }
          : {
              eyebrow: "PROLOGUE // 核心悖論",
              title: "為何寧花六倍代價搶美國晶片，也不用國產？",
              badge: "6.4× VS 本土替代",
              color: THEME.cyan,
            };

  const p2Local = Math.max(0, frame - b2);
  const priceSurge = spring({
    frame: Math.max(0, p2Local - 15),
    fps,
    config: { damping: 20, stiffness: 90 },
  });
  const blackMarketPrice = Math.round(interpolate(priceSurge, [0, 1], [50, 320]));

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
        {/* PHASE 1: Singapore CHIJMES Bar + B300 Acquisition Order (leaves bottom-right clear for PiP) */}
        {phase === 1 && (
          <div style={{ display: "grid", gridTemplateColumns: "1.12fr 1fr", gap: 30, height: "100%" }}>
            <AiBrollPlate
              imgRel="china-ai-blackmarket/broll/broll_01_singapore_chijmes.png"
              tag="現場情境 // 新加坡前修道院酒吧"
              caption="白色殖民拱廊下，創始人們壓低音量交換算力門路"
              accent={THEME.amber}
              localFrame={frame}
              spanFrames={Math.max(180, b2)}
            />

            <div style={{ display: "flex", flexDirection: "column", gap: 24, height: "72%" }}>
              <div
                style={{
                  flex: 1,
                  backgroundColor: THEME.surface,
                  border: `4px solid ${frame >= b1Cmd ? THEME.crimson : THEME.amber}`,
                  borderRadius: 20,
                  padding: "30px 34px",
                  display: "flex",
                  flexDirection: "column",
                  justifyContent: "center",
                }}
              >
                <div style={{ fontFamily: FONT_MONO, fontSize: 34, fontWeight: 900, color: frame >= b1Cmd ? THEME.crimson : THEME.amber }}>
                  {frame >= b1Cmd ? "PRIORITY // 唯一目標" : "SCENE // 2026.12 新加坡"}
                </div>
                <div style={{ fontFamily: FONT_SANS, fontSize: 64, fontWeight: 900, color: THEME.textPrimary, marginTop: 10, lineHeight: 1.15 }}>
                  {frame >= b1Cmd ? "英偉達 B300 伺服器" : "中國 AI 初創創始人"}
                </div>
                <div style={{ fontFamily: FONT_SANS, fontSize: 38, fontWeight: 800, color: THEME.amber, marginTop: 12 }}>
                  {frame >= b1Cmd ? "不管怎樣，一定拿下！" : "喝著冰啤酒交流生存建議"}
                </div>
              </div>
            </div>
          </div>
        )}

        {/* PHASE 2: $500k Overseas vs $3.2M Black Market Surge */}
        {phase === 2 && (
          <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 36, height: "100%" }}>
            <div
              style={{
                backgroundColor: THEME.surface,
                border: `4px solid ${THEME.cyan}`,
                borderRadius: 22,
                padding: "40px 42px",
                display: "flex",
                flexDirection: "column",
                justifyContent: "space-between",
              }}
            >
              <div style={{ fontFamily: FONT_MONO, fontSize: 34, fontWeight: 900, color: THEME.cyan }}>
                OVERSEAS PRICE // 海外售價
              </div>
              <div>
                <div style={{ fontFamily: FONT_MONO, fontSize: 112, fontWeight: 900, color: THEME.cyan, lineHeight: 1 }}>
                  50 萬
                </div>
                <div style={{ fontFamily: FONT_SANS, fontSize: 48, fontWeight: 900, color: THEME.textPrimary, marginTop: 8 }}>
                  美元 / 台（B300 伺服器）
                </div>
              </div>
              <div style={{ height: 34, backgroundColor: "rgba(34,211,238,0.14)", borderRadius: 12, overflow: "hidden" }}>
                <div style={{ width: "16%", height: "100%", backgroundColor: THEME.cyan, borderRadius: 12 }} />
              </div>
            </div>

            <div
              style={{
                backgroundColor: THEME.crimsonSoft,
                border: `5px solid ${THEME.crimson}`,
                borderRadius: 22,
                padding: "40px 42px",
                display: "flex",
                flexDirection: "column",
                justifyContent: "space-between",
              }}
            >
              <div style={{ fontFamily: FONT_MONO, fontSize: 34, fontWeight: 900, color: THEME.amber }}>
                CHINA BLACK MARKET // 2026.12
              </div>
              <div>
                <div style={{ fontFamily: FONT_MONO, fontSize: 116, fontWeight: 900, color: THEME.amber, lineHeight: 1 }}>
                  {blackMarketPrice} 萬
                </div>
                <div style={{ fontFamily: FONT_SANS, fontSize: 48, fontWeight: 900, color: THEME.textPrimary, marginTop: 8 }}>
                  美元 / 台（中國國內黑市）
                </div>
              </div>
              <div style={{ height: 34, backgroundColor: "rgba(239,68,68,0.22)", borderRadius: 12, overflow: "hidden" }}>
                <div
                  style={{
                    width: `${interpolate(priceSurge, [0, 1], [16, 100])}%`,
                    height: "100%",
                    backgroundColor: THEME.crimson,
                    borderRadius: 12,
                  }}
                />
              </div>
            </div>
          </div>
        )}

        {/* PHASE 3: Narcotics-level Profit */}
        {phase === 3 && (
          <div style={{ display: "grid", gridTemplateColumns: "1fr 1.15fr", gap: 32, height: "100%" }}>
            <div
              style={{
                backgroundColor: THEME.surface,
                border: `5px solid ${THEME.crimson}`,
                borderRadius: 22,
                padding: "44px 44px",
                display: "flex",
                flexDirection: "column",
                justifyContent: "space-between",
              }}
            >
              <div style={{ fontFamily: FONT_MONO, fontSize: 36, fontWeight: 900, color: THEME.crimson }}>
                ILLEGAL MARGIN // 黑市暴利
              </div>
              <div>
                <div style={{ fontFamily: FONT_MONO, fontSize: 120, fontWeight: 900, color: THEME.amber, lineHeight: 1 }}>
                  6.4×
                </div>
                <div style={{ fontFamily: FONT_SANS, fontSize: 64, fontWeight: 900, color: THEME.textPrimary, marginTop: 14 }}>
                  利潤簡直堪比販毒
                </div>
              </div>
              <div style={{ fontFamily: FONT_SANS, fontSize: 36, fontWeight: 800, color: THEME.textSecondary }}>
                單台暴賺 270 萬美元價差
              </div>
            </div>

            <AiBrollPlate
              imgRel="china-ai-blackmarket/broll/broll_02_sea_datacenter.png"
              tag="B300 世代機櫃 // 全球搶購目標"
              accent={THEME.crimson}
              localFrame={frame - b3}
              spanFrames={Math.max(90, b4 - b3)}
            />
          </div>
        )}

        {/* PHASE 4: Central Paradox Showdown */}
        {phase === 4 && (
          <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 36, height: "100%" }}>
            <div
              style={{
                backgroundColor: THEME.crimsonSoft,
                border: `4px solid ${THEME.crimson}`,
                borderRadius: 22,
                padding: "44px 44px",
                display: "flex",
                flexDirection: "column",
                justifyContent: "space-between",
              }}
            >
              <div style={{ fontFamily: FONT_MONO, fontSize: 36, fontWeight: 900, color: THEME.crimson }}>
                OPTION A // 冒險搶購
              </div>
              <div style={{ fontFamily: FONT_SANS, fontSize: 68, fontWeight: 900, color: THEME.textPrimary, lineHeight: 1.18 }}>
                付出超過 6 倍代價
                <br />
                搶購美國晶片
              </div>
              <div style={{ fontFamily: FONT_SANS, fontSize: 38, fontWeight: 800, color: THEME.amber }}>
                不惜走私・高價競標 B300
              </div>
            </div>

            <div
              style={{
                backgroundColor: THEME.surface,
                border: `4px solid ${THEME.borderLight}`,
                borderRadius: 22,
                padding: "44px 44px",
                display: "flex",
                flexDirection: "column",
                justifyContent: "space-between",
              }}
            >
              <div style={{ fontFamily: FONT_MONO, fontSize: 36, fontWeight: 900, color: THEME.textMuted }}>
                OPTION B // 寧可拒用
              </div>
              <div style={{ fontFamily: FONT_SANS, fontSize: 68, fontWeight: 900, color: THEME.textMuted, lineHeight: 1.18 }}>
                不願轉向
                <br />
                本土替代品
              </div>
              <div style={{ fontFamily: FONT_SANS, fontSize: 38, fontWeight: 800, color: THEME.cyan }}>
                背後究竟藏著什麼工程死穴？
              </div>
            </div>
          </div>
        )}
      </div>
    </AbsoluteFill>
  );
};
