import React from "react";
import { AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { SceneHeader, StudioBackdrop } from "../components/SharedUI";
import { FONT_MONO, FONT_SANS, LAYOUT, THEME } from "../theme";

interface Scene4Act1LedgerProps {
  beatFrames: {
    act1_6: number;
    act1_7: number;
    act1_8: number;
    act1_9: number;
    act1_10: number;
  };
}

export const Scene4Act1Ledger: React.FC<Scene4Act1LedgerProps> = ({ beatFrames }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const pSipri = spring({ frame: Math.max(0, frame - 8), fps, config: { damping: 18, stiffness: 130 } });
  const pPogo = spring({ frame: Math.max(0, frame - beatFrames.act1_7), fps, config: { damping: 18, stiffness: 120 } });
  const pTotal = spring({ frame: Math.max(0, frame - beatFrames.act1_9), fps, config: { damping: 18, stiffness: 120 } });

  const showPogo = frame >= beatFrames.act1_7;
  const showHidden = frame >= beatFrames.act1_8;
  const showTotal = frame >= beatFrames.act1_9;

  const hiddenLayers = [
    {
      code: "ITEM 01",
      title: "退伍軍人照護與福利（VA）",
      desc: "長期醫療、傷殘撫卹與退伍軍人事務部年度撥款",
      color: THEME.blue,
    },
    {
      code: "ITEM 02",
      title: "核武系統研發與維護（DOE / NNSA）",
      desc: "編列於能源部而非國防部帳下的核彈頭現代化與維護",
      color: THEME.cyan,
    },
    {
      code: "ITEM 03",
      title: "情報機構與國安相關撥款",
      desc: "國土安全、國際軍事援助與跨部會情報監控預算",
      color: THEME.amber,
    },
  ];

  return (
    <AbsoluteFill>
      <StudioBackdrop accent={THEME.blue} />
      <SceneHeader
        eyebrow="帳本拆解｜狹義官方定義 vs 廣義國防支出（資料：SIPRI vs POGO 2025 財年）"
        title="官方數字只是冰山一角：美國廣義軍費上看 1.8 兆美元"
        badgeText="統計口徑落差"
        badgeColor={THEME.amber}
      />

      {/* Top Tier: Official SIPRI Box (進壘點 stacked logic box style) */}
      <div
        style={{
          position: "absolute",
          top: 196,
          left: LAYOUT.padX,
          right: LAYOUT.padX,
          backgroundColor: THEME.surface,
          border: `1.5px solid ${THEME.borderLight}`,
          borderRadius: 14,
          padding: "24px 32px",
          opacity: interpolate(pSipri, [0, 1], [0, 1]),
          transform: `translateY(${interpolate(pSipri, [0, 1], [18, 0])}px)`,
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
        }}
      >
        <div>
          <div style={{ fontFamily: FONT_MONO, fontSize: 15, color: THEME.textMuted, marginBottom: 4 }}>
            LAYER 01｜表面帳本（SIPRI 標準定義・冰山水面以上）
          </div>
          <div style={{ fontFamily: FONT_SANS, fontSize: 28, fontWeight: 800, color: THEME.textPrimary }}>
            國防部常規軍費支出（DoD 核心預算）
          </div>
          <div style={{ fontFamily: FONT_SANS, fontSize: 16, color: THEME.textSecondary, marginTop: 4 }}>
            用於國際橫向比較的一般軍事口徑
          </div>
        </div>

        <div style={{ display: "flex", alignItems: "center", gap: 18 }}>
          <div style={{ fontFamily: FONT_MONO, fontSize: 44, fontWeight: 800, color: THEME.orange }}>
            $9,544 億
          </div>
          <div
            style={{
              padding: "8px 16px",
              borderRadius: 8,
              backgroundColor: THEME.orangeSoft,
              border: `1px solid ${THEME.orangeBorder}`,
              fontFamily: FONT_MONO,
              fontSize: 15,
              fontWeight: 700,
              color: THEME.orange,
            }}
          >
            SIPRI 官方口徑
          </div>
        </div>
      </div>

      {/* Waterline Divider */}
      <div
        style={{
          position: "absolute",
          top: 356,
          left: LAYOUT.padX,
          right: LAYOUT.padX,
          display: "flex",
          alignItems: "center",
          gap: 16,
          opacity: showPogo ? pPogo : 0.2,
        }}
      >
        <div style={{ flex: 1, height: 1.5, background: `repeating-linear-gradient(to right, ${THEME.cyan} 0 8px, transparent 8px 16px)` }} />
        <div
          style={{
            fontFamily: FONT_MONO,
            fontSize: 15,
            fontWeight: 700,
            color: THEME.cyan,
            padding: "4px 14px",
            borderRadius: 99,
            backgroundColor: THEME.cyanSoft,
            border: `1px solid ${THEME.cyanBorder}`,
          }}
        >
          ▼ POGO 廣義國防帳本（冰山水面以下・不含國債利息）▼
        </div>
        <div style={{ flex: 1, height: 1.5, background: `repeating-linear-gradient(to right, ${THEME.cyan} 0 8px, transparent 8px 16px)` }} />
      </div>

      {/* Bottom Expanded Container: POGO Broader Accounting */}
      <div
        style={{
          position: "absolute",
          top: 404,
          left: LAYOUT.padX,
          right: LAYOUT.padX,
          backgroundColor: "rgba(17, 23, 34, 0.92)",
          border: `1.5px solid ${showPogo ? THEME.blueBorder : THEME.border}`,
          borderRadius: 14,
          padding: "26px 32px",
          opacity: showPogo ? interpolate(pPogo, [0, 1], [0, 1]) : 0.12,
          transform: `translateY(${showPogo ? interpolate(pPogo, [0, 1], [22, 0]) : 22}px)`,
        }}
      >
        {/* 3 Hidden Layers */}
        <div
          style={{
            display: "grid",
            gridTemplateColumns: "1fr 1fr 1fr",
            gap: 20,
            marginBottom: 26,
          }}
        >
          {hiddenLayers.map((item, idx) => {
            const p = spring({
              frame: Math.max(0, frame - beatFrames.act1_8 - idx * 8),
              fps,
              config: { damping: 18, stiffness: 140 },
            });
            return (
              <div
                key={idx}
                style={{
                  backgroundColor: THEME.bgElevated,
                  border: `1px solid ${showHidden ? `${item.color}60` : THEME.border}`,
                  borderTop: `3px solid ${item.color}`,
                  borderRadius: 10,
                  padding: "18px 20px",
                  opacity: showHidden ? p : 0.25,
                  transform: `translateY(${showHidden ? interpolate(p, [0, 1], [16, 0]) : 12}px)`,
                }}
              >
                <div style={{ fontFamily: FONT_MONO, fontSize: 13, color: item.color, fontWeight: 700 }}>
                  + {item.code}
                </div>
                <div style={{ fontFamily: FONT_SANS, fontSize: 21, fontWeight: 700, color: THEME.textPrimary, marginTop: 6 }}>
                  {item.title}
                </div>
                <div style={{ fontFamily: FONT_SANS, fontSize: 15, color: THEME.textSecondary, marginTop: 8, lineHeight: 1.45 }}>
                  {item.desc}
                </div>
              </div>
            );
          })}
        </div>

        {/* Visual Scale Comparison Bar: $954.4B vs $1.5T–$1.8T */}
        <div
          style={{
            backgroundColor: THEME.bg,
            border: `1px solid ${showTotal ? THEME.crimsonBorder : THEME.border}`,
            borderRadius: 12,
            padding: "22px 28px",
            opacity: showTotal ? pTotal : 0.2,
          }}
        >
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 14 }}>
            <div style={{ fontFamily: FONT_SANS, fontSize: 22, fontWeight: 700, color: THEME.textPrimary }}>
              2025 財年美國實際軍事相關總開銷（POGO 估算，不含國債利息）
            </div>
            <div style={{ fontFamily: FONT_MONO, fontSize: 38, fontWeight: 800, color: THEME.crimson }}>
              $1.5 兆 – $1.8 兆
            </div>
          </div>

          {/* Comparative Dual Bar */}
          <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
            <div style={{ display: "grid", gridTemplateColumns: "180px 1fr 130px", alignItems: "center", gap: 16 }}>
              <span style={{ fontFamily: FONT_SANS, fontSize: 16, color: THEME.textSecondary }}>SIPRI 官方口徑</span>
              <div style={{ height: 24, backgroundColor: "rgba(255,255,255,0.05)", borderRadius: 5, overflow: "hidden" }}>
                <div style={{ height: "100%", width: `${(0.9544 / 1.8) * 100}%`, backgroundColor: THEME.orange, borderRadius: 5 }} />
              </div>
              <span style={{ fontFamily: FONT_MONO, fontSize: 17, fontWeight: 700, color: THEME.orange, textAlign: "right" }}>
                $0.954 兆
              </span>
            </div>
            <div style={{ display: "grid", gridTemplateColumns: "180px 1fr 130px", alignItems: "center", gap: 16 }}>
              <span style={{ fontFamily: FONT_SANS, fontSize: 16, color: THEME.textPrimary, fontWeight: 700 }}>POGO 廣義帳本</span>
              <div style={{ height: 28, backgroundColor: "rgba(255,255,255,0.05)", borderRadius: 5, overflow: "hidden", display: "flex" }}>
                <div style={{ height: "100%", width: `${(0.9544 / 1.8) * 100 * (showTotal ? pTotal : 0)}%`, backgroundColor: THEME.orange }} />
                <div style={{ height: "100%", width: `${((1.8 - 0.9544) / 1.8) * 100 * (showTotal ? pTotal : 0)}%`, backgroundColor: THEME.crimson }} />
              </div>
              <span style={{ fontFamily: FONT_MONO, fontSize: 17, fontWeight: 700, color: THEME.crimson, textAlign: "right" }}>
                最高 $1.80 兆
              </span>
            </div>
          </div>
        </div>
      </div>
    </AbsoluteFill>
  );
};
