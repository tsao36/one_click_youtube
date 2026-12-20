import React from "react";
import { interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { FONT_MONO, FONT_SANS, THEME } from "../theme";

/**
 * Animated SVG Visualization:
 * 1) "scaling": 10-chip single-rack low-latency vs 100,000-chip cluster communication bottleneck
 * 2) "hybrid": Heterogeneous Compute Split (Nvidia Read/Understand -> Domestic Chip Generate)
 */
export const ScaleBottleneckViz: React.FC<{
  mode: "scaling" | "hybrid";
}> = ({ mode }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const enter = spring({
    frame,
    fps,
    config: { damping: 20, stiffness: 120 },
  });

  if (mode === "scaling") {
    // Left: 10 chips clean mesh; Right: 100k cluster chaotic orange/red congestion links
    const smallNodes = Array.from({ length: 6 }, (_, i) => {
      const ang = (i / 6) * Math.PI * 2 - Math.PI / 2;
      return {
        x: 240 + Math.cos(ang) * 115,
        y: 265 + Math.sin(ang) * 105,
      };
    });

    const bigNodes = Array.from({ length: 18 }, (_, i) => {
      const ring = i < 6 ? 1 : 2;
      const count = ring === 1 ? 6 : 12;
      const idx = ring === 1 ? i : i - 6;
      const r = ring === 1 ? 82 : 165;
      const ang = (idx / count) * Math.PI * 2 - Math.PI / 2;
      return {
        x: 785 + Math.cos(ang) * r,
        y: 265 + Math.sin(ang) * (r * 0.78),
      };
    });

    const pulse = (Math.sin(frame * 0.16) + 1) * 0.5;
    const congestionReveal = interpolate(frame, [8, 70], [0, 1], {
      extrapolateLeft: "clamp",
      extrapolateRight: "clamp",
    });

    return (
      <div
        style={{
          width: "100%",
          height: "100%",
          backgroundColor: THEME.surface,
          border: `4px solid ${THEME.crimsonBorder}`,
          borderRadius: 22,
          padding: "24px 32px",
          display: "flex",
          flexDirection: "column",
          justifyContent: "space-between",
          opacity: enter,
        }}
      >
        <svg viewBox="0 0 1040 490" style={{ width: "100%", height: "100%" }}>
          {/* Left Panel: 10 Chips */}
          <rect
            x={16}
            y={12}
            width={460}
            height={464}
            rx={20}
            fill="rgba(16, 185, 129, 0.08)"
            stroke={THEME.emerald}
            strokeWidth={4}
          />
          <text
            x={246}
            y={68}
            textAnchor="middle"
            fill={THEME.emerald}
            fontFamily={FONT_SANS}
            fontSize={38}
            fontWeight={900}
          >
            10 塊晶片協同
          </text>

          {/* Clean mesh lines */}
          {smallNodes.map((a, i) =>
            smallNodes.slice(i + 1).map((b, j) => (
              <line
                key={`s-${i}-${j}`}
                x1={a.x}
                y1={a.y}
                x2={b.x}
                y2={b.y}
                stroke={THEME.emerald}
                strokeWidth={5}
                strokeOpacity={0.55}
              />
            ))
          )}
          {smallNodes.map((n, i) => (
            <g key={`sn-${i}`}>
              <circle cx={n.x} cy={n.y} r={22} fill="#0A1914" stroke={THEME.emerald} strokeWidth={5} />
            </g>
          ))}
          <text
            x={246}
            y={438}
            textAnchor="middle"
            fill={THEME.textPrimary}
            fontFamily={FONT_SANS}
            fontSize={38}
            fontWeight={800}
          >
            通信延遲可控 · 線性擴展
          </text>

          {/* Center VS arrow */}
          <text
            x={520}
            y={260}
            textAnchor="middle"
            fill={THEME.amber}
            fontFamily={FONT_MONO}
            fontSize={44}
            fontWeight={900}
          >
            ≠
          </text>

          {/* Right Panel: 100,000 Chips */}
          <rect
            x={564}
            y={12}
            width={460}
            height={464}
            rx={20}
            fill="rgba(239, 68, 68, 0.10)"
            stroke={THEME.crimson}
            strokeWidth={4}
          />
          <text
            x={794}
            y={68}
            textAnchor="middle"
            fill={THEME.crimson}
            fontFamily={FONT_SANS}
            fontSize={38}
            fontWeight={900}
          >
            10 萬塊晶片集群
          </text>

          {/* High-density all-to-all bottleneck links */}
          {bigNodes.map((a, i) =>
            bigNodes.slice(i + 1).map((b, j) => {
              if ((i + j) % 2 !== 0) return null;
              const isHot = (i + j + Math.floor(frame / 6)) % 5 === 0;
              return (
                <line
                  key={`b-${i}-${j}`}
                  x1={a.x}
                  y1={a.y}
                  x2={b.x}
                  y2={b.y}
                  stroke={isHot ? THEME.amber : THEME.crimson}
                  strokeWidth={isHot ? 6 : 4}
                  strokeOpacity={congestionReveal * (isHot ? 0.9 : 0.35)}
                />
              );
            })
          )}
          {bigNodes.map((n, i) => (
            <circle
              key={`bn-${i}`}
              cx={n.x}
              cy={n.y}
              r={15 + pulse * 3}
              fill="#22090B"
              stroke={i % 3 === 0 ? THEME.amber : THEME.crimson}
              strokeWidth={4}
            />
          ))}
          <text
            x={794}
            y={438}
            textAnchor="middle"
            fill={THEME.amber}
            fontFamily={FONT_SANS}
            fontSize={38}
            fontWeight={900}
          >
            通信阻塞 · 難跨越鴻溝
          </text>
        </svg>
      </div>
    );
  }

  // Hybrid Inference Flow: Nvidia (Read & Understand) -> Domestic Chip (Generate Answer)
  const flowOffset = (frame * 4) % 48;
  return (
    <div
      style={{
        width: "100%",
        height: "100%",
        backgroundColor: THEME.surface,
        border: `4px solid ${THEME.cyanBorder}`,
        borderRadius: 22,
        padding: "28px 34px",
        display: "flex",
        flexDirection: "column",
        justifyContent: "space-between",
        opacity: enter,
      }}
    >
      <div style={{ fontFamily: FONT_MONO, fontSize: 36, fontWeight: 900, color: THEME.cyan }}>
        HYBRID INFERENCE // 異構算力分拆折衷方案
      </div>

      <svg viewBox="0 0 980 340" style={{ width: "100%", height: 340 }}>
        {/* Step 1 Box: Nvidia */}
        <rect
          x={14}
          y={28}
          width={400}
          height={280}
          rx={22}
          fill="rgba(16, 185, 129, 0.14)"
          stroke={THEME.emerald}
          strokeWidth={5}
        />
        <text x={214} y={96} textAnchor="middle" fill={THEME.emerald} fontFamily={FONT_MONO} fontSize={36} fontWeight={900}>
          STAGE 01 // 複雜任務
        </text>
        <text x={214} y={170} textAnchor="middle" fill={THEME.textPrimary} fontFamily={FONT_SANS} fontSize={54} fontWeight={900}>
          讀取與理解
        </text>
        <text x={214} y={248} textAnchor="middle" fill="#A7F3D0" fontFamily={FONT_SANS} fontSize={38} fontWeight={800}>
          交給珍貴英偉達晶片
        </text>

        {/* Thick Animated Flow Arrow */}
        <line
          x1={424}
          y1={168}
          x2={548}
          y2={168}
          stroke={THEME.amber}
          strokeWidth={8}
          strokeDasharray="16 10"
          strokeDashoffset={-flowOffset}
        />
        <polygon points="558,168 532,148 532,188" fill={THEME.amber} />

        {/* Step 2 Box: Domestic Chip */}
        <rect
          x={566}
          y={28}
          width={400}
          height={280}
          rx={22}
          fill="rgba(249, 115, 22, 0.14)"
          stroke={THEME.orange}
          strokeWidth={5}
        />
        <text x={766} y={96} textAnchor="middle" fill={THEME.orange} fontFamily={FONT_MONO} fontSize={36} fontWeight={900}>
          STAGE 02 // 相對簡單
        </text>
        <text x={766} y={170} textAnchor="middle" fill={THEME.textPrimary} fontFamily={FONT_SANS} fontSize={54} fontWeight={900}>
          生成答案
        </text>
        <text x={766} y={248} textAnchor="middle" fill="#FED7AA" fontFamily={FONT_SANS} fontSize={38} fontWeight={800}>
          交給國產晶片分攤成本
        </text>
      </svg>

      <div style={{ fontFamily: FONT_SANS, fontSize: 36, fontWeight: 800, color: THEME.textSecondary }}>
        保住核心推理品質，同時壓低極端昂貴的算力消耗
      </div>
    </div>
  );
};
