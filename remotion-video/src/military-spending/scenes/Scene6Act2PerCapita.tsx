import React from "react";
import { AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { SceneHeader, StudioBackdrop } from "../components/SharedUI";
import { GEO_COORDS, WorldChoroplethMap } from "../components/WorldChoroplethMap";
import { PER_CAPITA_TOP } from "../data";
import { FONT_MONO, FONT_SANS, LAYOUT, THEME } from "../theme";

interface Scene6Act2PerCapitaProps {
  beatFrames: {
    act2_pc_1: number;
    act2_pc_2: number;
    act2_pc_3: number;
    act2_pc_4: number;
    act2_pc_5: number;
    act2_pc_6: number;
  };
}

export const Scene6Act2PerCapita: React.FC<Scene6Act2PerCapitaProps> = ({ beatFrames }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const accentMap = {
    orange: THEME.orange,
    blue: THEME.blue,
    cyan: THEME.cyan,
    amber: THEME.amber,
  };

  const revealFrames = [
    beatFrames.act2_pc_2,
    beatFrames.act2_pc_3,
    beatFrames.act2_pc_4,
    beatFrames.act2_pc_5,
  ];

  const showDropOut = frame >= beatFrames.act2_pc_6;
  const dropSpring = spring({
    frame: Math.max(0, frame - beatFrames.act2_pc_6),
    fps,
    config: { damping: 18, stiffness: 130 },
  });

  const beacons = [
    ...(frame >= beatFrames.act2_pc_2
      ? [{ lon: GEO_COORDS.ISR[0], lat: GEO_COORDS.ISR[1], label: "#1 以色列", sublabel: "$5,108 / 人", color: THEME.orange, dx: 24, dy: 26 }]
      : []),
    ...(frame >= beatFrames.act2_pc_3
      ? [{ lon: GEO_COORDS.NOR[0], lat: GEO_COORDS.NOR[1], label: "#2 挪威", sublabel: "$3,040 / 人", color: THEME.blue, dx: -172, dy: 16 }]
      : []),
    ...(frame >= beatFrames.act2_pc_4
      ? [{ lon: GEO_COORDS.SGP[0], lat: GEO_COORDS.SGP[1], label: "#3 新加坡", sublabel: "$2,980 / 人", color: THEME.cyan, dx: -188, dy: 28 }]
      : []),
    ...(frame >= beatFrames.act2_pc_5
      ? [{ lon: GEO_COORDS.USA[0], lat: GEO_COORDS.USA[1], label: "#4 美國", sublabel: "$2,755 / 人", color: THEME.amber, dx: 24, dy: -26 }]
      : []),
  ];

  return (
    <AbsoluteFill>
      <StudioBackdrop accent={THEME.cyan} />
      <SceneHeader
        eyebrow="第三把尺｜人均軍費支出（2025 SIPRI 總軍費 ÷ 總人口）"
        title="排行榜大洗牌：以色列每人 5,108 美元奪冠，中俄跌出前十"
        badgeText="濾鏡：人均支出 (USD)"
        badgeColor={THEME.cyan}
      />

      {/* Split Layout: Left Ranking Bars, Right World Map */}
      <div
        style={{
          position: "absolute",
          top: 192,
          left: LAYOUT.padX,
          right: LAYOUT.padX,
          display: "grid",
          gridTemplateColumns: "1.05fr 0.95fr",
          gap: 28,
        }}
      >
        {/* Left: Top 4 Per Capita Ranking */}
        <div
          style={{
            backgroundColor: THEME.surface,
            border: `1.5px solid ${THEME.border}`,
            borderRadius: 14,
            padding: "28px 32px",
            display: "flex",
            flexDirection: "column",
            gap: 20,
          }}
        >
          <div style={{ fontFamily: FONT_MONO, fontSize: 15, color: THEME.textMuted }}>
            2025 全球人均軍費前四名（美元 / 每位國民）
          </div>

          {PER_CAPITA_TOP.map((item, idx) => {
            const startF = revealFrames[idx];
            const vis = frame >= startF;
            const p = spring({
              frame: Math.max(0, frame - startF),
              fps,
              config: { damping: 18, stiffness: 130 },
            });
            const col = accentMap[item.accent];
            const wPct = (item.usd / 5400) * 100 * (vis ? p : 0);

            return (
              <div
                key={item.iso}
                style={{
                  backgroundColor: THEME.bgElevated,
                  border: `1px solid ${vis ? `${col}55` : THEME.border}`,
                  borderRadius: 10,
                  padding: "16px 20px",
                  opacity: vis ? interpolate(p, [0, 1], [0.2, 1]) : 0.16,
                }}
              >
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "baseline", marginBottom: 10 }}>
                  <div style={{ display: "flex", alignItems: "baseline", gap: 12 }}>
                    <span style={{ fontFamily: FONT_MONO, fontSize: 20, fontWeight: 800, color: col }}>
                      #{item.rank}
                    </span>
                    <span style={{ fontFamily: FONT_SANS, fontSize: 26, fontWeight: 800, color: THEME.textPrimary }}>
                      {item.nameZh}
                    </span>
                    <span style={{ fontFamily: FONT_SANS, fontSize: 15, color: THEME.textSecondary }}>
                      {item.tag}
                    </span>
                  </div>
                  <span style={{ fontFamily: FONT_MONO, fontSize: 30, fontWeight: 800, color: col }}>
                    ${item.usd.toLocaleString("en-US")}
                  </span>
                </div>
                <div style={{ height: 14, backgroundColor: "rgba(255,255,255,0.05)", borderRadius: 4, overflow: "hidden" }}>
                  <div style={{ height: "100%", width: `${wPct}%`, backgroundColor: col, borderRadius: 4 }} />
                </div>
              </div>
            );
          })}
        </div>

        {/* Right: World Map + China/Russia Drop-Out Card */}
        <div style={{ display: "flex", flexDirection: "column", gap: 22 }}>
          <div
            style={{
              backgroundColor: "rgba(13, 18, 26, 0.85)",
              border: `1.5px solid ${THEME.border}`,
              borderRadius: 14,
              height: 410,
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
              overflow: "hidden",
            }}
          >
            <WorldChoroplethMap
              width={780}
              height={395}
              mode="perCapita"
              beacons={beacons}
            />
          </div>

          {/* China & Russia Outside Top 10 Callout */}
          <div
            style={{
              backgroundColor: "#141A24",
              border: `1.5px solid ${showDropOut ? THEME.crimsonBorder : THEME.border}`,
              borderLeft: `5px solid ${THEME.crimson}`,
              borderRadius: 12,
              padding: "22px 26px",
              opacity: showDropOut ? dropSpring : 0.15,
              transform: `translateY(${showDropOut ? interpolate(dropSpring, [0, 1], [16, 0]) : 16}px)`,
            }}
          >
            <div style={{ fontFamily: FONT_MONO, fontSize: 14, color: THEME.crimson, fontWeight: 700 }}>
              RANKING REVERSAL｜人口基數稀釋效應
            </div>
            <div style={{ fontFamily: FONT_SANS, fontSize: 24, fontWeight: 800, color: THEME.textPrimary, marginTop: 6 }}>
              總額前三的「中國」與「俄羅斯」→ 雙雙跌出人均前十名
            </div>
            <div style={{ fontFamily: FONT_SANS, fontSize: 16, color: THEME.textSecondary, marginTop: 6 }}>
              高所得、低人口或高威脅小國，才是平均每位國民國防成本最高的族群
            </div>
          </div>
        </div>
      </div>
    </AbsoluteFill>
  );
};
