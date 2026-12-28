import React from "react";
import {
  AbsoluteFill,
  Audio,
  Sequence,
  interpolate,
  spring,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import timelineData from "./timeline.json";
import { ASSET_PREFIX, FONT_DISPLAY, FONT_SANS, SAFE, THEME } from "./theme";

export const WIFI7_MLO_SHORT_TOTAL_FRAMES = timelineData.totalFrames;

interface SceneTiming {
  scene: string;
  sceneId: number;
  section: string;
  text: string;
  brollFiles: string[];
  startFrame: number;
  speechStartFrame: number;
  speechEndFrame: number;
  endFrame: number;
  durationInFrames: number;
  durationSec: number;
}

interface SubtitleCue {
  index: number;
  sceneId: number;
  text: string;
  startFrame: number;
  endFrame: number;
}

const SCENES = timelineData.scenes as unknown as SceneTiming[];
const SUBTITLES = timelineData.subtitles as unknown as SubtitleCue[];

const TopProgress: React.FC<{ label: string; accent: string; totalFrames: number }> = ({
  label,
  accent,
  totalFrames,
}) => {
  const frame = useCurrentFrame();
  const pct = Math.min(100, (frame / Math.max(1, totalFrames)) * 100);
  return (
    <>
      <div
        style={{
          position: "absolute",
          top: 0,
          left: 0,
          right: 0,
          height: 10,
          backgroundColor: "rgba(255,255,255,0.18)",
          zIndex: 90,
        }}
      >
        <div style={{ height: "100%", width: `${pct}%`, backgroundColor: accent }} />
      </div>
      <div
        style={{
          position: "absolute",
          top: SAFE.top,
          left: SAFE.left,
          display: "inline-flex",
          width: "fit-content",
          padding: "10px 26px",
          borderRadius: 999,
          backgroundColor: THEME.surfaceDark,
          border: `4px solid ${accent}`,
          color: accent,
          fontFamily: FONT_SANS,
          fontSize: 34,
          fontWeight: 900,
          boxShadow: "0 10px 26px rgba(0,0,0,0.5)",
          zIndex: 85,
        }}
      >
        {label}
      </div>
    </>
  );
};

const RFDiagram: React.FC<{ sceneId: number; progress: number; accent: string }> = ({
  sceneId,
  progress,
  accent,
}) => {
  const pulse = (Math.sin(progress * Math.PI * 6) + 1) * 0.5;
  const barMove = (progress * 100) % 100;

  if (sceneId === 1) {
    // Live Gaming Ping Spike & Signal Drop Card
    const bars = [22, 26, 20, 34, 88, 95, 76, 98, 82, 40, 92, 96];
    return (
      <div
        style={{
          width: "100%",
          height: 580,
          borderRadius: 30,
          border: `5px solid ${accent}88`,
          background: "linear-gradient(160deg, #0B152A 0%, #050A16 100%)",
          padding: 40,
          display: "flex",
          flexDirection: "column",
          justifyContent: "space-between",
          boxShadow: "0 20px 52px rgba(0,0,0,0.65)",
          boxSizing: "border-box",
        }}
      >
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
          <div style={{ fontFamily: FONT_SANS, fontSize: 38, fontWeight: 900, color: "#94A3B8" }}>
            Wi-Fi 7 延遲監控
          </div>
          <div
            style={{
              display: "inline-flex",
              width: "fit-content",
              padding: "8px 22px",
              borderRadius: 999,
              backgroundColor: THEME.crimson,
              color: "#FFFFFF",
              fontFamily: FONT_SANS,
              fontSize: 34,
              fontWeight: 900,
              opacity: 0.75 + 0.25 * pulse,
            }}
          >
            {Math.round(140 + 180 * pulse)} ms 爆延遲
          </div>
        </div>
        <div style={{ display: "flex", alignItems: "flex-end", gap: 16, height: 310, paddingTop: 20 }}>
          {bars.map((h, i) => {
            const active = i <= Math.floor(progress * bars.length) + 1;
            const bad = h > 60;
            return (
              <div
                key={i}
                style={{
                  flex: 1,
                  height: `${active ? h : 14}%`,
                  borderRadius: "12px 12px 4px 4px",
                  backgroundColor: !active
                    ? "rgba(255,255,255,0.12)"
                    : bad
                    ? THEME.crimson
                    : THEME.emerald,
                  boxShadow: active && bad ? `0 0 22px ${THEME.crimson}99` : "none",
                }}
              />
            );
          })}
        </div>
        <div style={{ display: "flex", justifyContent: "space-between", fontFamily: FONT_SANS, fontSize: 32, color: "#CBD5E1", fontWeight: 700 }}>
          <span>客廳 12 ms</span>
          <span style={{ color: THEME.crimson }}>→ 房間 320 ms 卡頓</span>
        </div>
      </div>
    );
  }

  if (sceneId === 2 || sceneId === 3) {
    // 3 Parallel Wireless Frequency Highway Lanes (Single-Lane vs MLO Multi-Link)
    const isMlo = sceneId === 3;
    const lanes = [
      { label: "2.4 GHz", desc: "穿牆強・擁擠", color: "#F59E0B", active: isMlo || true, congested: !isMlo },
      { label: "5 GHz", desc: "速度快・短距", color: "#38BDF8", active: isMlo, congested: false },
      { label: "6 GHz", desc: "超寬頻・最空", color: "#34D399", active: isMlo, congested: false },
    ];
    return (
      <div
        style={{
          width: "100%",
          height: 580,
          borderRadius: 30,
          border: `5px solid ${accent}88`,
          background: "linear-gradient(160deg, #091326 0%, #050914 100%)",
          padding: 36,
          display: "flex",
          flexDirection: "column",
          justifyContent: "space-between",
          boxShadow: "0 20px 52px rgba(0,0,0,0.65)",
          boxSizing: "border-box",
        }}
      >
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
          <div style={{ fontFamily: FONT_SANS, fontSize: 38, fontWeight: 900, color: "#FFFFFF" }}>
            {isMlo ? "MLD 調度：三路同時飆" : "舊架構：永遠只能選 1 條"}
          </div>
          <div
            style={{
              display: "inline-flex",
              width: "fit-content",
              padding: "6px 20px",
              borderRadius: 999,
              backgroundColor: isMlo ? THEME.emerald : THEME.crimson,
              color: THEME.ink,
              fontFamily: FONT_SANS,
              fontSize: 32,
              fontWeight: 900,
            }}
          >
            {isMlo ? "MLO ON" : "單選題"}
          </div>
        </div>
        <div style={{ display: "flex", flexDirection: "column", gap: 26 }}>
          {lanes.map((ln, idx) => (
            <div
              key={ln.label}
              style={{
                position: "relative",
                height: 112,
                borderRadius: 20,
                backgroundColor: ln.active ? "rgba(255,255,255,0.08)" : "rgba(255,255,255,0.03)",
                border: `4px solid ${ln.active ? ln.color : "rgba(255,255,255,0.14)"}`,
                opacity: ln.active ? 1 : 0.42,
                display: "flex",
                alignItems: "center",
                padding: "0 24px",
                overflow: "hidden",
              }}
            >
              <div style={{ zIndex: 2, minWidth: 165 }}>
                <div style={{ fontFamily: FONT_SANS, fontSize: 38, fontWeight: 900, color: ln.color }}>
                  {ln.label}
                </div>
                <div style={{ fontFamily: FONT_SANS, fontSize: 28, fontWeight: 700, color: "#CBD5E1" }}>
                  {ln.desc}
                </div>
              </div>
              {/* Moving data packets */}
              {ln.active &&
                [0, 32, 64].map((offset) => {
                  const speed = ln.congested ? 0.35 : 1.0 + idx * 0.2;
                  const xPct = (barMove * speed + offset) % 95;
                  return (
                    <div
                      key={offset}
                      style={{
                        position: "absolute",
                        left: `${28 + xPct * 0.68}%`,
                        width: ln.congested ? 56 : 74,
                        height: 36,
                        borderRadius: 10,
                        backgroundColor: ln.color,
                        boxShadow: `0 0 18px ${ln.color}AA`,
                      }}
                    />
                  );
                })}
              {!ln.active && (
                <div style={{ marginLeft: "auto", fontFamily: FONT_SANS, fontSize: 34, fontWeight: 900, color: "#94A3B8" }}>
                  閒置浪費
                </div>
              )}
            </div>
          ))}
        </div>
      </div>
    );
  }

  if (sceneId === 4) {
    // Antenna Self-Interference (5GHz Tx drowning 6GHz Rx)
    return (
      <div
        style={{
          width: "100%",
          height: 580,
          borderRadius: 30,
          border: `5px solid ${THEME.rose}99`,
          background: "linear-gradient(160deg, #160A18 0%, #050914 100%)",
          padding: 36,
          display: "flex",
          flexDirection: "column",
          justifyContent: "space-between",
          boxShadow: "0 20px 52px rgba(0,0,0,0.65)",
          boxSizing: "border-box",
          position: "relative",
          overflow: "hidden",
        }}
      >
        <div style={{ fontFamily: FONT_SANS, fontSize: 38, fontWeight: 900, color: THEME.rose }}>
          ⚠ 手機內部天線自我干擾 (Self-Interference)
        </div>
        <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", position: "relative", height: 320 }}>
          {/* Left 5GHz Tx */}
          <div
            style={{
              width: 245,
              height: 220,
              borderRadius: 24,
              backgroundColor: "rgba(239,68,68,0.18)",
              border: `5px solid ${THEME.crimson}`,
              display: "flex",
              flexDirection: "column",
              alignItems: "center",
              justifyContent: "center",
              gap: 12,
              zIndex: 2,
            }}
          >
            <div style={{ fontFamily: FONT_SANS, fontSize: 48, fontWeight: 900, color: THEME.crimson }}>5 GHz</div>
            <div style={{ fontFamily: FONT_SANS, fontSize: 34, fontWeight: 900, color: "#FFFFFF" }}>全力發射 Tx</div>
            <div style={{ fontFamily: FONT_SANS, fontSize: 30, fontWeight: 700, color: "#FCA5A5" }}>高功率外洩</div>
          </div>

          {/* Center interference wave bars */}
          <div style={{ display: "flex", alignItems: "center", gap: 14, zIndex: 1 }}>
            {[0.3, 0.65, 1, 0.75, 0.4].map((sc, i) => (
              <div
                key={i}
                style={{
                  width: 14,
                  height: 70 + sc * (110 + 45 * pulse),
                  borderRadius: 99,
                  backgroundColor: i % 2 === 0 ? THEME.crimson : THEME.rose,
                  opacity: 0.45 + 0.55 * ((pulse + i * 0.2) % 1),
                }}
              />
            ))}
          </div>

          {/* Right 6GHz Rx */}
          <div
            style={{
              width: 245,
              height: 220,
              borderRadius: 24,
              backgroundColor: "rgba(56,189,248,0.14)",
              border: `5px solid ${THEME.cyan}`,
              display: "flex",
              flexDirection: "column",
              alignItems: "center",
              justifyContent: "center",
              gap: 12,
              zIndex: 2,
            }}
          >
            <div style={{ fontFamily: FONT_SANS, fontSize: 48, fontWeight: 900, color: THEME.cyan }}>6 GHz</div>
            <div style={{ fontFamily: FONT_SANS, fontSize: 34, fontWeight: 900, color: "#FFFFFF" }}>微弱接收 Rx</div>
            <div style={{ fontFamily: FONT_SANS, fontSize: 30, fontWeight: 700, color: THEME.rose }}>被蓋台干擾！</div>
          </div>
        </div>
        <div style={{ fontFamily: FONT_SANS, fontSize: 34, fontWeight: 900, color: THEME.amberBright, textAlign: "center" }}>
          結果：多數手機無法同時收發，被迫降級！
        </div>
      </div>
    );
  }

  // Scene 5: STR vs eMLSR Hardware Comparison Card
  return (
    <div
      style={{
        width: "100%",
        height: 580,
        borderRadius: 30,
        border: `5px solid ${THEME.emerald}99`,
        background: "linear-gradient(160deg, #071923 0%, #050914 100%)",
        padding: 36,
        display: "flex",
        flexDirection: "column",
        justifyContent: "space-between",
        boxShadow: "0 20px 52px rgba(0,0,0,0.65)",
        boxSizing: "border-box",
      }}
    >
      <div style={{ fontFamily: FONT_SANS, fontSize: 40, fontWeight: 900, color: "#FFFFFF", textAlign: "center" }}>
        兩種 MLO 硬體架構對決
      </div>
      <div style={{ display: "flex", gap: 24, height: 340 }}>
        <div
          style={{
            flex: 1,
            borderRadius: 24,
            backgroundColor: "rgba(52,211,153,0.14)",
            border: `5px solid ${THEME.emerald}`,
            padding: 26,
            display: "flex",
            flexDirection: "column",
            justifyContent: "space-between",
          }}
        >
          <div style={{ fontFamily: FONT_SANS, fontSize: 52, fontWeight: 900, color: THEME.emerald }}>STR</div>
          <div style={{ fontFamily: FONT_SANS, fontSize: 36, fontWeight: 900, color: "#FFFFFF" }}>真・同時收發</div>
          <div style={{ fontFamily: FONT_SANS, fontSize: 30, fontWeight: 700, color: "#CBD5E1", lineHeight: 1.4 }}>
            ✓ 頂級濾波隔離
            <br />✓ 路由器 / 旗艦款
          </div>
        </div>
        <div
          style={{
            flex: 1,
            borderRadius: 24,
            backgroundColor: "rgba(251,191,36,0.12)",
            border: `5px solid ${THEME.amberBright}`,
            padding: 26,
            display: "flex",
            flexDirection: "column",
            justifyContent: "space-between",
          }}
        >
          <div style={{ fontFamily: FONT_SANS, fontSize: 52, fontWeight: 900, color: THEME.amberBright }}>eMLSR</div>
          <div style={{ fontFamily: FONT_SANS, fontSize: 36, fontWeight: 900, color: "#FFFFFF" }}>快速切換模式</div>
          <div style={{ fontFamily: FONT_SANS, fontSize: 30, fontWeight: 700, color: "#CBD5E1", lineHeight: 1.4 }}>
            ⚡ 省電省體積
            <br />⚡ 多數手機筆電
          </div>
        </div>
      </div>
      <div style={{ fontFamily: FONT_SANS, fontSize: 34, fontWeight: 900, color: THEME.emerald, textAlign: "center" }}>
        完整版 9 分鐘拆解硬體細節與避雷清單
      </div>
    </div>
  );
};

const SubtitleOverlay: React.FC<{ frame: number }> = ({ frame }) => {
  const cue = SUBTITLES.find((s) => frame >= s.startFrame && frame <= s.endFrame);
  if (!cue) return null;
  return (
    <div
      style={{
        position: "absolute",
        left: SAFE.left,
        right: SAFE.right,
        bottom: SAFE.bottom,
        display: "flex",
        justifyContent: "center",
        zIndex: 95,
      }}
    >
      <div
        style={{
          display: "inline-flex",
          width: "fit-content",
          maxWidth: 1080 - SAFE.left - SAFE.right,
          padding: "16px 32px",
          borderRadius: 22,
          backgroundColor: "rgba(4, 9, 20, 0.94)",
          border: "3px solid rgba(255,255,255,0.22)",
          color: "#FFFFFF",
          fontFamily: FONT_SANS,
          fontSize: 48,
          fontWeight: 900,
          lineHeight: 1.25,
          textAlign: "center",
          boxShadow: "0 12px 32px rgba(0,0,0,0.65)",
        }}
      >
        {cue.text}
      </div>
    </div>
  );
};

const SceneBody: React.FC<{ scene: SceneTiming }> = ({ scene }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const pop = spring({ frame, fps, config: { damping: 14, stiffness: 150 } });
  const ty = interpolate(pop, [0, 1], [32, 0]);
  const op = interpolate(pop, [0, 1], [0.2, 1]);

  const accentMap: Record<number, string> = {
    1: THEME.crimson,
    2: THEME.amberBright,
    3: THEME.cyan,
    4: THEME.rose,
    5: THEME.emerald,
  };
  const accent = accentMap[scene.sceneId] || THEME.cyan;

  const half = Math.max(1, Math.floor(scene.durationInFrames * 0.5));

  const headlineMap: Record<number, { big: string; sub: string; cards: string[] }> = {
    1: {
      big: "換Wi-Fi 7還爆Ping？",
      sub: "花兩萬升級卻卡在房間",
      cards: ["遊戲突然飆紅 Ping", "走進房間視訊凍結"],
    },
    2: {
      big: "三條車道只能選一條",
      sub: "2.4G / 5G / 6G 過去20年限制",
      cards: ["2.4G 穿牆強但塞爆", "5G/6G 快但走不遠"],
    },
    3: {
      big: "MLO 多重連接王牌",
      sub: "跨三頻段同時飆速",
      cards: ["MLD 統一調度封包", "切頻不再斷線卡頓"],
    },
    4: {
      big: "天線太近自我干擾！",
      sub: "廠商不講的致命物理硬傷",
      cards: ["5G 發射直接灌爆 6G", "手機被迫降級假同時"],
    },
    5: {
      big: "STR vs eMLSR 真相",
      sub: "買路由器前必看避雷指南",
      cards: ["點左下角看完整拆解", "一次搞懂硬體取捨"],
    },
  };
  const info = headlineMap[scene.sceneId] || headlineMap[1];

  return (
    <AbsoluteFill
      style={{
        background: `radial-gradient(circle at 30% 18%, ${accent}26 0%, #070E20 55%, #040710 100%)`,
      }}
    >
      {/* Subtle blueprint grid */}
      <div
        style={{
          position: "absolute",
          inset: 0,
          backgroundImage:
            "linear-gradient(rgba(148,163,184,0.08) 1px, transparent 1px), linear-gradient(90deg, rgba(148,163,184,0.08) 1px, transparent 1px)",
          backgroundSize: "72px 72px",
        }}
      />

      <TopProgress label={scene.section} accent={accent} totalFrames={WIFI7_MLO_SHORT_TOTAL_FRAMES} />

      <div
        style={{
          position: "absolute",
          top: 140,
          left: SAFE.left,
          right: SAFE.right,
          display: "flex",
          flexDirection: "column",
          gap: 28,
          transform: `translateY(${ty}px)`,
          opacity: op,
        }}
      >
        <div
          style={{
            fontFamily: FONT_DISPLAY,
            fontSize: 78,
            fontWeight: 900,
            color: "#FFFFFF",
            lineHeight: 1.12,
            textShadow: "0 8px 24px rgba(0,0,0,0.65)",
          }}
        >
          {info.big}
        </div>
        <div
          style={{
            display: "inline-flex",
            width: "fit-content",
            padding: "10px 26px",
            borderRadius: 16,
            backgroundColor: accent,
            color: THEME.ink,
            fontFamily: FONT_SANS,
            fontSize: 38,
            fontWeight: 900,
          }}
        >
          {info.sub}
        </div>

        {/* Clean native Remotion RF visualization (zero baked-in captions) */}
        <RFDiagram
          sceneId={scene.sceneId}
          progress={frame / Math.max(1, scene.durationInFrames)}
          accent={accent}
        />

        {/* Two large mobile-first progressive highlight cards */}
        <div style={{ display: "flex", flexDirection: "column", gap: 18 }}>
          {info.cards.map((cardText, ci) => {
            const activeIdx = frame < half ? 0 : 1;
            const isActive = ci === activeIdx;
            return (
              <div
                key={ci}
                style={{
                  display: "flex",
                  alignItems: "center",
                  gap: 20,
                  padding: "20px 28px",
                  borderRadius: 22,
                  backgroundColor: isActive ? "rgba(15, 23, 42, 0.94)" : "rgba(15, 23, 42, 0.50)",
                  border: `4px solid ${isActive ? accent : "rgba(255,255,255,0.16)"}`,
                  opacity: isActive ? 1 : 0.45,
                  boxShadow: isActive ? `0 0 28px ${accent}44` : "none",
                }}
              >
                <div
                  style={{
                    width: 48,
                    height: 48,
                    borderRadius: 999,
                    backgroundColor: isActive ? accent : "rgba(255,255,255,0.18)",
                    color: THEME.ink,
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "center",
                    fontFamily: FONT_SANS,
                    fontSize: 32,
                    fontWeight: 900,
                    flexShrink: 0,
                  }}
                >
                  {ci + 1}
                </div>
                <div
                  style={{
                    fontFamily: FONT_SANS,
                    fontSize: 44,
                    fontWeight: 900,
                    color: "#FFFFFF",
                  }}
                >
                  {cardText}
                </div>
              </div>
            );
          })}
        </div>
      </div>

      {/* Bottom-left visual nudge on final CTA scene */}
      {scene.sceneId === 5 && (
        <div
          style={{
            position: "absolute",
            left: SAFE.left,
            bottom: 350,
            display: "inline-flex",
            width: "fit-content",
            alignItems: "center",
            gap: 14,
            padding: "14px 28px",
            borderRadius: 999,
            backgroundColor: THEME.amberBright,
            color: THEME.ink,
            fontFamily: FONT_SANS,
            fontSize: 38,
            fontWeight: 900,
            boxShadow: "0 10px 30px rgba(0,0,0,0.6)",
          }}
        >
          <span>↓ 點左下角看完整版</span>
        </div>
      )}
    </AbsoluteFill>
  );
};

export const Wifi7MloShortVideo: React.FC = () => {
  const frame = useCurrentFrame();
  const fontCss = `
    @font-face {
      font-family: 'OpenHuninn';
      src: url('${staticFile(`${ASSET_PREFIX}/fonts/jf-openhuninn-2.1.ttf`)}') format('truetype');
    }
    @font-face {
      font-family: 'GenYoMin';
      src: url('${staticFile(`${ASSET_PREFIX}/fonts/GenYoMin2TW-B.otf`)}') format('opentype');
      font-weight: bold;
    }
  `;

  return (
    <AbsoluteFill style={{ backgroundColor: THEME.bg }}>
      <style>{fontCss}</style>
      <Audio src={staticFile(`${ASSET_PREFIX}/${timelineData.audioFile}`)} />
      {SCENES.map((sc) => (
        <Sequence
          key={sc.scene}
          from={sc.startFrame}
          durationInFrames={sc.durationInFrames}
        >
          <SceneBody scene={sc} />
        </Sequence>
      ))}
      <SubtitleOverlay frame={frame} />
    </AbsoluteFill>
  );
};
