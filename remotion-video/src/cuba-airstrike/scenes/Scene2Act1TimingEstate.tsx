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

const MIAMI = { x: 991.9, y: 357.8 };
const HAVANA = { x: 767.6, y: 656.3 };

/** Scene 6 (24s): 4-phase choreography — Congress Transition Window */
const S06CongressWindow: React.FC<{ durationFrames: number }> = ({ durationFrames }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = Math.max(0, Math.min(1, frame / Math.max(1, durationFrames - 1)));

  // Phase 1 (0..0.32): Timeline countdown 12/28 -> 2027/01
  // Phase 2 (0.32..0.62): Real Capitol footage + War Powers Act alert
  // Phase 3 (0.62..1.0): Christmas quiet window -> Gate closing ("生米煮成熟飯")
  const inCapitolPhase = t >= 0.30 && t < 0.62;
  const gateClosed = t >= 0.62;
  const cursorPct = interpolate(t, [0, 0.88], [12, 92], { extrapolateRight: "clamp" });
  const activeCard = t < 0.30 ? 0 : t < 0.68 ? 1 : 2;
  const pop = spring({ frame, fps, config: { damping: 18, stiffness: 150 } });

  if (inCapitolPhase) {
    return (
      <AbsoluteFill>
        <TacticalBackdrop accent={THEME.cyan} />
        <HudTitleBlock
          title="盤算一：2027 國會換屆倒數"
          subtitle="民主黨重掌眾議院，揚言啟動戰爭權力法調查"
          accent={THEME.radar}
        />
        <div
          style={{
            position: "absolute",
            top: 256,
            left: 0,
            right: 0,
            display: "flex",
            justifyContent: "center",
          }}
        >
          <RealClipFrame
            src="cuba-airstrike/clips/clip_capitol.mp4"
            sourceLabel="實景空拍 · 華盛頓特區"
            loopDurationFrames={210}
            widthPct={64}
            accent={THEME.radar}
          />
        </div>
        <CalloutPill text="戰爭權力法嚴格調查" accent={THEME.red} top={278} left={LAYOUT.padX} />
      </AbsoluteFill>
    );
  }

  return (
    <AbsoluteFill>
      <TacticalBackdrop accent={gateClosed ? THEME.radar : THEME.cyan} />
      <HudTitleBlock
        title="盤算一：國會交接最後窗口期"
        subtitle={gateClosed ? "趁聖誕跨年空檔，關門前把生米煮成熟飯" : "2026 年 12 月 28 日 → 2027 年 1 月"}
        accent={gateClosed ? THEME.amberSoft : THEME.cyan}
      />

      {/* Timeline Track */}
      <div
        style={{
          position: "absolute",
          top: 300,
          left: LAYOUT.padX,
          right: LAYOUT.padX,
          padding: "40px 48px",
          borderRadius: 26,
          backgroundColor: THEME.surfaceStrong,
          border: `3px solid ${gateClosed ? THEME.radar : THEME.cyan}`,
          boxShadow: "0 20px 52px rgba(0,0,0,0.65)",
          opacity: pop,
        }}
      >
        <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 24 }}>
          <div style={{ fontFamily: FONT_MONO, fontSize: FONT_SIZE.cardTitle, fontWeight: 900, color: THEME.amberSoft }}>
            2026 / 12 / 28（空襲）
          </div>
          <div style={{ fontFamily: FONT_MONO, fontSize: FONT_SIZE.cardTitle, fontWeight: 900, color: THEME.red }}>
            2027 / 01（國會換屆關門）
          </div>
        </div>

        {/* Progress Bar */}
        <div
          style={{
            position: "relative",
            height: 28,
            borderRadius: 14,
            backgroundColor: "rgba(148,163,184,0.22)",
            overflow: "hidden",
          }}
        >
          <div
            style={{
              height: "100%",
              width: `${cursorPct}%`,
              background: `linear-gradient(90deg, ${THEME.cyan}, ${THEME.amber}, ${THEME.radar})`,
              boxShadow: `0 0 24px ${THEME.radar}`,
            }}
          />
        </div>

        <div style={{ display: "flex", justifyContent: "space-between", marginTop: 22 }}>
          <span style={{ fontFamily: FONT_SANS, fontSize: FONT_SIZE.body, fontWeight: 700, color: THEME.textMuted }}>
            聖誕跨年政壇空檔
          </span>
          <span style={{ fontFamily: FONT_SANS, fontSize: FONT_SIZE.body, fontWeight: 800, color: gateClosed ? THEME.amberSoft : THEME.cyan }}>
            {gateClosed ? "窗口關閉：快閃打擊已成定局" : "最後行動窗口"}
          </span>
        </div>
      </div>

      {/* Bottom Progressive 3-Card Focus (horizontal row above subtitle safe zone) */}
      <div
        style={{
          position: "absolute",
          left: LAYOUT.padX,
          right: LAYOUT.padX,
          top: 600,
          display: "flex",
          gap: 28,
        }}
      >
        {[
          { label: "2027/01 眾議院換屆", color: THEME.cyan },
          { label: "啟動戰爭權力法調查", color: THEME.red },
          { label: "關門前快閃成定局", color: THEME.amber },
        ].map((item, idx) => {
          const isActive = idx === activeCard;
          return (
            <div
              key={item.label}
              style={{
                flex: 1,
                padding: "28px 32px",
                borderRadius: 22,
                backgroundColor: isActive ? "rgba(11, 22, 41, 0.96)" : "rgba(11, 22, 41, 0.68)",
                border: `3.5px solid ${isActive ? item.color : "rgba(148,163,184,0.28)"}`,
                boxShadow: isActive ? `0 0 36px ${item.color}55` : "none",
                opacity: isActive ? 1 : 0.4,
                display: "flex",
                alignItems: "center",
                justifyContent: "center",
                gap: 16,
              }}
            >
              <div
                style={{
                  width: 16,
                  height: 16,
                  borderRadius: "50%",
                  backgroundColor: isActive ? item.color : THEME.slate,
                  flexShrink: 0,
                }}
              />
              <span style={{ fontFamily: FONT_SANS, fontSize: FONT_SIZE.cardTitle, fontWeight: 800, color: THEME.text }}>
                {item.label}
              </span>
            </div>
          );
        })}
      </div>
    </AbsoluteFill>
  );
};

/** Scene 7 (29s): 4-phase choreography — Mining Myth vs 90-Mile Tourism Real Estate */
const S07TourismEstate: React.FC<{ durationFrames: number }> = ({ durationFrames }) => {
  const frame = useCurrentFrame();
  const t = Math.max(0, Math.min(1, frame / Math.max(1, durationFrames - 1)));

  // Phase 1 (0..0.28): Aging Cuban nickel/cobalt mining crossed out
  if (t < 0.28) {
    const crossProg = interpolate(t, [0.10, 0.22], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
    return (
      <CinemaFrame
        src="cuba-airstrike/broll/s07_cuba_mining.png"
        durationFrames={Math.round(durationFrames * 0.28)}
        motion="slow_zoom_in"
        callout="盤算二：不是為了鎳礦鈷礦"
        accent={THEME.red}
        dim={0.35}
      >
        <div
          style={{
            position: "absolute",
            right: LAYOUT.padX,
            top: 260,
            padding: "36px 48px",
            borderRadius: 24,
            backgroundColor: THEME.surfaceStrong,
            border: `4px solid ${THEME.red}`,
            opacity: crossProg,
            transform: `scale(${interpolate(crossProg, [0, 1], [0.85, 1])})`,
          }}
        >
          <div style={{ fontFamily: FONT_SANS, fontSize: FONT_SIZE.headline, fontWeight: 900, color: THEME.red }}>
            ✕ 重建成本過高
          </div>
          <div style={{ marginTop: 12, fontFamily: FONT_SANS, fontSize: FONT_SIZE.cardTitle, fontWeight: 800, color: THEME.text }}>
            老舊採礦設備不堪使用
          </div>
        </div>
      </CinemaFrame>
    );
  }

  // Phase 2 (0.28..0.52): 90-mile Miami-Havana coastline map + Golden coast inset
  if (t < 0.52) {
    const lt = (t - 0.28) / 0.24;
    return (
      <AbsoluteFill style={{ backgroundColor: THEME.bg }}>
        <Img
          src={staticFile("cuba-airstrike/maps/map_florida_cuba.png")}
          style={{ width: "100%", height: "100%", objectFit: "cover", transform: `scale(${interpolate(lt, [0, 1], [1.04, 1.12])})` }}
        />
        <div style={{ position: "absolute", inset: 0, background: "rgba(5,11,22,0.52)" }} />
        <svg width={1920} height={1080} style={{ position: "absolute", inset: 0 }}>
          <line
            x1={MIAMI.x}
            y1={MIAMI.y}
            x2={HAVANA.x}
            y2={HAVANA.y}
            stroke={THEME.amberSoft}
            strokeWidth={7}
            strokeDasharray="16 10"
          />
        </svg>
        <MapPin x={MIAMI.x} y={MIAMI.y} label="邁阿密" color={THEME.cyan} />
        <MapPin x={HAVANA.x} y={HAVANA.y} label="哈瓦那海岸線" color={THEME.amberSoft} />
        <HudTitleBlock title="真正值錢的：90 英里黃金海岸線" subtitle="距離邁阿密僅一步之遙的加勒比海地段" accent={THEME.amberSoft} />
        <div
          style={{
            position: "absolute",
            right: LAYOUT.padX,
            top: 290,
            width: 640,
            height: 360,
            borderRadius: 24,
            overflow: "hidden",
            border: `4px solid ${THEME.amberSoft}`,
            boxShadow: "0 20px 50px rgba(0,0,0,0.7)",
          }}
        >
          <Img src={staticFile("cuba-airstrike/broll/s07_havana_coast.png")} style={{ width: "100%", height: "100%", objectFit: "cover" }} />
        </div>
      </AbsoluteFill>
    );
  }

  // Phase 3 (0.52..0.75): Tourism Drop -58% Chart
  if (t < 0.75) {
    const lt = (t - 0.52) / 0.23;
    const dropVal = Math.round(interpolate(lt, [0, 0.7], [0, 58], { extrapolateRight: "clamp" }));
    const bar2026H = interpolate(lt, [0, 0.7], [320, 134], { extrapolateRight: "clamp" });
    return (
      <AbsoluteFill>
        <TacticalBackdrop accent={THEME.radar} />
        <HudTitleBlock title="2026 能源封鎖重創古巴觀光" subtitle="外國觀光人數斷崖式暴跌" accent={THEME.radar} />

        <div
          style={{
            position: "absolute",
            top: 290,
            left: LAYOUT.padX,
            right: LAYOUT.padX,
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
            gap: 64,
          }}
        >
          {/* Left Hero Stat */}
          <div
            style={{
              padding: "46px 56px",
              borderRadius: 28,
              backgroundColor: THEME.surfaceStrong,
              border: `4px solid ${THEME.radar}`,
              boxShadow: `0 0 42px ${THEME.radar}44`,
            }}
          >
            <div style={{ fontFamily: FONT_SANS, fontSize: FONT_SIZE.cardTitle, fontWeight: 800, color: THEME.textMuted }}>
              外國觀光人數
            </div>
            <div style={{ fontFamily: FONT_MONO, fontSize: 132, fontWeight: 900, color: THEME.radar, lineHeight: 1.05 }}>
              -{dropVal}%
            </div>
            <div style={{ marginTop: 10, fontFamily: FONT_SANS, fontSize: FONT_SIZE.body, fontWeight: 700, color: THEME.amberSoft }}>
              舊政權財政與能源雙重見底
            </div>
          </div>

          {/* Right Bar Comparison */}
          <div
            style={{
              flex: 1,
              height: 440,
              padding: "36px 48px",
              borderRadius: 28,
              backgroundColor: THEME.surface,
              border: `3px solid ${THEME.border}`,
              display: "flex",
              alignItems: "flex-end",
              justifyContent: "space-around",
            }}
          >
            <div style={{ display: "flex", flexDirection: "column", alignItems: "center", gap: 16 }}>
              <div style={{ fontFamily: FONT_MONO, fontSize: FONT_SIZE.cardTitle, fontWeight: 900, color: THEME.cyan }}>
                100%
              </div>
              <div style={{ width: 160, height: 320, borderRadius: "16px 16px 0 0", backgroundColor: THEME.cyan }} />
              <div style={{ fontFamily: FONT_SANS, fontSize: FONT_SIZE.body, fontWeight: 800, color: THEME.text }}>
                封鎖前基準
              </div>
            </div>
            <div style={{ display: "flex", flexDirection: "column", alignItems: "center", gap: 16 }}>
              <div style={{ fontFamily: FONT_MONO, fontSize: FONT_SIZE.cardTitle, fontWeight: 900, color: THEME.radar }}>
                {100 - dropVal}%
              </div>
              <div
                style={{
                  width: 160,
                  height: bar2026H,
                  borderRadius: "16px 16px 0 0",
                  backgroundColor: THEME.radar,
                  boxShadow: `0 0 28px ${THEME.radar}88`,
                }}
              />
              <div style={{ fontFamily: FONT_SANS, fontSize: FONT_SIZE.body, fontWeight: 800, color: THEME.amberSoft }}>
                2026 能源封鎖後
              </div>
            </div>
          </div>
        </div>
      </AbsoluteFill>
    );
  }

  // Phase 4 (0.75..1.0): Real 4K Havana drone footage + 3 progressive capital cards
  const lt = (t - 0.75) / 0.25;
  const activeIdx = Math.min(2, Math.floor(lt * 3.1));
  return (
    <AbsoluteFill>
      <TacticalBackdrop accent={THEME.amber} />
      <HudTitleBlock title="美式資本眼中的加勒比海黃金地段" accent={THEME.amberSoft} />
      <div
        style={{
          position: "absolute",
          top: 230,
          left: LAYOUT.padX,
          right: LAYOUT.padX,
          display: "flex",
          alignItems: "center",
          gap: 48,
        }}
      >
        <div style={{ width: "58%" }}>
          <RealClipFrame
            src="cuba-airstrike/clips/clip_havana.mp4"
            sourceLabel="實景空拍 · 古巴哈瓦那海岸"
            loopDurationFrames={240}
            widthPct={100}
            accent={THEME.amberSoft}
          />
        </div>
        <ProgressiveCardStack
          items={[
            { label: "國際濱海渡假飯店", color: THEME.amber },
            { label: "邁阿密豪華郵輪母港", color: THEME.cyan },
            { label: "加勒比海賭場開發權", color: THEME.radar },
          ]}
          activeIndex={activeIdx}
        />
      </div>
    </AbsoluteFill>
  );
};

export const Scene2Act1TimingEstate: React.FC<{ scenes: Record<string, SceneWindow> }> = ({ scenes }) => {
  const s07 = scenes.s07;

  return (
    <AbsoluteFill>
      <Sequence from={0} durationInFrames={s07.localStart}>
        <S06CongressWindow durationFrames={s07.localStart} />
      </Sequence>
      <Sequence from={s07.localStart} durationInFrames={s07.durationFrames + 30}>
        <S07TourismEstate durationFrames={s07.durationFrames + 10} />
      </Sequence>
    </AbsoluteFill>
  );
};
