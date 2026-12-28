import React from "react";
import {
  AbsoluteFill,
  Img,
  Sequence,
  interpolate,
  staticFile,
  useCurrentFrame,
} from "remotion";
import {
  CalloutPill,
  HudTitleBlock,
  MapPin,
  ProgressiveCardStack,
  RealClipFrame,
  SceneWindow,
  TacticalBackdrop,
} from "../components/SharedHud";
import { FONT_MONO, FONT_SANS, FONT_SIZE, LAYOUT, THEME } from "../theme";

// Exact projected coordinates from map_coords.json (global_hotspots 1920x1080)
const DC = { x: 378.8, y: 481.5 };
const HAVANA_G = { x: 344.3, y: 601.6 };
const HORMUZ = { x: 1244.0, y: 577.1 };
const BEIJING = { x: 1634.4, y: 473.1 };
const MOSCOW = { x: 1123.0, y: 318.1 };

const MIAMI_F = { x: 991.9, y: 357.8 };
const HAVANA_F = { x: 767.6, y: 656.3 };

/** Scene 8 (24s): 4-phase choreography — Global Deterrence (Beijing, Moscow, Hormuz, F-35) */
const S08GlobalDeterrence: React.FC<{ durationFrames: number }> = ({ durationFrames }) => {
  const frame = useCurrentFrame();
  const t = Math.max(0, Math.min(1, frame / Math.max(1, durationFrames - 1)));

  // Phase 3 (0.54..0.80): Real Lockheed Martin F-35 takeoff clip
  if (t >= 0.54 && t < 0.80) {
    return (
      <AbsoluteFill>
        <TacticalBackdrop accent={THEME.radar} />
        <HudTitleBlock
          title="盤算三：給大國看的實彈示範"
          subtitle="自家後院精準開火，向北京與莫斯科畫出紅線"
          accent={THEME.radar}
        />
        <div
          style={{
            position: "absolute",
            top: 252,
            left: 0,
            right: 0,
            display: "flex",
            justifyContent: "center",
          }}
        >
          <RealClipFrame
            src="cuba-airstrike/clips/clip_f35.mp4"
            sourceLabel="實景影像 · 美軍 F-35 戰機"
            loopDurationFrames={240}
            widthPct={64}
            accent={THEME.radar}
          />
        </div>
        <CalloutPill text="實彈戰略威懾" accent={THEME.amberSoft} top={276} left={LAYOUT.padX} />
      </AbsoluteFill>
    );
  }

  // Phases 1, 2, and 4 on Aspect-Locked Global Strategic Map
  const showBeijingHormuz = t >= 0.24;
  const focusWestHemi = t >= 0.80;
  const beamProg = interpolate(t, [0.05, 0.35], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });

  return (
    <AbsoluteFill style={{ backgroundColor: THEME.bg }}>
      <Img
        src={staticFile("cuba-airstrike/maps/map_global_hotspots.png")}
        style={{
          width: "100%",
          height: "100%",
          objectFit: "cover",
          transform: focusWestHemi ? "scale(1.28) translate(160px, -40px)" : `scale(${interpolate(t, [0, 0.54], [1.02, 1.07])})`,
          transformOrigin: "25% 50%",
        }}
      />
      <div
        style={{
          position: "absolute",
          inset: 0,
          background: "linear-gradient(180deg, rgba(5,11,22,0.72) 0%, rgba(5,11,22,0.34) 48%, rgba(5,11,22,0.88) 100%)",
        }}
      />

      {!focusWestHemi && (
        <>
          <svg width={1920} height={1080} style={{ position: "absolute", inset: 0 }}>
            <path
              d={`M ${DC.x} ${DC.y} Q 1000 180 ${BEIJING.x} ${BEIJING.y}`}
              fill="none"
              stroke={THEME.radar}
              strokeWidth={5}
              strokeDasharray="16 10"
              strokeOpacity={beamProg}
            />
            <path
              d={`M ${DC.x} ${DC.y} Q 760 190 ${MOSCOW.x} ${MOSCOW.y}`}
              fill="none"
              stroke={THEME.amber}
              strokeWidth={4.5}
              strokeDasharray="14 10"
              strokeOpacity={beamProg}
            />
            {showBeijingHormuz && (
              <path
                d={`M ${DC.x} ${DC.y} Q 820 380 ${HORMUZ.x} ${HORMUZ.y}`}
                fill="none"
                stroke={THEME.cyan}
                strokeWidth={5}
                strokeDasharray="14 10"
              />
            )}
          </svg>
          <MapPin x={DC.x} y={DC.y} label="華盛頓" color={THEME.cyan} labelOffsetX={-170} labelOffsetY={-26} />
          <MapPin x={HAVANA_G.x} y={HAVANA_G.y} label="加勒比海" color={THEME.radar} labelOffsetX={24} labelOffsetY={-18} />
          <MapPin x={MOSCOW.x} y={MOSCOW.y} label="莫斯科" color={THEME.amber} labelOffsetX={24} labelOffsetY={-28} />
          <MapPin x={BEIJING.x} y={BEIJING.y} label="北京 · 半導體管制" color={THEME.radar} labelOffsetX={-310} labelOffsetY={-26} />
          {showBeijingHormuz && (
            <MapPin x={HORMUZ.x} y={HORMUZ.y} label="荷姆茲海峽" color={THEME.amberSoft} labelOffsetX={24} labelOffsetY={-18} />
          )}
        </>
      )}

      <HudTitleBlock
        title={focusWestHemi ? "西半球依然是美國說了算" : "盤算三：瞄準北京與莫斯科"}
        subtitle={
          focusWestHemi
            ? "不管中東與印太有多忙，後院絕不容許挑戰"
            : showBeijingHormuz
              ? "半導體出口管制 ＋ 荷姆茲海峽緊張同步升溫"
              : "三線聯動的全球大國威懾訊號"
        }
        accent={focusWestHemi ? THEME.amberSoft : THEME.radar}
      />

      {focusWestHemi && (
        <div
          style={{
            position: "absolute",
            right: LAYOUT.padX,
            top: 340,
            padding: "36px 48px",
            borderRadius: 26,
            backgroundColor: THEME.surfaceStrong,
            border: `4px solid ${THEME.amberSoft}`,
            boxShadow: `0 0 42px ${THEME.amber}44`,
          }}
        >
          <div style={{ fontFamily: FONT_SANS, fontSize: FONT_SIZE.headline, fontWeight: 900, color: THEME.amberSoft }}>
            西半球主導權
          </div>
          <div style={{ marginTop: 14, fontFamily: FONT_SANS, fontSize: FONT_SIZE.cardTitle, fontWeight: 800, color: THEME.text }}>
            實彈劃下不可跨越紅線
          </div>
        </div>
      )}
    </AbsoluteFill>
  );
};

/** Scene 9 (22s): 4-phase choreography — Political Distraction, 0 Casualties, +1% Oil, FL Voters */
const S09PoliticalOptics: React.FC<{ durationFrames: number }> = ({ durationFrames }) => {
  const frame = useCurrentFrame();
  const t = Math.max(0, Math.min(1, frame / Math.max(1, durationFrames - 1)));

  // Phase 4 (0.72..1.0): Florida Cuban-American Voter Base Map
  if (t >= 0.72) {
    return (
      <AbsoluteFill style={{ backgroundColor: THEME.bg }}>
        <Img
          src={staticFile("cuba-airstrike/maps/map_florida_cuba.png")}
          style={{ width: "100%", height: "100%", objectFit: "cover", transform: "scale(1.12)", transformOrigin: "52% 36%" }}
        />
        <div style={{ position: "absolute", inset: 0, background: "rgba(5,11,22,0.58)" }} />
        <HudTitleBlock title="盤算四：穩固佛州選民基本盤" subtitle="教科書等級的政治公關操作" accent={THEME.cyan} />
        <MapPin x={MIAMI_F.x} y={MIAMI_F.y} label="佛州邁阿密 · 古巴裔票倉" color={THEME.amberSoft} />
        <MapPin x={HAVANA_F.x} y={HAVANA_F.y} label="哈瓦那" color={THEME.radar} pulse={false} />
        <div
          style={{
            position: "absolute",
            left: LAYOUT.padX,
            top: 320,
            padding: "32px 42px",
            borderRadius: 24,
            backgroundColor: THEME.surfaceStrong,
            border: `3px solid ${THEME.cyan}`,
          }}
        >
          <div style={{ fontFamily: FONT_SANS, fontSize: FONT_SIZE.cardTitle, fontWeight: 900, color: THEME.amberSoft }}>
            霸佔 2027 開年頭條
          </div>
          <div style={{ marginTop: 14, fontFamily: FONT_SANS, fontSize: FONT_SIZE.body, fontWeight: 700, color: THEME.text }}>
            轉移期中選舉與中東戰事疲乏
          </div>
        </div>
      </AbsoluteFill>
    );
  }

  // Phases 1-3: Domestic fatigue -> 0 Casualties & +1% Oil Price Convergence Chart
  const oilProg = interpolate(t, [0.22, 0.65], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const activeIdx = t < 0.28 ? 0 : t < 0.56 ? 1 : 2;

  return (
    <AbsoluteFill>
      <TacticalBackdrop accent={THEME.cyan} />
      <HudTitleBlock
        title="盤算四：華府經典政治轉移焦點"
        subtitle="低風險、零傷亡、油價幾乎無波動的頭條操作"
        accent={THEME.amberSoft}
      />

      <div
        style={{
          position: "absolute",
          top: 280,
          left: LAYOUT.padX,
          right: LAYOUT.padX,
          display: "flex",
          gap: 44,
          alignItems: "stretch",
        }}
      >
        {/* Left: Dual Impact Gauges (0 Casualties / +1% Oil) */}
        <div style={{ flex: 1, display: "flex", flexDirection: "column", gap: 26 }}>
          <div style={{ display: "flex", gap: 26 }}>
            <div
              style={{
                flex: 1,
                padding: "30px 36px",
                borderRadius: 24,
                backgroundColor: THEME.surfaceStrong,
                border: `3px solid ${THEME.emerald}`,
              }}
            >
              <div style={{ fontFamily: FONT_SANS, fontSize: FONT_SIZE.body, fontWeight: 800, color: THEME.textMuted }}>
                美軍傷亡人數
              </div>
              <div style={{ fontFamily: FONT_MONO, fontSize: 108, fontWeight: 900, color: THEME.emerald, lineHeight: 1.05 }}>
                0
              </div>
            </div>
            <div
              style={{
                flex: 1,
                padding: "30px 36px",
                borderRadius: 24,
                backgroundColor: THEME.surfaceStrong,
                border: `3px solid ${THEME.cyan}`,
              }}
            >
              <div style={{ fontFamily: FONT_SANS, fontSize: FONT_SIZE.body, fontWeight: 800, color: THEME.textMuted }}>
                國際油價波動
              </div>
              <div style={{ fontFamily: FONT_MONO, fontSize: 108, fontWeight: 900, color: THEME.cyan, lineHeight: 1.05 }}>
                +1%
              </div>
            </div>
          </div>

          {/* Oil Price Flat Convergence Chart */}
          <div
            style={{
              padding: "28px 36px",
              borderRadius: 24,
              backgroundColor: THEME.surface,
              border: `2.5px solid ${THEME.border}`,
            }}
          >
            <div style={{ fontFamily: FONT_SANS, fontSize: FONT_SIZE.body, fontWeight: 800, color: THEME.amberSoft, marginBottom: 12 }}>
              空襲前後原油價格波動曲線（微幅收斂）
            </div>
            <svg width={880} height={180} viewBox="0 0 880 180">
              <line x1={0} y1={130} x2={880} y2={130} stroke="rgba(148,163,184,0.3)" strokeWidth={2} strokeDasharray="8 8" />
              <polyline
                fill="none"
                stroke={THEME.cyan}
                strokeWidth={6}
                strokeLinecap="round"
                strokeLinejoin="round"
                strokeDasharray="1000"
                strokeDashoffset={1000 * (1 - oilProg)}
                points="20,126 160,124 310,128 440,94 560,108 700,114 850,116"
              />
              <circle cx={440} cy={94} r={10} fill={THEME.radar} opacity={oilProg > 0.45 ? 1 : 0} />
            </svg>
          </div>
        </div>

        {/* Right: Progressive Focus Cards */}
        <ProgressiveCardStack
          items={[
            { label: "期中選舉失利與戰事疲乏", color: THEME.red },
            { label: "零傷亡且油價僅波動 1%", color: THEME.emerald },
            { label: "瞬間霸佔 2027 開年頭條", color: THEME.amber },
          ]}
          activeIndex={activeIdx}
          style={{ width: 660, justifyContent: "center" }}
        />
      </div>
    </AbsoluteFill>
  );
};

export const Scene3Act2DeterrenceOptics: React.FC<{ scenes: Record<string, SceneWindow> }> = ({ scenes }) => {
  const s08 = scenes.s08;
  const s09 = scenes.s09;

  return (
    <AbsoluteFill>
      <Sequence from={0} durationInFrames={s09.localStart}>
        <S08GlobalDeterrence durationFrames={s09.localStart} />
      </Sequence>
      <Sequence from={s09.localStart} durationInFrames={s09.durationFrames + 30}>
        <S09PoliticalOptics durationFrames={s09.durationFrames + 10} />
      </Sequence>
    </AbsoluteFill>
  );
};
