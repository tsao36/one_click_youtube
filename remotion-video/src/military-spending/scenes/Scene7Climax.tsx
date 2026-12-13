import React from "react";
import { AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { SceneHeader, StudioBackdrop } from "../components/SharedUI";
import { GEO_COORDS, WorldChoroplethMap } from "../components/WorldChoroplethMap";
import { FONT_MONO, FONT_SANS, LAYOUT, THEME } from "../theme";

interface Scene7ClimaxProps {
  beatFrames: {
    climax_1: number;
    climax_2: number;
    climax_3: number;
    climax_4: number;
    climax_5: number;
    climax_6: number;
    climax_7: number;
  };
}

export const Scene7Climax: React.FC<Scene7ClimaxProps> = ({ beatFrames }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const show21 = frame >= beatFrames.climax_3;
  const showCostaRica = frame >= beatFrames.climax_4;
  const showBudgetShift = frame >= beatFrames.climax_5;
  const showPillars = frame >= beatFrames.climax_6;

  const pCR = spring({ frame: Math.max(0, frame - beatFrames.climax_4), fps, config: { damping: 18, stiffness: 130 } });
  const pPillars = spring({ frame: Math.max(0, frame - beatFrames.climax_6), fps, config: { damping: 18, stiffness: 120 } });

  const beacons = [
    ...(showCostaRica
      ? [
          {
            lon: GEO_COORDS.CRI[0],
            lat: GEO_COORDS.CRI[1],
            label: "哥斯大黎加",
            sublabel: "1948 廢軍 → 1949 入憲",
            color: THEME.emerald,
            dx: -195,
            dy: -34,
          },
        ]
      : []),
    ...(show21
      ? [
          {
            lon: GEO_COORDS.ISL[0],
            lat: GEO_COORDS.ISL[1],
            label: "冰島",
            sublabel: "無常備軍（北約同盟）",
            color: THEME.emerald,
            dx: 24,
            dy: 18,
          },
          {
            lon: GEO_COORDS.PAN[0],
            lat: GEO_COORDS.PAN[1],
            label: "巴拿馬",
            sublabel: "無常備軍",
            color: THEME.emerald,
            dx: 26,
            dy: 40,
          },
        ]
      : []),
  ];

  const steps = [
    {
      step: "STEP 01",
      title: "地理屏障",
      desc: "島嶼、海洋或天然地形降低外部入侵風險",
      color: THEME.cyan,
    },
    {
      step: "STEP 02",
      title: "國內警政體系",
      desc: "以專業警察與海岸巡防維持內部秩序與邊境安全",
      color: THEME.blue,
    },
    {
      step: "STEP 03",
      title: "雙邊條約與區域同盟",
      desc: "透過外交協議與區域安全架構獲得外部防禦保障",
      color: THEME.emerald,
    },
  ];

  return (
    <AbsoluteFill>
      <StudioBackdrop accent={THEME.emerald} />
      <SceneHeader
        eyebrow="光譜另一端｜無常備軍主權國家（資料：康乃爾大學研究）"
        title="全球 21 國完全不設常備軍：安全未必等於軍隊規模"
        badgeText="21 個無常備軍國家"
        badgeColor={THEME.emerald}
      />

      {/* Top Section: World Map (Left) + Costa Rica Case Study Card (Right) */}
      <div
        style={{
          position: "absolute",
          top: 188,
          left: LAYOUT.padX,
          right: LAYOUT.padX,
          display: "grid",
          gridTemplateColumns: "1.12fr 0.88fr",
          gap: 26,
        }}
      >
        {/* Map showing 21 Emerald Nations */}
        <div
          style={{
            backgroundColor: "rgba(13, 18, 26, 0.86)",
            border: `1.5px solid ${show21 ? THEME.emeraldBorder : THEME.border}`,
            borderRadius: 14,
            height: 410,
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            overflow: "hidden",
            position: "relative",
          }}
        >
          <WorldChoroplethMap
            width={920}
            height={395}
            mode={show21 ? "noArmy" : "neutral"}
            focusIso={showCostaRica ? "188" : null}
            beacons={beacons}
          />
          <div
            style={{
              position: "absolute",
              bottom: 14,
              left: 18,
              padding: "6px 14px",
              borderRadius: 6,
              backgroundColor: "rgba(8, 11, 16, 0.85)",
              border: `1px solid ${THEME.emeraldBorder}`,
              fontFamily: FONT_MONO,
              fontSize: 14,
              color: THEME.emerald,
              fontWeight: 700,
            }}
          >
            ■ 綠色標記：全球 21 個無常備軍主權國家
          </div>
        </div>

        {/* Costa Rica Historical Pivot + Budget Reallocation */}
        <div
          style={{
            backgroundColor: THEME.surface,
            border: `1.5px solid ${showCostaRica ? THEME.emeraldBorder : THEME.border}`,
            borderRadius: 14,
            padding: "26px 30px",
            display: "flex",
            flexDirection: "column",
            justifyContent: "space-between",
            opacity: showCostaRica ? pCR : 0.2,
            transform: `translateY(${showCostaRica ? interpolate(pCR, [0, 1], [18, 0]) : 18}px)`,
          }}
        >
          <div>
            <div style={{ fontFamily: FONT_MONO, fontSize: 14, color: THEME.emerald, fontWeight: 700 }}>
              CASE STUDY｜哥斯大黎加（COSTA RICA）
            </div>
            <div style={{ fontFamily: FONT_SANS, fontSize: 30, fontWeight: 800, color: THEME.textPrimary, marginTop: 8 }}>
              1948 廢除軍隊 → 1949 寫入憲法
            </div>
            <div style={{ fontFamily: FONT_SANS, fontSize: 16, color: THEME.textSecondary, marginTop: 8, lineHeight: 1.5 }}>
              中美洲最具代表性的無軍隊民主國家，超過 75 年維持長期和平與政治穩定。
            </div>
          </div>

          {/* Budget Reallocation Flow */}
          <div
            style={{
              backgroundColor: THEME.bgElevated,
              border: `1px solid ${showBudgetShift ? THEME.emeraldBorder : THEME.border}`,
              borderRadius: 10,
              padding: "18px 22px",
              opacity: showBudgetShift ? 1 : 0.25,
            }}
          >
            <div style={{ fontFamily: FONT_MONO, fontSize: 14, color: THEME.textMuted, marginBottom: 12 }}>
              國家資源配置轉移
            </div>
            <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 12 }}>
              <div style={{ textAlign: "center", flex: 1, padding: "12px 10px", borderRadius: 8, backgroundColor: "rgba(239,68,68,0.12)", border: `1px solid ${THEME.crimsonBorder}` }}>
                <div style={{ fontFamily: FONT_SANS, fontSize: 15, color: "#FCA5A5" }}>常備軍預算</div>
                <div style={{ fontFamily: FONT_MONO, fontSize: 28, fontWeight: 800, color: THEME.crimson, marginTop: 4 }}>
                  0%
                </div>
              </div>
              <div style={{ fontFamily: FONT_MONO, fontSize: 28, color: THEME.emerald, fontWeight: 800 }}>→</div>
              <div style={{ textAlign: "center", flex: 1.4, padding: "12px 10px", borderRadius: 8, backgroundColor: THEME.emeraldSoft, border: `1px solid ${THEME.emeraldBorder}` }}>
                <div style={{ fontFamily: FONT_SANS, fontSize: 15, color: "#A7F3D0" }}>轉向民生基礎投資</div>
                <div style={{ fontFamily: FONT_SANS, fontSize: 24, fontWeight: 800, color: THEME.emerald, marginTop: 4 }}>
                  教育 ＋ 醫療
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* Bottom 3-Step Causal Architecture Diagram (Exact 進壘點 Frame 11 STEP 01 → 02 → 03 pattern!) */}
      <div
        style={{
          position: "absolute",
          top: 626,
          left: LAYOUT.padX,
          right: LAYOUT.padX,
          backgroundColor: THEME.surface,
          border: `1.5px solid ${THEME.border}`,
          borderRadius: 14,
          padding: "22px 28px",
          opacity: showPillars ? pPillars : 0.15,
          transform: `translateY(${showPillars ? interpolate(pPillars, [0, 1], [22, 0]) : 22}px)`,
        }}
      >
        <div style={{ fontFamily: FONT_MONO, fontSize: 14, color: THEME.textMuted, marginBottom: 14 }}>
          無常備軍國家的三大安全支柱（靠的不是運氣，而是結構設計）
        </div>
        <div style={{ display: "grid", gridTemplateColumns: "1fr 36px 1fr 36px 1fr", alignItems: "center", gap: 10 }}>
          {steps.map((s, idx) => (
            <React.Fragment key={s.step}>
              <div
                style={{
                  backgroundColor: THEME.bgElevated,
                  border: `1.5px solid ${s.color}55`,
                  borderRadius: 10,
                  padding: "18px 22px",
                }}
              >
                <div style={{ fontFamily: FONT_MONO, fontSize: 14, fontWeight: 800, color: s.color }}>
                  {s.step}
                </div>
                <div style={{ fontFamily: FONT_SANS, fontSize: 24, fontWeight: 800, color: THEME.textPrimary, marginTop: 6 }}>
                  {s.title}
                </div>
                <div style={{ fontFamily: FONT_SANS, fontSize: 15, color: THEME.textSecondary, marginTop: 6, lineHeight: 1.4 }}>
                  {s.desc}
                </div>
              </div>
              {idx < steps.length - 1 && (
                <div style={{ textAlign: "center", fontFamily: FONT_MONO, fontSize: 24, color: THEME.textMuted }}>
                  →
                </div>
              )}
            </React.Fragment>
          ))}
        </div>
      </div>
    </AbsoluteFill>
  );
};
