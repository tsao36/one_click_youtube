import React, { useMemo } from "react";
import { geoMercator, geoPath } from "d3-geo";
import { feature } from "topojson-client";
import worldAtlas from "world-atlas/countries-10m.json";
import { interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { FONT_MONO, FONT_SANS, THEME } from "../theme";

export type TaiwanMapMode = "coast_47" | "beaches_highlight" | "mesh_backup";

// 47 stations distributed along Taiwan's actual coastal belts matching security reporting:
// Heavy clusters in Taoyuan (NW), Kaohsiung (SW), Yilan (NE), plus western coastal corridor.
const STATION_COORDS: Array<{ lon: number; lat: number; region: string }> = [
  // Taoyuan / NW Coastal Cluster (14)
  { lon: 121.08, lat: 25.00, region: "桃園" },
  { lon: 121.11, lat: 25.04, region: "桃園" },
  { lon: 121.14, lat: 25.06, region: "桃園" },
  { lon: 121.18, lat: 25.07, region: "桃園" },
  { lon: 121.22, lat: 25.10, region: "桃園" },
  { lon: 121.25, lat: 25.12, region: "桃園" },
  { lon: 121.29, lat: 25.09, region: "桃園" },
  { lon: 121.21, lat: 25.03, region: "桃園" },
  { lon: 121.16, lat: 24.98, region: "桃園" },
  { lon: 121.27, lat: 25.01, region: "桃園" },
  { lon: 121.33, lat: 25.13, region: "新北" },
  { lon: 121.39, lat: 25.16, region: "新北" },
  { lon: 121.43, lat: 25.18, region: "新北" },
  { lon: 121.46, lat: 25.24, region: "新北" },
  // Yilan / NE Coastal Cluster (9)
  { lon: 121.84, lat: 24.86, region: "宜蘭" },
  { lon: 121.82, lat: 24.82, region: "宜蘭" },
  { lon: 121.80, lat: 24.78, region: "宜蘭" },
  { lon: 121.81, lat: 24.74, region: "宜蘭" },
  { lon: 121.83, lat: 24.70, region: "宜蘭" },
  { lon: 121.84, lat: 24.66, region: "宜蘭" },
  { lon: 121.85, lat: 24.61, region: "宜蘭" },
  { lon: 121.77, lat: 24.75, region: "宜蘭" },
  { lon: 121.76, lat: 24.68, region: "宜蘭" },
  // Western Coast Corridor: Hsinchu / Miaoli / Taichung / Changhua / Yunlin / Chiayi / Tainan (12)
  { lon: 120.94, lat: 24.84, region: "新竹" },
  { lon: 120.91, lat: 24.78, region: "新竹" },
  { lon: 120.82, lat: 24.68, region: "苗栗" },
  { lon: 120.73, lat: 24.55, region: "苗栗" },
  { lon: 120.56, lat: 24.30, region: "台中" },
  { lon: 120.51, lat: 24.22, region: "台中" },
  { lon: 120.43, lat: 24.06, region: "彰化" },
  { lon: 120.34, lat: 23.92, region: "彰化" },
  { lon: 120.22, lat: 23.76, region: "雲林" },
  { lon: 120.16, lat: 23.48, region: "嘉義" },
  { lon: 120.12, lat: 23.16, region: "台南" },
  { lon: 120.16, lat: 22.99, region: "台南" },
  // Kaohsiung & Pingtung SW Coastal Cluster (12)
  { lon: 120.20, lat: 22.88, region: "高雄" },
  { lon: 120.23, lat: 22.80, region: "高雄" },
  { lon: 120.26, lat: 22.74, region: "高雄" },
  { lon: 120.28, lat: 22.68, region: "高雄" },
  { lon: 120.27, lat: 22.63, region: "高雄" },
  { lon: 120.30, lat: 22.58, region: "高雄" },
  { lon: 120.33, lat: 22.54, region: "高雄" },
  { lon: 120.38, lat: 22.50, region: "高雄" },
  { lon: 120.42, lat: 22.48, region: "高雄" },
  { lon: 120.35, lat: 22.65, region: "高雄" },
  { lon: 120.45, lat: 22.45, region: "屏東" },
  { lon: 120.58, lat: 22.36, region: "屏東" },
];

const RED_BEACHES = [
  {
    name: "桃園・林口紅色登陸沙灘帶",
    sub: "觀音 / 大園 / 竹圍 · 14 處重疊",
    lon: 121.18,
    lat: 25.08,
    dx: -248,
    dy: -38,
    r: 28,
  },
  {
    name: "宜蘭・頭城壯圍沙灘帶",
    sub: "蘭陽平原沿海 · 9 處重疊",
    lon: 121.82,
    lat: 24.76,
    dx: 48,
    dy: -24,
    r: 24,
  },
  {
    name: "高雄・左營林園沿海帶",
    sub: "南部關鍵登陸熱區 · 12 處重疊",
    lon: 120.28,
    lat: 22.63,
    dx: -252,
    dy: 10,
    r: 28,
  },
];

export const TaiwanStrategicMap: React.FC<{
  width: number;
  height: number;
  mode?: TaiwanMapMode;
  revealProgress?: number;
}> = ({ width, height, mode = "coast_47", revealProgress = 1 }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const { taiwanFeature, neighbors, pathGen, projection } = useMemo(() => {
    const fc = feature(
      worldAtlas as unknown as Parameters<typeof feature>[0],
      (worldAtlas as unknown as { objects: { countries: Parameters<typeof feature>[1] } }).objects.countries
    ) as unknown as { features: Array<{ id: string | number; geometry: unknown }> };

    const tw = fc.features.find((f) => String(f.id).padStart(3, "0") === "158")!;
    // Tight geographic frame centered cleanly on Taiwan island + strait context
    const proj = geoMercator().fitExtent(
      [
        [width * 0.25, height * 0.07],
        [width * 0.78, height * 0.93],
      ],
      tw as never
    );
    const pg = geoPath().projection(proj);
    const nearby = fc.features.filter((f) => {
      const id = String(f.id).padStart(3, "0");
      return id === "156" || id === "392";
    });
    return { taiwanFeature: tw, neighbors: nearby, pathGen: pg, projection: proj };
  }, [width, height]);

  const pulse = (frame % 42) / 42;
  const ringR = interpolate(pulse, [0, 1], [6, 26]);
  const ringOp = interpolate(pulse, [0, 0.7, 1], [0.88, 0.25, 0]);

  const visibleCount = Math.min(
    STATION_COORDS.length,
    Math.max(1, Math.round(STATION_COORDS.length * Math.min(1, revealProgress)))
  );

  const projectedStations = useMemo(
    () =>
      STATION_COORDS.map((st) => {
        const pt = projection([st.lon, st.lat]);
        return pt ? { ...st, x: pt[0], y: pt[1] } : null;
      }).filter(Boolean) as Array<{ lon: number; lat: number; region: string; x: number; y: number }>,
    [projection]
  );

  // Mesh connections for wartime ground backup mode
  const meshEdges = useMemo(() => {
    if (mode !== "mesh_backup") return [];
    const edges: Array<{ x1: number; y1: number; x2: number; y2: number }> = [];
    for (let i = 0; i < projectedStations.length; i++) {
      for (let j = i + 1; j < projectedStations.length; j++) {
        const a = projectedStations[i];
        const b = projectedStations[j];
        const dist = Math.hypot(a.x - b.x, a.y - b.y);
        if (dist < 62) {
          edges.push({ x1: a.x, y1: a.y, x2: b.x, y2: b.y });
        }
      }
    }
    return edges;
  }, [mode, projectedStations]);

  const radarAngle = (frame * 2.4) % 360;
  const centerPt = projection([120.95, 23.75]) ?? [width / 2, height / 2];

  return (
    <svg width={width} height={height} viewBox={`0 0 ${width} ${height}`} style={{ display: "block" }}>
      <defs>
        <radialGradient id="twOceanGlow" cx="50%" cy="50%" r="55%">
          <stop offset="0%" stopColor="#0F1F38" stopOpacity="0.6" />
          <stop offset="100%" stopColor="#06090F" stopOpacity="0.1" />
        </radialGradient>
        <radialGradient id="redZoneGrad" cx="50%" cy="50%" r="50%">
          <stop offset="0%" stopColor={THEME.crimson} stopOpacity="0.48" />
          <stop offset="100%" stopColor={THEME.crimson} stopOpacity="0.0" />
        </radialGradient>
      </defs>

      {/* Ocean backdrop + coordinate rings */}
      <rect width={width} height={height} fill="url(#twOceanGlow)" />
      {[95, 190, 285].map((rad) => (
        <circle
          key={rad}
          cx={centerPt[0]}
          cy={centerPt[1]}
          r={rad}
          fill="none"
          stroke="rgba(6, 182, 212, 0.14)"
          strokeDasharray="5 6"
          strokeWidth={1}
        />
      ))}

      {/* Radar sweep line */}
      <g transform={`translate(${centerPt[0]}, ${centerPt[1]}) rotate(${radarAngle})`}>
        <line x1={0} y1={0} x2={310} y2={0} stroke="rgba(239, 68, 68, 0.28)" strokeWidth={2} />
      </g>

      {/* Neighboring landmass silhouettes (dim) */}
      {neighbors.map((f, i) => {
        const d = pathGen(f as never);
        if (!d) return null;
        return <path key={`nb-${i}`} d={d} fill="#0E1420" stroke="#1E293B" strokeWidth={0.8} opacity={0.7} />;
      })}

      {/* Taiwan Island 10m Vector */}
      {(() => {
        const d = pathGen(taiwanFeature as never);
        if (!d) return null;
        return (
          <>
            <path d={d} fill="#152338" stroke="#38BDF8" strokeWidth={1.6} />
            <path d={d} fill="none" stroke="rgba(56,189,248,0.22)" strokeWidth={5} />
          </>
        );
      })()}

      {/* Potential Red Landing Beach Hazard Zones */}
      {RED_BEACHES.map((bz, idx) => {
        const pt = projection([bz.lon, bz.lat]);
        if (!pt) return null;
        const [bx, by] = pt;
        return (
          <g key={`bz-${idx}`}>
            <circle cx={bx} cy={by} r={bz.r * 1.4} fill="url(#redZoneGrad)" />
            <circle
              cx={bx}
              cy={by}
              r={bz.r}
              fill="none"
              stroke={THEME.crimson}
              strokeWidth={1.6}
              strokeDasharray="4 3"
              opacity={0.85}
            />
          </g>
        );
      })}

      {/* Wartime Ground Mesh Connections */}
      {mode === "mesh_backup" && (
        <g>
          {meshEdges.map((e, i) => (
            <line
              key={`edge-${i}`}
              x1={e.x1}
              y1={e.y1}
              x2={e.x2}
              y2={e.y2}
              stroke={THEME.amber}
              strokeWidth={1.5}
              strokeDasharray="4 3"
              opacity={0.65}
            />
          ))}
        </g>
      )}

      {/* 47 Red GNSS Station Pulse Nodes */}
      {projectedStations.slice(0, visibleCount).map((st, idx) => {
        const dotScale = spring({
          frame: Math.max(0, frame - idx * 0.6),
          fps,
          config: { damping: 16, stiffness: 200 },
        });
        return (
          <g key={`st-${idx}`}>
            {idx % 4 === 0 && (
              <circle
                cx={st.x}
                cy={st.y}
                r={ringR * 0.72}
                fill="none"
                stroke={mode === "mesh_backup" ? THEME.amber : THEME.crimson}
                strokeWidth={1.4}
                opacity={ringOp}
              />
            )}
            <circle
              cx={st.x}
              cy={st.y}
              r={4.2 * dotScale}
              fill={mode === "mesh_backup" ? THEME.amber : THEME.crimson}
              stroke="#070A0F"
              strokeWidth={1.2}
            />
          </g>
        );
      })}

      {/* Callout Annotations for the 3 Major Coastal Overlap Zones */}
      {RED_BEACHES.map((bz, idx) => {
        const pt = projection([bz.lon, bz.lat]);
        if (!pt) return null;
        const [bx, by] = pt;
        const lx = bx + bz.dx;
        const ly = by + bz.dy;
        const boxW = 240;
        const boxX = bz.dx < 0 ? lx : lx;
        const anchorX = bz.dx < 0 ? lx + boxW : lx;

        return (
          <g key={`lbl-${idx}`}>
            <line x1={bx} y1={by} x2={anchorX} y2={ly + 24} stroke={THEME.crimson} strokeWidth={1.5} opacity={0.88} />
            <rect
              x={boxX}
              y={ly}
              width={boxW}
              height={50}
              rx={7}
              fill="rgba(7, 10, 15, 0.92)"
              stroke={THEME.crimson}
              strokeWidth={1.3}
            />
            <text x={boxX + 12} y={ly + 21} fill={THEME.textPrimary} fontFamily={FONT_SANS} fontSize={15} fontWeight={800}>
              {bz.name}
            </text>
            <text x={boxX + 12} y={ly + 40} fill={THEME.orange} fontFamily={FONT_MONO} fontSize={13} fontWeight={700}>
              {bz.sub}
            </text>
          </g>
        );
      })}
    </svg>
  );
};
