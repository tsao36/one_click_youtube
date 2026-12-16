import React, { useMemo } from "react";
import { geoMercator, geoPath } from "d3-geo";
import { feature } from "topojson-client";
import taiwanAtlas from "../taiwan-counties-10t.json";
import { interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { FONT_MONO, FONT_SANS, THEME } from "../theme";

type CountyProp = {
  COUNTYID: string;
  COUNTYNAME: string;
  COUNTYENG: string;
};

type FeatureItem = {
  type: "Feature";
  properties: CountyProp;
  geometry: unknown;
};

const SIX_CAPITALS: Record<
  string,
  {
    fill: string;
    stroke: string;
    label: string;
    status: string;
    dx: number;
    dy: number;
    lon: number;
    lat: number;
    highlight?: boolean;
  }
> = {
  台北市: {
    fill: "rgba(59, 130, 246, 0.72)",
    stroke: "#60A5FA",
    label: "台北 蔣萬安 53.7%",
    status: "藍營險守連任",
    lon: 121.56,
    lat: 25.04,
    dx: 76,
    dy: -54,
  },
  新北市: {
    fill: "rgba(34, 211, 238, 0.65)",
    stroke: "#22D3EE",
    label: "新北 侯→李交棒",
    status: "唯一完整守成",
    lon: 121.46,
    lat: 25.01,
    dx: -365,
    dy: -92,
  },
  桃園市: {
    fill: "rgba(59, 130, 246, 0.58)",
    stroke: "#60A5FA",
    label: "桃園 藍營守住",
    status: "北台灣連線",
    lon: 121.30,
    lat: 24.95,
    dx: -370,
    dy: 14,
  },
  台中市: {
    fill: "rgba(239, 68, 68, 0.78)",
    stroke: "#FACC15",
    label: "台中 翻盤失守！",
    status: "何欣純勝・護城河破口",
    lon: 120.72,
    lat: 24.18,
    dx: -405,
    dy: 46,
    highlight: true,
  },
  台南市: {
    fill: "rgba(16, 185, 129, 0.42)",
    stroke: "#34D399",
    label: "台南",
    status: "綠營守住",
    lon: 120.23,
    lat: 23.02,
    dx: -200,
    dy: -10,
  },
  高雄市: {
    fill: "rgba(16, 185, 129, 0.42)",
    stroke: "#34D399",
    label: "高雄",
    status: "綠營守住",
    lon: 120.38,
    lat: 22.72,
    dx: 160,
    dy: 20,
  },
};

export const TaiwanSixCapitalsMap: React.FC<{
  width: number;
  height: number;
  highlightTaichung?: boolean;
}> = ({ width, height, highlightTaichung = true }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const { mainFeatures, pathGen, projection } = useMemo(() => {
    const fc = feature(
      taiwanAtlas as unknown as Parameters<typeof feature>[0],
      (taiwanAtlas as unknown as { objects: { counties: Parameters<typeof feature>[1] } })
        .objects.counties
    ) as unknown as { features: FeatureItem[] };

    // Exclude distant offshore islands so main Taiwan island fills the viewport large & crisp
    const main = fc.features.filter(
      (f) => !["金門縣", "連江縣", "澎湖縣"].includes(f.properties?.COUNTYNAME || "")
    );
    const mainFc = { type: "FeatureCollection", features: main };

    const proj = geoMercator().fitExtent(
      [
        [width * 0.28, height * 0.05],
        [width * 0.66, height * 0.95],
      ],
      mainFc as never
    );
    const pg = geoPath().projection(proj);
    return { mainFeatures: main, pathGen: pg, projection: proj };
  }, [width, height]);

  const pulse = (frame % 36) / 36;
  const ringR = interpolate(pulse, [0, 1], [14, 58]);
  const ringOp = interpolate(pulse, [0, 0.7, 1], [0.95, 0.3, 0]);

  const calloutKeys = ["新北市", "台北市", "桃園市", "台中市"];

  return (
    <svg width={width} height={height} viewBox={`0 0 ${width} ${height}`} style={{ display: "block" }}>
      <defs>
        <radialGradient id="twMapGlow" cx="55%" cy="50%" r="55%">
          <stop offset="0%" stopColor="#13233E" stopOpacity="0.68" />
          <stop offset="100%" stopColor="#070B12" stopOpacity="0.1" />
        </radialGradient>
      </defs>

      <rect width={width} height={height} fill="url(#twMapGlow)" />

      {/* County Polygons with thick >= 4px borders for main 6 Capitals */}
      {mainFeatures.map((f, idx) => {
        const name = f.properties?.COUNTYNAME || "";
        const d = pathGen(f as never);
        if (!d) return null;
        const cap = SIX_CAPITALS[name];
        const isTaichung = name === "台中市" && highlightTaichung;
        return (
          <path
            key={name || idx}
            d={d}
            fill={cap ? cap.fill : "#182235"}
            stroke={isTaichung ? "#FACC15" : cap ? cap.stroke : "#334155"}
            strokeWidth={isTaichung ? 6 : cap ? 4 : 1.8}
          />
        );
      })}

      {/* Taichung Flash Alert Pulse */}
      {highlightTaichung &&
        (() => {
          const tc = SIX_CAPITALS["台中市"];
          const pt = projection([tc.lon, tc.lat]);
          if (!pt) return null;
          return (
            <g>
              <circle
                cx={pt[0]}
                cy={pt[1]}
                r={ringR}
                fill="none"
                stroke={THEME.amber}
                strokeWidth={5}
                opacity={ringOp}
              />
              <circle cx={pt[0]} cy={pt[1]} r={11} fill={THEME.amber} stroke="#070B12" strokeWidth={3} />
            </g>
          );
        })()}

      {/* Callout Tags (>= 34px readable on phone screens, >= 5px thick connector lines) */}
      {calloutKeys.map((name, idx) => {
        const cap = SIX_CAPITALS[name];
        const pt = projection([cap.lon, cap.lat]);
        if (!pt) return null;
        const enter = spring({
          frame: Math.max(0, frame - idx * 8),
          fps,
          config: { damping: 18, stiffness: 150 },
        });
        const [px, py] = pt;
        const boxW = name === "台中市" ? 390 : 340;
        const boxH = 86;
        const boxX = px + cap.dx;
        const boxY = py + cap.dy;
        const lineEndX = cap.dx < 0 ? boxX + boxW : boxX;
        const lineEndY = boxY + boxH / 2;

        return (
          <g key={`lbl-${name}`} opacity={enter}>
            <line
              x1={px}
              y1={py}
              x2={lineEndX}
              y2={lineEndY}
              stroke={cap.stroke}
              strokeWidth={5}
            />
            <circle cx={px} cy={py} r={8} fill={cap.stroke} stroke="#070B12" strokeWidth={2.5} />
            <rect
              x={boxX}
              y={boxY}
              width={boxW}
              height={boxH}
              rx={12}
              fill="rgba(7, 11, 18, 0.94)"
              stroke={cap.stroke}
              strokeWidth={4}
            />
            <text
              x={boxX + 18}
              y={boxY + 42}
              fill={cap.highlight ? THEME.amber : THEME.textPrimary}
              fontFamily={FONT_SANS}
              fontSize={36}
              fontWeight={900}
            >
              {cap.label}
            </text>
            <text
              x={boxX + 18}
              y={boxY + 74}
              fill={THEME.textSecondary}
              fontFamily={FONT_MONO}
              fontSize={28}
              fontWeight={700}
            >
              {cap.status}
            </text>
          </g>
        );
      })}
    </svg>
  );
};
