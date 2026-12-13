import React from "react";
import { AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { SceneHeader, StudioBackdrop } from "../components/SharedUI";
import { TOP_TOTAL_SPENDERS } from "../data";
import { FONT_MONO, FONT_SANS, LAYOUT, THEME } from "../theme";

interface Scene3Act1TotalProps {
  beatFrames: {
    act1_1: number;
    act1_2: number;
    act1_3: number;
    act1_4: number;
    act1_5: number;
  };
}

export const Scene3Act1Total: React.FC<Scene3Act1TotalProps> = ({ beatFrames }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const showTrap = frame >= beatFrames.act1_4;
  const trapSpring = spring({
    frame: Math.max(0, frame - beatFrames.act1_4),
    fps,
    config: { damping: 18, stiffness: 130 },
  });

  const maxSpend = 954.4;

  return (
    <AbsoluteFill>
      <StudioBackdrop accent={THEME.orange} />
      <SceneHeader
        eyebrow="第一把尺｜絕對軍費規模（2025 SIPRI 名目美元）"
        title="美國 9,544 億美元獨走全球，但只佔其 GDP 的 3.1%"
        badgeText={showTrap ? "認知陷阱：規模 ≠ 經濟壓力" : "濾鏡：總金額排行"}
        badgeColor={showTrap ? THEME.blue : THEME.orange}
      />

      {/* Horizontal Bar Chart Container */}
      <div
        style={{
          position: "absolute",
          top: 196,
          left: LAYOUT.padX,
          right: LAYOUT.padX,
          backgroundColor: THEME.surface,
          border: `1.5px solid ${THEME.border}`,
          borderRadius: 14,
          padding: "32px 38px",
        }}
      >
        <div
          style={{
            display: "flex",
            justifyContent: "space-between",
            marginBottom: 22,
            fontFamily: FONT_MONO,
            fontSize: 15,
            color: THEME.textMuted,
          }}
        >
          <span>國家（2025 總軍費前五名）</span>
          <span>單位：億美元（USD Billions）</span>
        </div>

        <div style={{ display: "flex", flexDirection: "column", gap: 22 }}>
          {TOP_TOTAL_SPENDERS.map((row, idx) => {
            const delay = idx * 8 + 6;
            const barP = spring({
              frame: Math.max(0, frame - delay),
              fps,
              config: { damping: 20, stiffness: 120 },
            });
            const widthPct = (row.spendBillion / maxSpend) * 100 * barP;
            const barColor =
              row.highlight === "orange"
                ? THEME.orange
                : row.highlight === "blue"
                  ? THEME.blue
                  : "#475569";

            return (
              <div
                key={row.iso}
                style={{
                  display: "grid",
                  gridTemplateColumns: "150px 1fr 220px 260px",
                  alignItems: "center",
                  gap: 20,
                }}
              >
                {/* Country Name */}
                <div style={{ display: "flex", alignItems: "baseline", gap: 10 }}>
                  <span style={{ fontFamily: FONT_MONO, fontSize: 18, color: THEME.textMuted }}>
                    0{idx + 1}
                  </span>
                  <span
                    style={{
                      fontFamily: FONT_SANS,
                      fontSize: 26,
                      fontWeight: 800,
                      color: idx < 2 ? THEME.textPrimary : THEME.textSecondary,
                    }}
                  >
                    {row.nameZh}
                  </span>
                </div>

                {/* Bar Track */}
                <div
                  style={{
                    height: 44,
                    backgroundColor: "rgba(255,255,255,0.04)",
                    borderRadius: 6,
                    overflow: "hidden",
                    position: "relative",
                  }}
                >
                  <div
                    style={{
                      height: "100%",
                      width: `${widthPct}%`,
                      backgroundColor: barColor,
                      borderRadius: 6,
                    }}
                  />
                </div>

                {/* Dollar Value */}
                <div style={{ textAlign: "right" }}>
                  <span
                    style={{
                      fontFamily: FONT_MONO,
                      fontSize: 28,
                      fontWeight: 800,
                      color: idx === 0 ? THEME.orange : idx === 1 ? THEME.blue : THEME.textPrimary,
                    }}
                  >
                    ${row.spendBillion.toLocaleString("en-US", { minimumFractionDigits: 1 })}億
                  </span>
                </div>

                {/* Right-side Callout Tag (switches to GDP% trap when beat 4 hits) */}
                <div style={{ display: "flex", justifyContent: "flex-end" }}>
                  {showTrap && (idx === 0 || idx === 1) ? (
                    <div
                      style={{
                        padding: "7px 14px",
                        borderRadius: 8,
                        backgroundColor: idx === 0 ? THEME.orangeSoft : THEME.blueSoft,
                        border: `1.5px solid ${idx === 0 ? THEME.orangeBorder : THEME.blueBorder}`,
                        fontFamily: FONT_MONO,
                        fontSize: 17,
                        fontWeight: 700,
                        color: idx === 0 ? THEME.orange : THEME.blue,
                        opacity: trapSpring,
                        transform: `scale(${interpolate(trapSpring, [0, 1], [0.9, 1])})`,
                      }}
                    >
                      僅佔 GDP {row.gdpPct}%
                    </div>
                  ) : (
                    <div
                      style={{
                        padding: "6px 12px",
                        borderRadius: 6,
                        backgroundColor: "rgba(255,255,255,0.05)",
                        fontFamily: FONT_SANS,
                        fontSize: 16,
                        color: THEME.textSecondary,
                      }}
                    >
                      {row.note}
                    </div>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      </div>

      {/* Bottom Trap Callout Banner */}
      <div
        style={{
          position: "absolute",
          top: 668,
          left: LAYOUT.padX,
          right: LAYOUT.padX,
          display: "grid",
          gridTemplateColumns: "1fr 1fr",
          gap: 24,
          opacity: showTrap ? interpolate(trapSpring, [0, 1], [0, 1]) : 0,
          transform: `translateY(${showTrap ? interpolate(trapSpring, [0, 1], [20, 0]) : 20}px)`,
        }}
      >
        <div
          style={{
            backgroundColor: THEME.surfaceHighlight,
            borderLeft: `5px solid ${THEME.orange}`,
            borderRadius: 10,
            padding: "22px 28px",
          }}
        >
          <div style={{ fontFamily: FONT_MONO, fontSize: 15, color: THEME.orange, fontWeight: 700 }}>
            USA｜GDP 佔比對照
          </div>
          <div style={{ fontFamily: FONT_SANS, fontSize: 26, fontWeight: 800, color: THEME.textPrimary, marginTop: 6 }}>
            總額全球第 1（$9,544 億）→ 僅佔 GDP <span style={{ color: THEME.orange, fontFamily: FONT_MONO }}>3.1%</span>
          </div>
          <div style={{ fontFamily: FONT_SANS, fontSize: 16, color: THEME.textSecondary, marginTop: 6 }}>
            因為美國經濟體量極其龐大，並未把整個國家拖垮
          </div>
        </div>

        <div
          style={{
            backgroundColor: THEME.surfaceHighlight,
            borderLeft: `5px solid ${THEME.blue}`,
            borderRadius: 10,
            padding: "22px 28px",
          }}
        >
          <div style={{ fontFamily: FONT_MONO, fontSize: 15, color: THEME.blue, fontWeight: 700 }}>
            CHINA｜GDP 佔比對照
          </div>
          <div style={{ fontFamily: FONT_SANS, fontSize: 26, fontWeight: 800, color: THEME.textPrimary, marginTop: 6 }}>
            總額全球第 2（$3,355 億）→ 僅佔 GDP <span style={{ color: THEME.blue, fontFamily: FONT_MONO }}>1.7%</span>
          </div>
          <div style={{ fontFamily: FONT_SANS, fontSize: 16, color: THEME.textSecondary, marginTop: 6 }}>
            總金額不到美國四成，經濟負擔比例更低於全球平均 2.5%
          </div>
        </div>
      </div>
    </AbsoluteFill>
  );
};
