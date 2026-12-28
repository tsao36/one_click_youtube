import React from "react";
import {
  AbsoluteFill,
  Img,
  interpolate,
  spring,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import {
  HudTitleBlock,
  MapPin,
  ProgressiveCardStack,
  SceneWindow,
  TacticalBackdrop,
} from "../components/SharedHud";
import { FONT_MONO, FONT_SANS, FONT_SIZE, LAYOUT, THEME } from "../theme";

// Exact projected coordinates from map_coords.json (global_hotspots & havana_harbor)
const DC_G = { x: 378.8, y: 481.5 };
const ANKARA_G = { x: 1092.2, y: 472.9 };
const HARBOR_SITES = [
  { id: "設施 01", x: 1028.5, y: 651.8, lx: 24, ly: -26 },
  { id: "設施 02", x: 865.8, y: 344.5, lx: -195, ly: -26 },
  { id: "設施 03", x: 1199.7, y: 782.1, lx: 24, ly: -26 },
  { id: "設施 04", x: 1216.8, y: 502.8, lx: 24, ly: -26 },
];

/** Scene 10 (42.5s): 5-phase Climax — GAESA 37% Economy & Havana Harbor 4-Site Ultimatum */
export const Scene4ClimaxGaesa: React.FC<{ scenes: Record<string, SceneWindow> }> = ({ scenes }) => {
  const s10 = scenes.s10;
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const dur = Math.max(1, s10.durationFrames);
  const t = Math.max(0, Math.min(1, (frame - s10.localStart) / dur));

  // Phase 1 (0.00..0.15): Reveal #5 — Cuba's Military
  if (t < 0.15) {
    const pop = spring({ frame: Math.max(0, frame - s10.localStart), fps, config: { damping: 16, stiffness: 150 } });
    return (
      <AbsoluteFill>
        <TacticalBackdrop accent={THEME.radar} />
        <div
          style={{
            position: "absolute",
            inset: 0,
            display: "flex",
            flexDirection: "column",
            alignItems: "center",
            justifyContent: "center",
            gap: 24,
            opacity: pop,
            transform: `scale(${interpolate(pop, [0, 1], [0.9, 1])})`,
          }}
        >
          <div
            style={{
              padding: "14px 36px",
              borderRadius: 16,
              backgroundColor: `${THEME.radar}28`,
              border: `3px solid ${THEME.radar}`,
              fontFamily: FONT_MONO,
              fontSize: FONT_SIZE.cardTitle,
              fontWeight: 900,
              color: THEME.amberSoft,
            }}
          >
            最核心的第五個盤算
          </div>
          <div
            style={{
              fontFamily: FONT_SANS,
              fontSize: 96,
              fontWeight: 900,
              color: THEME.text,
              textAlign: "center",
              textShadow: `0 6px 32px ${THEME.radar}66`,
            }}
          >
            決定古巴命運的不是街頭
          </div>
          <div
            style={{
              fontFamily: FONT_SANS,
              fontSize: FONT_SIZE.headline,
              fontWeight: 900,
              color: THEME.radar,
            }}
          >
            而是古巴軍方自己
          </div>
        </div>
      </AbsoluteFill>
    );
  }

  // Phase 2 (0.15..0.30): Exile pressure to Turkey failed
  if (t < 0.30) {
    const lt = (t - 0.15) / 0.15;
    const arcProg = interpolate(lt, [0, 0.75], [0, 1], { extrapolateRight: "clamp" });
    return (
      <AbsoluteFill style={{ backgroundColor: THEME.bg }}>
        <Img
          src={staticFile("cuba-airstrike/maps/map_global_hotspots.png")}
          style={{ width: "100%", height: "100%", objectFit: "cover", opacity: 0.75 }}
        />
        <div style={{ position: "absolute", inset: 0, background: "rgba(5,11,22,0.52)" }} />
        <HudTitleBlock
          title="私下勸降流亡土耳其：宣告失敗"
          subtitle="華府曾施壓古巴高層出走安卡拉，但始終沒有成功"
          accent={THEME.amberSoft}
        />
        <svg width={1920} height={1080} style={{ position: "absolute", inset: 0 }}>
          <path
            d={`M ${DC_G.x} ${DC_G.y} Q 740 240 ${ANKARA_G.x} ${ANKARA_G.y}`}
            fill="none"
            stroke={THEME.red}
            strokeWidth={6}
            strokeDasharray="16 12"
            strokeOpacity={arcProg}
          />
        </svg>
        <MapPin x={DC_G.x} y={DC_G.y} label="華府私下施壓" color={THEME.cyan} labelOffsetX={-240} labelOffsetY={-26} />
        <MapPin x={ANKARA_G.x} y={ANKARA_G.y} label="土耳其流亡方案 ✕" color={THEME.red} labelOffsetX={24} labelOffsetY={-26} />
      </AbsoluteFill>
    );
  }

  // Phase 3 (0.30..0.56): GAESA 37% Economy Animated Donut Chart
  if (t < 0.56) {
    const lt = (t - 0.30) / 0.26;
    const pct = Math.round(interpolate(lt, [0, 0.65], [0, 37], { extrapolateRight: "clamp" }));
    const radius = 178;
    const circum = 2 * Math.PI * radius;
    const dashOffset = circum * (1 - pct / 100);
    const activeCard = lt < 0.35 ? 0 : lt < 0.7 ? 1 : 2;

    return (
      <AbsoluteFill>
        <TacticalBackdrop accent={THEME.radar} />
        <HudTitleBlock
          title="古巴真正的經濟命脈：GAESA"
          subtitle="軍方控制的商業帝國，長期掌控全國約 37% 經濟活動"
          accent={THEME.amberSoft}
        />

        <div
          style={{
            position: "absolute",
            top: 270,
            left: LAYOUT.padX,
            right: LAYOUT.padX,
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
            gap: 60,
          }}
        >
          {/* Left: Animated Donut Chart (pure SVG ring + HTML centered number!) */}
          <div
            style={{
              position: "relative",
              width: 470,
              height: 470,
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
              flexShrink: 0,
            }}
          >
            <svg width={470} height={470} viewBox="0 0 470 470" style={{ transform: "rotate(-90deg)" }}>
              <circle
                cx={235}
                cy={235}
                r={radius}
                fill="none"
                stroke="rgba(148,163,184,0.22)"
                strokeWidth={54}
              />
              <circle
                cx={235}
                cy={235}
                r={radius}
                fill="none"
                stroke={THEME.radar}
                strokeWidth={54}
                strokeDasharray={circum}
                strokeDashoffset={dashOffset}
                strokeLinecap="round"
              />
            </svg>
            <div
              style={{
                position: "absolute",
                display: "flex",
                flexDirection: "column",
                alignItems: "center",
              }}
            >
              <div style={{ fontFamily: FONT_MONO, fontSize: 112, fontWeight: 900, color: THEME.amberSoft, lineHeight: 1.0 }}>
                {pct}%
              </div>
              <div style={{ fontFamily: FONT_SANS, fontSize: FONT_SIZE.body, fontWeight: 800, color: THEME.text }}>
                全國經濟佔比
              </div>
            </div>
          </div>

          {/* Right: 3 Progressive Cards */}
          <ProgressiveCardStack
            items={[
              { label: "握有命脈的不是街頭群眾", color: THEME.cyan },
              { label: "軍方商業集團 GAESA", color: THEME.amber },
              { label: "掌控全國 37% 經濟活動", color: THEME.radar },
            ]}
            activeIndex={activeCard}
            style={{ flex: 1 }}
          />
        </div>
      </AbsoluteFill>
    );
  }

  // Phase 4 (0.56..0.78): Havana Harbor Real Satellite Map + 4 Precision Target Reticles
  if (t < 0.78) {
    const lt = (t - 0.56) / 0.22;
    const lockedCount = Math.min(4, Math.floor(lt * 5.2) + 1);
    const scale = interpolate(lt, [0, 1], [1.03, 1.12]);

    return (
      <AbsoluteFill style={{ backgroundColor: THEME.bg, overflow: "hidden" }}>
        <div
          style={{
            position: "absolute",
            inset: 0,
            transform: `scale(${scale})`,
            transformOrigin: "54% 52%",
          }}
        >
          <Img
            src={staticFile("cuba-airstrike/maps/map_havana_harbor.png")}
            style={{ width: "100%", height: "100%", objectFit: "cover" }}
          />
          <div
            style={{
              position: "absolute",
              inset: 0,
              background: "linear-gradient(180deg, rgba(5,11,22,0.72) 0%, rgba(5,11,22,0.22) 45%, rgba(5,11,22,0.88) 100%)",
            }}
          />

          <svg width={1920} height={1080} style={{ position: "absolute", inset: 0 }}>
            {HARBOR_SITES.slice(0, lockedCount).map((s) => (
              <g key={s.id}>
                <circle cx={s.x} cy={s.y} r={46} fill="none" stroke={THEME.radar} strokeWidth={4} strokeDasharray="10 8" />
                <line x1={s.x - 62} y1={s.y} x2={s.x - 22} y2={s.y} stroke={THEME.amberSoft} strokeWidth={3.5} />
                <line x1={s.x + 22} y1={s.y} x2={s.x + 62} y2={s.y} stroke={THEME.amberSoft} strokeWidth={3.5} />
                <line x1={s.x} y1={s.y - 62} x2={s.x} y2={s.y - 22} stroke={THEME.amberSoft} strokeWidth={3.5} />
                <line x1={s.x} y1={s.y + 22} x2={s.x} y2={s.y + 62} stroke={THEME.amberSoft} strokeWidth={3.5} />
              </g>
            ))}
          </svg>

          {HARBOR_SITES.slice(0, lockedCount).map((s) => (
            <MapPin
              key={s.id}
              x={s.x}
              y={s.y}
              label={`軍事倉庫 ${s.id}`}
              color={THEME.radar}
              labelOffsetX={s.lx}
              labelOffsetY={s.ly}
            />
          ))}
        </div>

        <HudTitleBlock
          title="刻意只炸哈瓦那港四座軍事倉庫"
          subtitle="不全面開戰，而是精準點穴式警告（衛星實景圖資）"
          accent={THEME.radar}
        />
      </AbsoluteFill>
    );
  }

  // Phase 5 (0.78..1.00): Unwritten Ultimatum Split Decision Card
  const lt = (t - 0.78) / 0.22;
  const rightFocus = lt >= 0.48;

  return (
    <AbsoluteFill>
      <TacticalBackdrop accent={rightFocus ? THEME.red : THEME.emerald} />
      <HudTitleBlock
        title="沒有寫在紙上的最後通牒"
        subtitle="送給古巴將領與 GAESA 高層的二選一"
        accent={THEME.amberSoft}
      />

      <div
        style={{
          position: "absolute",
          top: 290,
          left: LAYOUT.padX,
          right: LAYOUT.padX,
          display: "flex",
          gap: 44,
        }}
      >
        {/* Option A: Cooperate */}
        <div
          style={{
            flex: 1,
            padding: "46px 48px",
            borderRadius: 28,
            backgroundColor: THEME.surfaceStrong,
            border: `4px solid ${!rightFocus ? THEME.emerald : "rgba(148,163,184,0.28)"}`,
            opacity: !rightFocus ? 1 : 0.42,
            boxShadow: !rightFocus ? `0 0 44px ${THEME.emerald}44` : "none",
            display: "flex",
            flexDirection: "column",
            gap: 20,
          }}
        >
          <div style={{ fontFamily: FONT_MONO, fontSize: FONT_SIZE.body, fontWeight: 900, color: THEME.emerald }}>
            選項 A · 配合談判
          </div>
          <div style={{ fontFamily: FONT_SANS, fontSize: FONT_SIZE.headline, fontWeight: 900, color: THEME.text }}>
            出來談條件、交出高層
          </div>
          <div style={{ fontFamily: FONT_SANS, fontSize: FONT_SIZE.cardTitle, fontWeight: 800, color: THEME.emerald }}>
            → 你們的資產還能保住
          </div>
        </div>

        {/* Option B: Refuse */}
        <div
          style={{
            flex: 1,
            padding: "46px 48px",
            borderRadius: 28,
            backgroundColor: THEME.surfaceStrong,
            border: `4px solid ${rightFocus ? THEME.red : "rgba(148,163,184,0.28)"}`,
            opacity: rightFocus ? 1 : 0.42,
            boxShadow: rightFocus ? `0 0 44px ${THEME.red}55` : "none",
            display: "flex",
            flexDirection: "column",
            gap: 20,
          }}
        >
          <div style={{ fontFamily: FONT_MONO, fontSize: FONT_SIZE.body, fontWeight: 900, color: THEME.red }}>
            選項 B · 拒絕配合
          </div>
          <div style={{ fontFamily: FONT_SANS, fontSize: FONT_SIZE.headline, fontWeight: 900, color: THEME.text }}>
            下一次精準打擊目標
          </div>
          <div style={{ fontFamily: FONT_SANS, fontSize: FONT_SIZE.cardTitle, fontWeight: 800, color: THEME.amberSoft }}>
            → 直接清除軍方金庫
          </div>
        </div>
      </div>
    </AbsoluteFill>
  );
};
