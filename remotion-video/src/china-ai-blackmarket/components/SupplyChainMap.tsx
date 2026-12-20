import React, { useMemo } from "react";
import { geoMercator, geoPath } from "d3-geo";
import { feature } from "topojson-client";
import worldAtlas from "world-atlas/countries-50m.json";
import { spring, useCurrentFrame, useVideoConfig } from "remotion";
import { FONT_MONO, FONT_SANS, THEME } from "../theme";

/**
 * Dynamic East & Southeast Asia Compute Corridor Map:
 * Tightly framed on Singapore -> Malaysia -> Shenzhen -> Shanghai -> Beijing.
 * Mobile-first: stroke widths >= 5px, labels >= 34px, zero overlapping badges.
 */
export const SupplyChainMap: React.FC<{
  width?: number;
  height?: number;
  blockadeActive?: boolean;
}> = ({ width = 1040, height = 720, blockadeActive = true }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const { countries, proj, pathGen } = useMemo(() => {
    const fc = feature(
      worldAtlas as unknown as Parameters<typeof feature>[0],
      (worldAtlas as unknown as { objects: { countries: Parameters<typeof feature>[1] } }).objects.countries
    ) as unknown as { features: Array<{ id: string | number; geometry: unknown }> };

    // Explicit East & Southeast Asia framing (Singapore 1.35N at bottom to Beijing 40N at top)
    const projection = geoMercator()
      .center([115, 22])
      .scale(740)
      .translate([width * 0.52, height * 0.56]);

    const pg = geoPath().projection(projection);
    return { countries: fc.features, proj: projection, pathGen: pg };
  }, [width, height]);

  const pts = useMemo(() => {
    const sg = proj([103.82, 1.35]) ?? [340, 650];
    const my = proj([101.69, 3.14]) ?? [310, 615];
    const jp = proj([139.69, 35.68]) ?? [890, 175];
    const sz = proj([114.06, 22.54]) ?? [520, 355];
    const sh = proj([121.47, 31.23]) ?? [630, 225];
    const bj = proj([116.4, 39.9]) ?? [560, 100];
    return { sg, my, jp, sz, sh, bj };
  }, [proj]);

  const routeProgress = spring({
    frame,
    fps,
    config: { damping: 20, stiffness: 90 },
  });

  const blockProgress = spring({
    frame: Math.max(0, frame - 18),
    fps,
    config: { damping: 16, stiffness: 130 },
  });

  const pulse = (Math.sin(frame * 0.18) + 1) * 0.5;
  const dashOffset = -(frame * 3.5);

  const curvePath = (a: number[], b: number[], bend: number) => {
    const mx = (a[0] + b[0]) / 2 + bend;
    const my = (a[1] + b[1]) / 2 - Math.abs(bend) * 0.25;
    return `M ${a[0]} ${a[1]} Q ${mx} ${my} ${b[0]} ${b[1]}`;
  };

  // Blockade line across South/East China Sea separating SE Asia & Japan from China mainland
  const blkX1 = pts.sg[0] - 110;
  const blkY1 = (pts.sg[1] + pts.sz[1]) * 0.5 + 36;
  const blkX2 = pts.jp[0] - 20;
  const blkY2 = (pts.sz[1] + pts.sh[1]) * 0.5 + 16;

  return (
    <div
      style={{
        width: "100%",
        height: "100%",
        position: "relative",
        borderRadius: 20,
        overflow: "hidden",
        backgroundColor: "#060A13",
        border: `4px solid ${THEME.borderLight}`,
      }}
    >
      <svg viewBox={`0 0 ${width} ${height}`} style={{ width: "100%", height: "100%" }}>
        <defs>
          <radialGradient id="oceanGlow" cx="55%" cy="55%" r="65%">
            <stop offset="0%" stopColor="#0E1B33" />
            <stop offset="100%" stopColor="#05080F" />
          </radialGradient>
        </defs>
        <rect x={0} y={0} width={width} height={height} fill="url(#oceanGlow)" />

        {/* Country polygons */}
        {countries.map((c, idx) => {
          const cid = String(c.id).padStart(3, "0");
          const isChina = cid === "156";
          const isSeaHub = cid === "702" || cid === "458" || cid === "392" || cid === "704" || cid === "764" || cid === "360";
          const fill = isChina
            ? "rgba(239, 68, 68, 0.22)"
            : isSeaHub
              ? "rgba(34, 211, 238, 0.22)"
              : "#121C2E";
          const stroke = isChina
            ? "rgba(239, 68, 68, 0.72)"
            : isSeaHub
              ? "rgba(34, 211, 238, 0.65)"
              : "#283854";
          const d = pathGen(c as never) || "";
          if (!d) return null;
          return <path key={idx} d={d} fill={fill} stroke={stroke} strokeWidth={2.5} />;
        })}

        {/* Compute / Smuggling Corridors (>=6px thick vector paths) */}
        <path
          d={curvePath(pts.sg, pts.sz, 65)}
          fill="none"
          stroke={THEME.cyan}
          strokeWidth={7}
          strokeDasharray="18 12"
          strokeDashoffset={dashOffset}
          strokeOpacity={routeProgress * 0.92}
        />
        <path
          d={curvePath(pts.my, pts.sh, -65)}
          fill="none"
          stroke={THEME.amber}
          strokeWidth={7}
          strokeDasharray="16 12"
          strokeDashoffset={dashOffset}
          strokeOpacity={routeProgress * 0.88}
        />
        <path
          d={curvePath(pts.jp, pts.bj, -45)}
          fill="none"
          stroke={THEME.orange}
          strokeWidth={6}
          strokeDasharray="14 12"
          strokeDashoffset={dashOffset}
          strokeOpacity={routeProgress * 0.82}
        />

        {/* US Nov 2026 Blockade Line & Pill placed cleanly over South/East China Sea */}
        {blockadeActive && (
          <g opacity={blockProgress}>
            <line
              x1={blkX1}
              y1={blkY1}
              x2={blkX2}
              y2={blkY2}
              stroke={THEME.crimson}
              strokeWidth={10}
              strokeDasharray="24 12"
            />
            <rect
              x={495}
              y={420}
              width={515}
              height={64}
              rx={14}
              fill="rgba(127, 29, 29, 0.96)"
              stroke={THEME.crimson}
              strokeWidth={4}
            />
            <text
              x={752}
              y={465}
              textAnchor="middle"
              fill="#FFFFFF"
              fontFamily={FONT_SANS}
              fontSize={36}
              fontWeight={900}
            >
              2026.11 美國全面封堵租賃漏洞
            </text>
          </g>
        )}

        {/* Key Nodes with widely separated, non-overlapping >=34px boxes */}
        {[
          { label: "新加坡算力節點", pt: pts.sg, color: THEME.cyan, boxX: pts.sg[0] + 24, boxY: pts.sg[1] - 24 },
          { label: "東南亞數據中心", pt: pts.my, color: THEME.amber, boxX: pts.my[0] - 296, boxY: pts.my[1] - 58 },
          { label: "深圳・上海黑市", pt: pts.sz, color: THEME.crimson, boxX: pts.sz[0] - 296, boxY: pts.sz[1] - 24 },
          { label: "北京・算力中樞", pt: pts.bj, color: THEME.crimson, boxX: pts.bj[0] + 24, boxY: pts.bj[1] - 24 },
        ].map((node, i) => (
          <g key={i}>
            <circle
              cx={node.pt[0]}
              cy={node.pt[1]}
              r={20 + pulse * 6}
              fill="none"
              stroke={node.color}
              strokeWidth={4}
              strokeOpacity={0.7}
            />
            <circle cx={node.pt[0]} cy={node.pt[1]} r={11} fill={node.color} stroke="#070B12" strokeWidth={3} />
            <rect
              x={node.boxX}
              y={node.boxY}
              width={272}
              height={50}
              rx={10}
              fill="rgba(7, 11, 18, 0.94)"
              stroke={node.color}
              strokeWidth={3}
            />
            <text
              x={node.boxX + 136}
              y={node.boxY + 37}
              textAnchor="middle"
              fill={THEME.textPrimary}
              fontFamily={FONT_SANS}
              fontSize={34}
              fontWeight={900}
            >
              {node.label}
            </text>
          </g>
        ))}
      </svg>

      <div
        style={{
          position: "absolute",
          top: 18,
          left: 20,
          padding: "10px 20px",
          borderRadius: 10,
          backgroundColor: "rgba(7, 11, 18, 0.92)",
          border: `3px solid ${THEME.crimson}`,
          fontFamily: FONT_MONO,
          fontSize: 34,
          fontWeight: 900,
          color: THEME.crimson,
        }}
      >
        CHOKEPOINT // 封鎖線
      </div>
    </div>
  );
};
