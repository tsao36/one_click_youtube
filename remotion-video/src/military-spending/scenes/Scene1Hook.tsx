import React from "react";
import { AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { SceneHeader, StudioBackdrop } from "../components/SharedUI";
import { GEO_COORDS, MapMode, WorldChoroplethMap } from "../components/WorldChoroplethMap";
import { FONT_MONO, FONT_SANS, LAYOUT, THEME } from "../theme";

interface Scene1HookProps {
  beatFrames: {
    hook_1: number;
    hook_2: number;
    hook_3: number;
    hook_4: number;
    hook_5: number;
  };
}

export const Scene1Hook: React.FC<Scene1HookProps> = ({ beatFrames }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  // Determine which "ruler" is active based on local narration beats
  const step =
    frame >= beatFrames.hook_4
      ? 4
      : frame >= beatFrames.hook_3
        ? 3
        : frame >= beatFrames.hook_2
          ? 2
          : 1;

  const mapMode: MapMode =
    step === 1 ? "total" : step === 2 ? "gdp" : step === 3 ? "perCapita" : "total";

  const focusIso =
    step === 1 ? "840" : step === 2 ? "804" : step === 3 ? "376" : null;

  const beacons = [
    ...(step >= 1
      ? [
          {
            lon: GEO_COORDS.USA[0],
            lat: GEO_COORDS.USA[1],
            label: "總金額 #1 美國",
            sublabel: "$9,544 億美元",
            color: THEME.orange,
            dx: -160,
            dy: -54,
            active: step === 1 || step >= 4,
          },
        ]
      : []),
    ...(step >= 2
      ? [
          {
            lon: GEO_COORDS.UKR[0],
            lat: GEO_COORDS.UKR[1],
            label: "GDP佔比 #1 烏克蘭",
            sublabel: "39.6% GDP",
            color: THEME.crimson,
            dx: 32,
            dy: -34,
            active: step === 2 || step >= 4,
          },
        ]
      : []),
    ...(step >= 3
      ? [
          {
            lon: GEO_COORDS.ISR[0],
            lat: GEO_COORDS.ISR[1],
            label: "人均 #1 以色列",
            sublabel: "$5,108 / 人",
            color: THEME.cyan,
            dx: 32,
            dy: 28,
            active: step === 3 || step >= 4,
          },
        ]
      : []),
  ];

  const cards = [
    {
      ruler: "尺規 01｜絕對總金額",
      country: "美國",
      metric: "$9,544 億",
      sub: "全球近三分之一軍費",
      color: THEME.orange,
      appearFrame: 12,
      active: step === 1 || step >= 4,
    },
    {
      ruler: "尺規 02｜GDP 佔比",
      country: "烏克蘭",
      metric: "39.6%",
      sub: "極限戰時經濟負擔",
      color: THEME.crimson,
      appearFrame: beatFrames.hook_2,
      active: step === 2 || step >= 4,
    },
    {
      ruler: "尺規 03｜人均軍費",
      country: "以色列",
      metric: "$5,108",
      sub: "平均每位國民年度成本",
      color: THEME.cyan,
      appearFrame: beatFrames.hook_3,
      active: step === 3 || step >= 4,
    },
  ];

  const badgeMap: Record<number, { text: string; color: string }> = {
    1: { text: "濾鏡：總金額 (USD)", color: THEME.orange },
    2: { text: "濾鏡：GDP 佔比 (%)", color: THEME.crimson },
    3: { text: "濾鏡：人均支出 (USD)", color: THEME.cyan },
    4: { text: "同一份報告・三個世界第一", color: THEME.orange },
  };

  return (
    <AbsoluteFill>
      <StudioBackdrop accent={badgeMap[step].color} />
      <SceneHeader
        eyebrow="2025 全球軍費真相（資料：SIPRI 2026-04 / Visual Capitalist）"
        title="同一份報告，為什麼跑出三個完全不同的「世界第一」？"
        badgeText={badgeMap[step].text}
        badgeColor={badgeMap[step].color}
      />

      {/* World Choropleth Centerpiece */}
      <div
        style={{
          position: "absolute",
          top: 170,
          left: LAYOUT.padX,
          right: LAYOUT.padX,
          height: 510,
          backgroundColor: "rgba(13, 18, 26, 0.72)",
          border: `1px solid ${THEME.border}`,
          borderRadius: 14,
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          overflow: "hidden",
        }}
      >
        <WorldChoroplethMap
          width={1180}
          height={495}
          mode={mapMode}
          focusIso={focusIso}
          beacons={beacons}
        />
      </div>

      {/* Three Contradictory #1 Cards */}
      <div
        style={{
          position: "absolute",
          top: 702,
          left: LAYOUT.padX,
          right: LAYOUT.padX,
          display: "grid",
          gridTemplateColumns: "1fr 1fr 1fr",
          gap: 24,
        }}
      >
        {cards.map((c, i) => {
          const prog = spring({
            frame: Math.max(0, frame - c.appearFrame),
            fps,
            config: { damping: 18, stiffness: 150 },
          });
          const visible = frame >= c.appearFrame;
          const opacity = visible ? interpolate(prog, [0, 1], [0, c.active ? 1 : 0.42]) : 0.14;
          const y = visible ? interpolate(prog, [0, 1], [24, 0]) : 16;

          return (
            <div
              key={i}
              style={{
                backgroundColor: THEME.surface,
                border: `1.5px solid ${visible && c.active ? c.color : THEME.border}`,
                borderTop: `4px solid ${visible ? c.color : THEME.border}`,
                borderRadius: 12,
                padding: "20px 26px",
                opacity,
                transform: `translateY(${y}px)`,
                display: "flex",
                justifyContent: "space-between",
                alignItems: "center",
              }}
            >
              <div>
                <div
                  style={{
                    fontFamily: FONT_MONO,
                    fontSize: 15,
                    color: visible ? c.color : THEME.textMuted,
                    fontWeight: 700,
                    marginBottom: 6,
                  }}
                >
                  {c.ruler}
                </div>
                <div
                  style={{
                    fontFamily: FONT_SANS,
                    fontSize: 34,
                    fontWeight: 800,
                    color: THEME.textPrimary,
                  }}
                >
                  #1 {c.country}
                </div>
                <div
                  style={{
                    fontFamily: FONT_SANS,
                    fontSize: 16,
                    color: THEME.textSecondary,
                    marginTop: 4,
                  }}
                >
                  {c.sub}
                </div>
              </div>
              <div
                style={{
                  fontFamily: FONT_MONO,
                  fontSize: 38,
                  fontWeight: 800,
                  color: visible ? c.color : THEME.textMuted,
                  letterSpacing: "-0.02em",
                }}
              >
                {c.metric}
              </div>
            </div>
          );
        })}
      </div>
    </AbsoluteFill>
  );
};
