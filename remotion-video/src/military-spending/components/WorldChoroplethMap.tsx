import React, { useMemo } from "react";
import { geoNaturalEarth1, geoPath } from "d3-geo";
import { feature } from "topojson-client";
import worldAtlas from "world-atlas/countries-110m.json";
import { interpolate, useCurrentFrame } from "remotion";
import { COUNTRY_METRICS, NO_ARMY_ISO_CODES } from "../data";
import { FONT_MONO, FONT_SANS, THEME } from "../theme";

export type MapMode = "neutral" | "total" | "gdp" | "perCapita" | "noArmy";

export interface MapBeacon {
  lon: number;
  lat: number;
  label: string;
  sublabel?: string;
  color: string;
  dx?: number;
  dy?: number;
  active?: boolean;
}

interface WorldChoroplethMapProps {
  width: number;
  height: number;
  mode: MapMode;
  focusIso?: string | null;
  beacons?: MapBeacon[];
  highlightColor?: string;
}

export const GEO_COORDS: Record<string, [number, number]> = {
  USA: [-98.5, 39.8],
  UKR: [31.2, 48.4],
  ISR: [35.0, 31.2],
  CHN: [104.0, 35.5],
  RUS: [94.0, 62.0],
  DZA: [2.6, 28.0],
  NOR: [9.0, 62.0],
  SGP: [103.8, 1.35],
  CRI: [-84.0, 9.9],
  ISL: [-18.5, 64.9],
  PAN: [-80.1, 8.5],
  DEU: [10.4, 51.2],
  GBR: [-2.5, 54.5],
  FRA: [2.2, 46.5],
  IND: [78.9, 22.0],
};

function getCountryFill(
  iso: string,
  mode: MapMode,
  focusIso?: string | null
): string {
  const m = COUNTRY_METRICS[iso];

  if (focusIso && iso === focusIso) {
    if (mode === "gdp") return THEME.crimson;
    if (mode === "perCapita") return THEME.orange;
    if (mode === "noArmy") return THEME.emerald;
    return THEME.orange;
  }

  if (mode === "neutral") {
    return "#161F2E";
  }

  if (mode === "noArmy") {
    if (NO_ARMY_ISO_CODES.has(iso)) return THEME.emerald;
    return "#131A26";
  }

  if (!m) return "#141C29";

  if (mode === "total") {
    if (m.totalTier >= 5) return "#F97316";
    if (m.totalTier === 4) return "#C25918";
    if (m.totalTier === 3) return "#8C421A";
    if (m.totalTier === 2) return "#3D2B24";
    return "#1D2636";
  }

  if (mode === "gdp") {
    if (m.gdpPct >= 20) return "#EF4444";
    if (m.gdpPct >= 7) return "#D97706";
    if (m.gdpPct >= 3) return "#475569";
    if (m.gdpPct >= 2) return "#293548";
    return "#1A2333";
  }

  if (mode === "perCapita") {
    if (m.perCapitaTier >= 5) return "#F97316";
    if (m.perCapitaTier === 4) return "#3B82F6";
    if (m.perCapitaTier === 3) return "#06B6D4";
    if (m.perCapitaTier === 2) return "#273549";
    return "#172030";
  }

  return "#161F2E";
}

export const WorldChoroplethMap: React.FC<WorldChoroplethMapProps> = ({
  width,
  height,
  mode,
  focusIso = null,
  beacons = [],
}) => {
  const frame = useCurrentFrame();

  const { features, pathGen, projection } = useMemo(() => {
    const fc = feature(
      worldAtlas as unknown as Parameters<typeof feature>[0],
      (worldAtlas as unknown as { objects: { countries: Parameters<typeof feature>[1] } }).objects.countries
    ) as unknown as { features: Array<{ id: string | number; geometry: unknown }> };

    const filtered = fc.features.filter((f) => String(f.id).padStart(3, "0") !== "010");
    const proj = geoNaturalEarth1().fitExtent(
      [
        [18, 16],
        [width - 18, height - 16],
      ],
      { type: "FeatureCollection", features: filtered } as never
    );
    const pg = geoPath().projection(proj);
    return { features: filtered, pathGen: pg, projection: proj };
  }, [width, height]);

  const pulse = (frame % 45) / 45;
  const ringR = interpolate(pulse, [0, 1], [7, 28]);
  const ringOpacity = interpolate(pulse, [0, 0.7, 1], [0.85, 0.25, 0]);

  return (
    <svg
      width={width}
      height={height}
      viewBox={`0 0 ${width} ${height}`}
      style={{ display: "block", overflow: "visible" }}
    >
      {/* Subtle latitude/longitude graticule lines */}
      {[0.25, 0.5, 0.75].map((t, idx) => (
        <line
          key={`h-${idx}`}
          x1={18}
          x2={width - 18}
          y1={height * t}
          y2={height * t}
          stroke="rgba(148,163,184,0.07)"
          strokeDasharray="4 6"
          strokeWidth={1}
        />
      ))}

      {/* Countries */}
      <g>
        {features.map((f, i) => {
          const iso = String(f.id).padStart(3, "0");
          const d = pathGen(f as never);
          if (!d) return null;
          const fill = getCountryFill(iso, mode, focusIso);
          const isFocus = focusIso === iso;
          return (
            <path
              key={`${iso}-${i}`}
              d={d}
              fill={fill}
              stroke={isFocus ? "#FFFFFF" : "#0B1018"}
              strokeWidth={isFocus ? 1.6 : 0.7}
            />
          );
        })}
      </g>

      {/* Beacons & Callout Pins */}
      <g>
        {beacons.map((b, idx) => {
          const pt = projection([b.lon, b.lat]);
          if (!pt) return null;
          const [cx, cy] = pt;
          const dx = b.dx ?? 24;
          const dy = b.dy ?? -28;
          const lx = cx + dx;
          const ly = cy + dy;
          const alignRight = dx < 0;

          return (
            <g key={`beacon-${idx}`}>
              {b.active !== false && (
                <circle
                  cx={cx}
                  cy={cy}
                  r={ringR}
                  fill="none"
                  stroke={b.color}
                  strokeWidth={2}
                  opacity={ringOpacity}
                />
              )}
              <circle cx={cx} cy={cy} r={5.5} fill={b.color} stroke="#080B10" strokeWidth={2} />
              <line
                x1={cx}
                y1={cy}
                x2={lx}
                y2={ly}
                stroke={b.color}
                strokeWidth={1.6}
                opacity={0.85}
              />
              <g transform={`translate(${alignRight ? lx - 178 : lx}, ${ly - 24})`}>
                <rect
                  x={0}
                  y={0}
                  width={178}
                  height={b.sublabel ? 48 : 30}
                  rx={6}
                  fill="rgba(11, 16, 24, 0.92)"
                  stroke={b.color}
                  strokeWidth={1.3}
                />
                <text
                  x={10}
                  y={20}
                  fill={THEME.textPrimary}
                  fontFamily={FONT_SANS}
                  fontSize={15}
                  fontWeight={700}
                >
                  {b.label}
                </text>
                {b.sublabel && (
                  <text
                    x={10}
                    y={39}
                    fill={b.color}
                    fontFamily={FONT_MONO}
                    fontSize={14}
                    fontWeight={700}
                  >
                    {b.sublabel}
                  </text>
                )}
              </g>
            </g>
          );
        })}
      </g>
    </svg>
  );
};
