import React from "react";
import {
  AbsoluteFill,
  Img,
  Sequence,
  interpolate,
  spring,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import {
  CalloutPill,
  CinemaFrame,
  HudTitleBlock,
  MapPin,
  ProgressiveCardStack,
  RealClipFrame,
  SceneWindow,
  TacticalBackdrop,
} from "../components/SharedHud";
import { FONT_MONO, FONT_SANS, FONT_SIZE, LAYOUT, THEME } from "../theme";

// Exact projected coordinates from map_coords.json (florida_cuba 1920x1080)
const MIAMI = { x: 991.9, y: 357.8 };
const KEY_WEST = { x: 827.5, y: 495.8 };
const HAVANA = { x: 767.6, y: 656.3 };

const S01RadarMap: React.FC<{ durationFrames: number }> = ({ durationFrames }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = Math.max(0, Math.min(1, frame / Math.max(1, durationFrames - 1)));
  const scale = interpolate(t, [0, 0.5, 1], [1.02, 1.08, 1.13]);
  const sweepDeg = (frame * 5.2) % 360;
  const routeProg = interpolate(frame, [10, 58], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  const cardPop = spring({ frame: Math.max(0, frame - 14), fps, config: { damping: 18, stiffness: 160 } });

  const jetX = interpolate(routeProg, [0, 1], [KEY_WEST.x + 120, HAVANA.x]);
  const jetY = interpolate(routeProg, [0, 1], [KEY_WEST.y - 80, HAVANA.y]);

  return (
    <AbsoluteFill style={{ backgroundColor: THEME.bg, overflow: "hidden" }}>
      <div
        style={{
          position: "absolute",
          inset: 0,
          transform: `scale(${scale})`,
          transformOrigin: "45% 56%",
        }}
      >
        <Img
          src={staticFile("cuba-airstrike/maps/map_florida_cuba.png")}
          style={{ width: "100%", height: "100%", objectFit: "cover" }}
        />
        <div
          style={{
            position: "absolute",
            inset: 0,
            background:
              "radial-gradient(circle at 42% 58%, rgba(5,11,22,0.12) 0%, rgba(5,11,22,0.72) 82%)",
          }}
        />

        {/* Tactical Radar Sweep & Trajectory SVG (no text inside SVG!) */}
        <svg width={1920} height={1080} style={{ position: "absolute", inset: 0 }}>
          {/* Concentric radar rings centered on Havana */}
          {[90, 180, 270].map((r) => (
            <circle
              key={r}
              cx={HAVANA.x}
              cy={HAVANA.y}
              r={r}
              fill="none"
              stroke={THEME.radar}
              strokeOpacity={0.35}
              strokeWidth={2.5}
              strokeDasharray="10 10"
            />
          ))}
          {/* Rotating radar wedge */}
          <g transform={`translate(${HAVANA.x}, ${HAVANA.y}) rotate(${sweepDeg})`}>
            <path
              d="M 0 0 L 270 0 A 270 270 0 0 1 234 135 Z"
              fill={THEME.radar}
              fillOpacity={0.22}
            />
            <line x1={0} y1={0} x2={270} y2={0} stroke={THEME.radar} strokeWidth={4} />
          </g>
          {/* 90-mile dashed vector line from Key West to Havana */}
          <line
            x1={KEY_WEST.x}
            y1={KEY_WEST.y}
            x2={interpolate(routeProg, [0, 1], [KEY_WEST.x, HAVANA.x])}
            y2={interpolate(routeProg, [0, 1], [KEY_WEST.y, HAVANA.y])}
            stroke={THEME.amberSoft}
            strokeWidth={6}
            strokeDasharray="16 10"
          />
          {/* Subtle F-35 vector chevron advancing toward Havana */}
          <g transform={`translate(${jetX}, ${jetY}) rotate(148)`}>
            <polygon
              points="0,-20 15,16 0,8 -15,16"
              fill={THEME.text}
              stroke={THEME.radar}
              strokeWidth={3}
            />
          </g>
        </svg>

        <MapPin x={MIAMI.x} y={MIAMI.y} label="美國 佛羅里達" color={THEME.cyan} pulse={false} labelOffsetX={-295} labelOffsetY={-26} />
        <MapPin x={HAVANA.x} y={HAVANA.y} label="古巴 哈瓦那港" color={THEME.radar} pulse={true} labelOffsetX={28} labelOffsetY={-22} />
      </div>

      {/* Right-side hero telemetry card */}
      <div
        style={{
          position: "absolute",
          right: LAYOUT.padX,
          top: 150,
          opacity: cardPop,
          transform: `translateY(${interpolate(cardPop, [0, 1], [24, 0])}px)`,
          padding: "30px 42px",
          borderRadius: 24,
          backgroundColor: THEME.surfaceStrong,
          border: `3px solid ${THEME.radar}`,
          boxShadow: `0 18px 50px rgba(0,0,0,0.75), 0 0 36px ${THEME.radar}33`,
          display: "flex",
          flexDirection: "column",
          gap: 14,
          zIndex: 35,
        }}
      >
        <div
          style={{
            fontFamily: FONT_MONO,
            fontSize: FONT_SIZE.body,
            fontWeight: 700,
            color: THEME.radarSoft,
            letterSpacing: "0.06em",
          }}
        >
          2026 / 12 / 28 · F-35 空襲
        </div>
        <div
          style={{
            fontFamily: FONT_SANS,
            fontSize: FONT_SIZE.heroMetric,
            fontWeight: 900,
            color: THEME.amberSoft,
            lineHeight: 1.0,
          }}
        >
          90 英里
        </div>
        <div
          style={{
            fontFamily: FONT_SANS,
            fontSize: FONT_SIZE.cardTitle,
            fontWeight: 800,
            color: THEME.text,
          }}
        >
          距離佛羅里達僅一步之遙
        </div>
      </div>

      <CalloutPill text="距離佛州僅 90 英里" accent={THEME.radar} />
    </AbsoluteFill>
  );
};

const S03CalendarLocks: React.FC<{ durationFrames: number }> = ({ durationFrames }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = frame / Math.max(1, durationFrames - 1);
  const calPop = spring({ frame, fps, config: { damping: 16, stiffness: 150 } });
  const unlockedCount = Math.min(5, Math.floor(t * 6.5) + 1);

  const lockLabels = [
    "01 國會窗口",
    "02 海岸地產",
    "03 大國威懾",
    "04 內政公關",
    "05 軍方密約",
  ];

  return (
    <AbsoluteFill>
      <TacticalBackdrop accent={THEME.radar} />
      <HudTitleBlock title="為什麼偏偏挑在聖誕節後這週？" subtitle="跳過官方說詞，拆解 5 個隱藏盤算" accent={THEME.amberSoft} />

      <div
        style={{
          position: "absolute",
          top: 280,
          left: LAYOUT.padX,
          right: LAYOUT.padX,
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          gap: 56,
        }}
      >
        {/* Left: Giant 12/28 Calendar Card */}
        <div
          style={{
            width: 560,
            borderRadius: 28,
            overflow: "hidden",
            backgroundColor: THEME.surfaceStrong,
            border: `4px solid ${THEME.radar}`,
            boxShadow: `0 24px 60px rgba(0,0,0,0.7), 0 0 40px ${THEME.radar}44`,
            transform: `scale(${interpolate(calPop, [0, 1], [0.88, 1])})`,
            opacity: calPop,
            flexShrink: 0,
          }}
        >
          <div
            style={{
              backgroundColor: THEME.radar,
              padding: "22px 36px",
              fontFamily: FONT_MONO,
              fontSize: FONT_SIZE.cardTitle,
              fontWeight: 900,
              color: "#FFFFFF",
              textAlign: "center",
              letterSpacing: "0.08em",
            }}
          >
            2026 DECEMBER
          </div>
          <div
            style={{
              padding: "42px 36px",
              display: "flex",
              flexDirection: "column",
              alignItems: "center",
              gap: 16,
            }}
          >
            <div
              style={{
                fontFamily: FONT_MONO,
                fontSize: 164,
                fontWeight: 900,
                color: THEME.text,
                lineHeight: 0.95,
              }}
            >
              28
            </div>
            <div
              style={{
                fontFamily: FONT_SANS,
                fontSize: FONT_SIZE.cardTitle,
                fontWeight: 800,
                color: THEME.amberSoft,
              }}
            >
              歐美政壇最安靜的空檔
            </div>
          </div>
        </div>

        {/* Right: 5 Tactical Lock Targets */}
        <div style={{ flex: 1, display: "flex", flexDirection: "column", gap: 18 }}>
          {lockLabels.map((lbl, idx) => {
            const active = idx < unlockedCount;
            const isNewest = idx === unlockedCount - 1;
            return (
              <div
                key={lbl}
                style={{
                  padding: "18px 32px",
                  borderRadius: 18,
                  backgroundColor: isNewest ? "rgba(255, 90, 31, 0.22)" : "rgba(11, 22, 41, 0.88)",
                  border: `3px solid ${active ? (isNewest ? THEME.radar : THEME.cyan) : "rgba(148,163,184,0.22)"}`,
                  opacity: active ? 1 : 0.35,
                  transform: `translateX(${active ? 0 : 28}px)`,
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "space-between",
                }}
              >
                <span
                  style={{
                    fontFamily: FONT_SANS,
                    fontSize: FONT_SIZE.cardTitle,
                    fontWeight: 800,
                    color: THEME.text,
                  }}
                >
                  {lbl}
                </span>
                <span
                  style={{
                    fontFamily: FONT_MONO,
                    fontSize: FONT_SIZE.badge,
                    fontWeight: 800,
                    color: active ? (isNewest ? THEME.amberSoft : THEME.cyan) : THEME.slate,
                  }}
                >
                  {active ? "LOCKED" : "SCAN"}
                </span>
              </div>
            );
          })}
        </div>
      </div>
    </AbsoluteFill>
  );
};

export const Scene1Hook: React.FC<{ scenes: Record<string, SceneWindow> }> = ({ scenes }) => {
  const s01 = scenes.s01;
  const s02 = scenes.s02;
  const s03 = scenes.s03;

  return (
    <AbsoluteFill>
      <Sequence from={0} durationInFrames={s02.localStart}>
        <S01RadarMap durationFrames={s02.localStart} />
      </Sequence>
      <Sequence from={s02.localStart} durationInFrames={s03.localStart - s02.localStart}>
        <CinemaFrame
          src="cuba-airstrike/broll/s02_havana_blackout.png"
          durationFrames={s03.localStart - s02.localStart}
          motion="pan_right"
          callout="供電都快斷的國家"
          accent={THEME.amber}
        >
          <div
            style={{
              position: "absolute",
              right: LAYOUT.padX,
              top: 108,
              padding: "16px 30px",
              borderRadius: 16,
              backgroundColor: "rgba(5,11,22,0.88)",
              border: `3px solid ${THEME.red}`,
              fontFamily: FONT_SANS,
              fontSize: FONT_SIZE.cardTitle,
              fontWeight: 800,
              color: THEME.amberSoft,
            }}
          >
            全國電網瀕臨崩潰
          </div>
        </CinemaFrame>
      </Sequence>
      <Sequence from={s03.localStart} durationInFrames={s03.durationFrames + 30}>
        <S03CalendarLocks durationFrames={s03.durationFrames + 10} />
      </Sequence>
    </AbsoluteFill>
  );
};

const S04NetworkMap: React.FC<{ durationFrames: number }> = ({ durationFrames }) => {
  const frame = useCurrentFrame();
  const t = Math.max(0, Math.min(1, frame / Math.max(1, durationFrames - 1)));
  const activeIdx = Math.min(2, Math.floor(t * 3.1));

  return (
    <AbsoluteFill style={{ backgroundColor: THEME.bg }}>
      <Img
        src={staticFile("cuba-airstrike/maps/map_florida_cuba.png")}
        style={{
          width: "100%",
          height: "100%",
          objectFit: "cover",
          opacity: 0.38,
          transform: `scale(${interpolate(t, [0, 1], [1.08, 1.02])})`,
        }}
      />
      <div
        style={{
          position: "absolute",
          inset: 0,
          background: "linear-gradient(180deg, rgba(5,11,22,0.72) 0%, rgba(5,11,22,0.62) 55%, rgba(5,11,22,0.92) 100%)",
        }}
      />

      <HudTitleBlock title="絕非突發軍事行動" subtitle="四條暗線交織的戰略佈局" accent={THEME.cyan} />

      {/* Tactical network SVG connecting 4 nodes on left half */}
      <svg width={1920} height={1080} style={{ position: "absolute", inset: 0 }}>
        <line x1={320} y1={420} x2={760} y2={390} stroke={THEME.cyan} strokeWidth={5} strokeDasharray="14 10" strokeOpacity={0.85} />
        <line x1={320} y1={420} x2={460} y2={680} stroke={THEME.amber} strokeWidth={5} strokeDasharray="14 10" strokeOpacity={0.85} />
        <line x1={760} y1={390} x2={820} y2={680} stroke={THEME.radar} strokeWidth={5} strokeDasharray="14 10" strokeOpacity={0.85} />
        <line x1={460} y1={680} x2={820} y2={680} stroke={THEME.emerald} strokeWidth={5} strokeDasharray="14 10" strokeOpacity={0.85} />
        <line x1={320} y1={420} x2={820} y2={680} stroke={THEME.radar} strokeWidth={4} strokeOpacity={0.55} />
      </svg>

      <MapPin x={320} y={420} label="美國內政時程" color={THEME.cyan} labelOffsetX={24} labelOffsetY={-26} />
      <MapPin x={760} y={390} label="加勒比海地產" color={THEME.amber} labelOffsetX={24} labelOffsetY={-26} />
      <MapPin x={460} y={680} label="大國地緣威懾" color={THEME.radar} labelOffsetX={24} labelOffsetY={-26} />
      <MapPin x={820} y={680} label="古巴軍方密約" color={THEME.emerald} labelOffsetX={24} labelOffsetY={-26} />

      <ProgressiveCardStack
        items={[
          { label: "政治與房地產盤算", color: THEME.amber },
          { label: "美中俄地緣威懾", color: THEME.cyan },
          { label: "軍方財團密約施壓", color: THEME.radar },
        ]}
        activeIndex={activeIdx}
        style={{ position: "absolute", right: LAYOUT.padX, top: 320 }}
      />
    </AbsoluteFill>
  );
};

const S04aTimelinePullback: React.FC<{ durationFrames: number }> = ({ durationFrames }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = Math.max(0, Math.min(1, frame / Math.max(1, durationFrames - 1)));
  const pop = spring({ frame, fps, config: { damping: 16, stiffness: 160 } });
  const barW = interpolate(t, [0, 0.85], [18, 100], { extrapolateRight: "clamp" });

  return (
    <AbsoluteFill>
      <TacticalBackdrop accent={THEME.cyan} />
      <HudTitleBlock title="拉開時間軸：絕非突發事件" subtitle="12 月 28 日的空襲，只是冰山浮出水面的瞬間" accent={THEME.amberSoft} />
      <div
        style={{
          position: "absolute",
          top: 320,
          left: LAYOUT.padX,
          right: LAYOUT.padX,
          padding: "46px 56px",
          borderRadius: 28,
          backgroundColor: THEME.surfaceStrong,
          border: `3.5px solid ${THEME.cyan}`,
          boxShadow: `0 22px 58px rgba(0,0,0,0.72), 0 0 36px ${THEME.cyan}33`,
          opacity: pop,
          transform: `scale(${interpolate(pop, [0, 1], [0.92, 1])})`,
        }}
      >
        <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 28 }}>
          <span style={{ fontFamily: FONT_MONO, fontSize: FONT_SIZE.cardTitle, fontWeight: 900, color: THEME.cyan }}>
            2026 年初 · 能源封鎖
          </span>
          <span style={{ fontFamily: FONT_MONO, fontSize: FONT_SIZE.cardTitle, fontWeight: 900, color: THEME.amberSoft }}>
            12 月中 · 半導體與中東緊張
          </span>
          <span style={{ fontFamily: FONT_MONO, fontSize: FONT_SIZE.cardTitle, fontWeight: 900, color: THEME.radar }}>
            12/28 · 哈瓦那空襲
          </span>
        </div>
        <div style={{ height: 22, borderRadius: 11, backgroundColor: "rgba(148,163,184,0.22)", overflow: "hidden" }}>
          <div
            style={{
              height: "100%",
              width: `${barW}%`,
              background: `linear-gradient(90deg, ${THEME.cyan}, ${THEME.amber}, ${THEME.radar})`,
              boxShadow: `0 0 24px ${THEME.radar}`,
            }}
          />
        </div>
      </div>
    </AbsoluteFill>
  );
};

export const Scene2Intro: React.FC<{ scenes: Record<string, SceneWindow> }> = ({ scenes }) => {
  const s04a = scenes.s04a;
  const s04b = scenes.s04b;
  const s05 = scenes.s05;

  return (
    <AbsoluteFill>
      <Sequence from={0} durationInFrames={s04b.localStart}>
        <S04aTimelinePullback durationFrames={s04b.localStart} />
      </Sequence>
      <Sequence from={s04b.localStart} durationInFrames={s05.localStart - s04b.localStart}>
        <S04NetworkMap durationFrames={s05.localStart - s04b.localStart} />
      </Sequence>
      <Sequence from={s05.localStart} durationInFrames={s05.durationFrames + 30}>
        <CinemaFrame
          src="cuba-airstrike/broll/s05_dc_twilight.png"
          durationFrames={s05.durationFrames + 15}
          motion="slow_zoom_in"
          callout="關鍵在華盛頓特區"
          accent={THEME.cyan}
        >
          <div
            style={{
              position: "absolute",
              right: LAYOUT.padX,
              top: 160,
              width: 680,
              zIndex: 30,
            }}
          >
            <RealClipFrame
              src="cuba-airstrike/clips/clip_capitol.mp4"
              sourceLabel="實景空拍 · 華盛頓特區"
              loopDurationFrames={210}
              widthPct={100}
              accent={THEME.cyan}
            />
          </div>
        </CinemaFrame>
      </Sequence>
    </AbsoluteFill>
  );
};
