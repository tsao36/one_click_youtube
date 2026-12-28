import React from "react";
import {
  AbsoluteFill,
  Sequence,
  interpolate,
  spring,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import {
  CalloutPill,
  CinemaFrame,
  HudTitleBlock,
  NeuralBackdrop,
  ProgressiveCardStack,
  RealClipFrame,
  SceneWindow,
} from "../components/SharedHud";
import { FONT_MONO, FONT_SANS, FONT_SIZE, LAYOUT, THEME } from "../theme";

export const Scene3Act1Tactile: React.FC<{
  scenes: Record<string, SceneWindow>;
}> = ({ scenes }) => {
  const s05 = scenes.s05;
  const s06 = scenes.s06;
  const s07 = scenes.s07;
  const s08 = scenes.s08;
  const s09 = scenes.s09;
  const s10 = scenes.s10;

  return (
    <AbsoluteFill>
      {s05 && (
        <Sequence from={s05.localStart} durationInFrames={s05.durationFrames + 12}>
          <ScalpReceptorHud durationFrames={s05.durationFrames} />
        </Sequence>
      )}
      {s06 && (
        <Sequence from={s06.localStart} durationInFrames={s06.durationFrames + 12}>
          <ScalpMassageBridge durationFrames={s06.durationFrames} />
        </Sequence>
      )}
      {s07 && (
        <Sequence from={s07.localStart} durationInFrames={s07.durationFrames + 12}>
          <AutonomicScaleHud durationFrames={s07.durationFrames} />
        </Sequence>
      )}
      {s08 && (
        <Sequence from={s08.localStart} durationInFrames={s08.durationFrames + 12}>
          <PhysioTelemetryHud durationFrames={s08.durationFrames} />
        </Sequence>
      )}
      {s09 && (
        <Sequence from={s09.localStart} durationInFrames={s09.durationFrames + 12}>
          <CinemaFrame
            src="haircut-sleep/broll/s09_hair_wash.png"
            durationFrames={s09.durationFrames + 12}
            motion="slow_zoom_in"
            callout="洗頭區先踩第一腳煞車"
            accent={THEME.amber}
          >
            <RisingSteamFx />
          </CinemaFrame>
        </Sequence>
      )}
      {s10 && (
        <Sequence from={s10.localStart} durationInFrames={s10.durationFrames + 22}>
          <CinemaFrame
            src="haircut-sleep/broll/s10_upright_nodding.png"
            durationFrames={s10.durationFrames + 22}
            motion="zoom_out"
            callout="坐直卻更想睡的秘密"
            accent={THEME.amber}
            nodJoltAt={0.58}
          />
        </Sequence>
      )}
    </AbsoluteFill>
  );
};

/** Scene #5: Scalp vs Palm/Face receptor density HUD */
const ScalpReceptorHud: React.FC<{ durationFrames: number }> = ({ durationFrames }) => {
  const frame = useCurrentFrame();
  const t = Math.max(0, Math.min(1, frame / Math.max(1, durationFrames)));
  const activeIdx = t < 0.36 ? 0 : t < 0.72 ? 1 : 2;

  const scalpNodes = Array.from({ length: 18 }).map((_, i) => {
    const angle = Math.PI * (0.95 + (i / 17) * 0.92);
    const rx = 185 + (i % 2) * 14;
    const ry = 180 + (i % 3) * 10;
    return {
      cx: 350 + Math.cos(angle) * rx,
      cy: 290 + Math.sin(angle) * ry,
    };
  });

  const bar1 = interpolate(t, [0.1, 0.45], [10, 62], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const bar2 = interpolate(t, [0.25, 0.65], [10, 96], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });

  return (
    <AbsoluteFill>
      <NeuralBackdrop accent={THEME.amber} warm />
      <HudTitleBlock
        title="陷阱一：頭皮的觸覺煞車"
        subtitle="佈滿密集毛囊與觸覺受器"
        accent={THEME.amber}
      />

      <div
        style={{
          position: "absolute",
          top: 280,
          left: LAYOUT.padX,
          right: LAYOUT.padX,
          display: "flex",
          alignItems: "center",
          gap: 56,
        }}
      >
        {/* Left: Stylized head profile lighting up scalp receptors */}
        <div
          style={{
            width: 720,
            height: 550,
            borderRadius: 28,
            backgroundColor: "rgba(12, 20, 38, 0.88)",
            border: "3px solid rgba(245, 158, 11, 0.45)",
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
          }}
        >
          <svg width="680" height="510" viewBox="0 0 680 510">
            {/* Minimal clean side profile silhouette */}
            <path
              d="M250,455 L250,390 C195,355 170,295 175,235 C180,145 255,95 350,95 C445,95 505,155 505,225 L525,265 C528,278 515,288 500,288 L495,315 C495,335 480,350 462,352 C455,392 420,410 385,408 L385,455"
              fill="rgba(30,41,59,0.7)"
              stroke="rgba(226,232,240,0.65)"
              strokeWidth="6"
              strokeLinejoin="round"
            />
            {/* Scalp golden nerve zone highlight */}
            <path
              d="M175,235 C180,145 255,95 350,95 C425,95 480,132 500,185"
              fill="none"
              stroke={THEME.amber}
              strokeWidth="12"
              strokeLinecap="round"
              opacity={0.75 + Math.sin(frame * 0.14) * 0.25}
            />
            {scalpNodes.map((pt, i) => {
              const show = t > i * 0.032;
              const glow = 1 + Math.sin(frame * 0.2 + i * 0.8) * 0.25;
              return (
                <g key={i} opacity={show ? 1 : 0.12}>
                  <circle cx={pt.cx} cy={pt.cy} r={14 * glow} fill={`${THEME.amber}44`} />
                  <circle cx={pt.cx} cy={pt.cy} r={7} fill={THEME.amberSoft} />
                </g>
              );
            })}
            <text
              x="350"
              y="62"
              textAnchor="middle"
              fill={THEME.amberSoft}
              fontFamily={FONT_SANS}
              fontSize="36"
              fontWeight="800"
            >
              頭皮密集毛囊受器
            </text>
          </svg>
        </div>

        {/* Right: Comparison bars + progressive cards */}
        <div style={{ flex: 1, display: "flex", flexDirection: "column", gap: 30 }}>
          <div
            style={{
              padding: "28px 34px",
              borderRadius: 24,
              backgroundColor: "rgba(15,23,42,0.88)",
              border: "3px solid rgba(148,163,184,0.28)",
              display: "flex",
              flexDirection: "column",
              gap: 22,
            }}
          >
            <div>
              <div style={{ fontFamily: FONT_SANS, fontSize: 36, fontWeight: 700, color: THEME.textMuted, marginBottom: 10 }}>
                平常接觸刺激（手掌 / 臉部）
              </div>
              <div style={{ height: 28, borderRadius: 14, backgroundColor: "rgba(255,255,255,0.08)", overflow: "hidden" }}>
                <div style={{ width: `${bar1}%`, height: "100%", borderRadius: 14, backgroundColor: THEME.cyan }} />
              </div>
            </div>
            <div>
              <div style={{ fontFamily: FONT_SANS, fontSize: 36, fontWeight: 800, color: THEME.amberSoft, marginBottom: 10 }}>
                罕見被動安撫（頭皮密集毛囊）
              </div>
              <div style={{ height: 28, borderRadius: 14, backgroundColor: "rgba(255,255,255,0.08)", overflow: "hidden" }}>
                <div style={{ width: `${bar2}%`, height: "100%", borderRadius: 14, backgroundColor: THEME.amber, boxShadow: `0 0 22px ${THEME.amber}` }} />
              </div>
            </div>
          </div>

          <ProgressiveCardStack
            items={[
              { label: "誤區：只有手掌臉部敏感", color: THEME.cyan },
              { label: "事實：頭皮佈滿密集受器", color: THEME.amber },
              { label: "平常幾乎不會有人觸碰", color: THEME.amberSoft },
            ]}
            activeIndex={activeIdx}
            accent={THEME.amber}
          />
        </div>
      </div>
    </AbsoluteFill>
  );
};

/** Scene #6: Real Salon Scissors Clip + AI Scalp Massage + Bypass Signal Wave */
const ScalpMassageBridge: React.FC<{ durationFrames: number }> = ({ durationFrames }) => {
  const frame = useCurrentFrame();
  const t = frame / Math.max(1, durationFrames);
  const showRealClip = t < 0.48;

  return (
    <AbsoluteFill>
      {showRealClip ? (
        <>
          <NeuralBackdrop accent={THEME.amber} warm />
          <div
            style={{
              position: "absolute",
              inset: 0,
              display: "flex",
              flexDirection: "column",
              alignItems: "center",
              justifyContent: "center",
              paddingTop: 118,
              paddingBottom: 158,
            }}
          >
            <RealClipFrame
              src="haircut-sleep/clips/clip_salon.mp4"
              sourceLabel="實景畫面・美髮修剪"
              loopDurationFrames={210}
              widthPct={74}
              accent={THEME.amber}
            />
          </div>
          <CalloutPill text="每分鐘數十次規律摩擦" accent={THEME.amber} top={96} />
        </>
      ) : (
        <CinemaFrame
          src="haircut-sleep/broll/s06_scalp_massage.png"
          durationFrames={Math.max(1, durationFrames - Math.floor(durationFrames * 0.48))}
          motion="pan_right"
          callout="訊號繞過理性警戒區"
          accent={THEME.amber}
        >
          {/* Golden wave pulses ascending past dimmed alert gate */}
          <svg
            style={{ position: "absolute", inset: 0, pointerEvents: "none" }}
            width="1920"
            height="1080"
            viewBox="0 0 1920 1080"
          >
            <path
              d="M 420 760 C 660 660, 820 500, 1140 340 C 1280 270, 1430 220, 1580 200"
              fill="none"
              stroke={THEME.amber}
              strokeWidth="8"
              strokeDasharray="24 18"
              strokeDashoffset={-frame * 6}
              opacity={0.85}
            />
          </svg>
          {/* Auto-sizing HTML pill (never fixed-width SVG rect for CJK labels) */}
          <div
            style={{
              position: "absolute",
              left: 740,
              top: 580,
              display: "inline-flex",
              alignItems: "center",
              padding: "16px 32px",
              borderRadius: 18,
              backgroundColor: "rgba(15,23,42,0.88)",
              border: "3px solid rgba(148,163,184,0.52)",
              boxShadow: "0 12px 28px rgba(0,0,0,0.45)",
              fontFamily: FONT_SANS,
              fontSize: 36,
              fontWeight: 800,
              color: "#E2E8F0",
              whiteSpace: "nowrap",
            }}
          >
            理性警戒區（繞過）
          </div>
        </CinemaFrame>
      )}
    </AbsoluteFill>
  );
};

/** Scene #7: Sympathetic vs Parasympathetic Balance Scale */
const AutonomicScaleHud: React.FC<{ durationFrames: number }> = ({ durationFrames }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = Math.max(0, Math.min(1, frame / Math.max(1, durationFrames)));

  const tiltSpring = spring({
    frame: Math.max(0, frame - Math.round(durationFrames * 0.25)),
    fps,
    config: { damping: 14, stiffness: 65, mass: 1.4 },
  });
  const angle = interpolate(tiltSpring, [0, 1], [-8, 17]);
  const activeIdx = t < 0.35 ? 0 : t < 0.68 ? 1 : 2;

  return (
    <AbsoluteFill>
      <NeuralBackdrop accent={THEME.emerald} />
      <HudTitleBlock
        title="自律神經系統急速切換"
        subtitle="副交感神經大幅接管"
        accent={THEME.emerald}
      />

      <div
        style={{
          position: "absolute",
          top: 355,
          left: LAYOUT.padX,
          right: LAYOUT.padX,
          display: "flex",
          flexDirection: "column",
          alignItems: "center",
          gap: 32,
        }}
      >
        {/* Dynamic tipping balance beam */}
        <div style={{ position: "relative", width: 1260, height: 290 }}>
          {/* Fulcrum */}
          <svg width="1260" height="290" viewBox="0 0 1260 290" style={{ position: "absolute", inset: 0 }}>
            <polygon points="630,175 574,276 686,276" fill="#1E293B" stroke={THEME.emerald} strokeWidth="5" />
            <circle cx="630" cy="168" r="16" fill={THEME.emerald} />
          </svg>

          {/* Beam container */}
          <div
            style={{
              position: "absolute",
              left: 110,
              right: 110,
              top: 156,
              height: 18,
              borderRadius: 9,
              backgroundColor: "#CBD5E1",
              transform: `rotate(${angle}deg)`,
              transformOrigin: "center center",
              boxShadow: "0 8px 24px rgba(0,0,0,0.5)",
            }}
          >
            {/* Left weight: Sympathetic (rises & dims) */}
            <div
              style={{
                position: "absolute",
                left: -20,
                bottom: 24,
                width: 340,
                padding: "20px 24px",
                borderRadius: 22,
                backgroundColor: "rgba(30, 41, 59, 0.92)",
                border: `4px solid ${tiltSpring > 0.5 ? THEME.slate : THEME.amber}`,
                opacity: interpolate(tiltSpring, [0, 1], [1, 0.45]),
                transform: `rotate(${-angle}deg)`,
                transformOrigin: "center bottom",
                textAlign: "center",
              }}
            >
              <div style={{ fontFamily: FONT_SANS, fontSize: 44, fontWeight: 900, color: THEME.text }}>
                交感神經
              </div>
              <div style={{ fontFamily: FONT_SANS, fontSize: 34, fontWeight: 700, color: THEME.textMuted, marginTop: 6, whiteSpace: "nowrap" }}>
                警戒・退場 ↑
              </div>
            </div>

            {/* Right weight: Parasympathetic (drops & glows emerald) */}
            <div
              style={{
                position: "absolute",
                right: -20,
                bottom: 24,
                width: 360,
                padding: "22px 24px",
                borderRadius: 22,
                backgroundColor: "rgba(6, 78, 59, 0.92)",
                border: `4px solid ${THEME.emeraldSoft}`,
                boxShadow: `0 0 40px ${THEME.emerald}66`,
                transform: `rotate(${-angle}deg)`,
                transformOrigin: "center bottom",
                textAlign: "center",
              }}
            >
              <div style={{ fontFamily: FONT_SANS, fontSize: 44, fontWeight: 900, color: "#FFFFFF" }}>
                副交感神經
              </div>
              <div style={{ fontFamily: FONT_SANS, fontSize: 34, fontWeight: 700, color: THEME.emeraldSoft, marginTop: 6, whiteSpace: "nowrap" }}>
                休息・接管 ↓
              </div>
            </div>
          </div>
        </div>

        {/* Bottom progressive horizontal focus cards */}
        <div style={{ display: "flex", gap: 28, width: "100%", justifyContent: "center" }}>
          {[
            { label: "警戒交感急速退場", color: THEME.slate },
            { label: "休息副交感強制接管", color: THEME.emerald },
            { label: "身體啟動深層放鬆", color: THEME.emeraldSoft },
          ].map((c, idx) => {
            const act = idx === activeIdx;
            return (
              <div
                key={idx}
                style={{
                  flex: 1,
                  padding: "22px 26px",
                  borderRadius: 20,
                  backgroundColor: act ? "rgba(15,23,42,0.96)" : "rgba(15,23,42,0.55)",
                  border: `3px solid ${act ? c.color : "rgba(148,163,184,0.24)"}`,
                  opacity: act ? 1 : 0.4,
                  textAlign: "center",
                  fontFamily: FONT_SANS,
                  fontSize: FONT_SIZE.cardTitle,
                  fontWeight: 800,
                  color: THEME.text,
                  boxShadow: act ? `0 0 30px ${c.color}55` : "none",
                }}
              >
                {c.label}
              </div>
            );
          })}
        </div>
      </div>
    </AbsoluteFill>
  );
};

/** Scene #8: Heart Rate 76->60, Blood Pressure & Cortisol Telemetry */
const PhysioTelemetryHud: React.FC<{ durationFrames: number }> = ({ durationFrames }) => {
  const frame = useCurrentFrame();
  const t = Math.max(0, Math.min(1, frame / Math.max(1, durationFrames)));

  const bpm = Math.round(interpolate(t, [0.05, 0.72], [76, 60], { extrapolateLeft: "clamp", extrapolateRight: "clamp" }));
  const bpPct = interpolate(t, [0.22, 0.8], [86, 48], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const cortPct = interpolate(t, [0.42, 0.92], [88, 34], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });

  // Deterministic slowing ECG wave path
  const freq = interpolate(t, [0, 1], [0.065, 0.036]);
  const pts: string[] = [];
  for (let x = 0; x <= 740; x += 6) {
    const phase = ((x + frame * 5) * freq) % (Math.PI * 2);
    let y = 80;
    if (phase > 2.4 && phase < 2.65) y = 80 - Math.sin(((phase - 2.4) / 0.25) * Math.PI) * 18;
    else if (phase > 2.8 && phase < 2.95) y = 80 + 18;
    else if (phase > 2.95 && phase < 3.16) y = 80 - Math.sin(((phase - 2.95) / 0.21) * Math.PI) * 66;
    else if (phase > 3.16 && phase < 3.32) y = 80 + 26;
    else if (phase > 3.6 && phase < 4.0) y = 80 - Math.sin(((phase - 3.6) / 0.4) * Math.PI) * 14;
    pts.push(`${x},${y.toFixed(1)}`);
  }

  const activeCard = t < 0.36 ? 0 : t < 0.68 ? 1 : 2;

  return (
    <AbsoluteFill>
      <NeuralBackdrop accent={THEME.cyan} />
      <HudTitleBlock
        title="心跳、血壓與壓力同步下降"
        subtitle="生理指標全面轉入休眠曲線"
        accent={THEME.cyan}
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
        {/* Left: Big Heart Rate Hero Panel + ECG */}
        <div
          style={{
            flex: 1.15,
            padding: "36px 42px",
            borderRadius: 28,
            backgroundColor: "rgba(12, 20, 38, 0.92)",
            border: `3px solid ${activeCard === 0 ? THEME.emerald : "rgba(148,163,184,0.3)"}`,
            boxShadow: activeCard === 0 ? `0 0 38px ${THEME.emerald}44` : "none",
            display: "flex",
            flexDirection: "column",
            justifyContent: "space-between",
            height: 490,
          }}
        >
          <div style={{ fontFamily: FONT_SANS, fontSize: 40, fontWeight: 800, color: THEME.emeraldSoft }}>
            心率變化 (BPM)
          </div>
          <div style={{ display: "flex", alignItems: "baseline", gap: 18 }}>
            <span
              style={{
                fontFamily: FONT_MONO,
                fontSize: FONT_SIZE.heroMetric,
                fontWeight: 900,
                color: "#FFFFFF",
                lineHeight: 1,
              }}
            >
              {bpm}
            </span>
            <span style={{ fontFamily: FONT_SANS, fontSize: 44, fontWeight: 700, color: THEME.textMuted }}>
              下／分鐘 ↓
            </span>
          </div>
          <svg width="100%" height="150" viewBox="0 0 740 150">
            <line x1="0" y1="80" x2="740" y2="80" stroke="rgba(148,163,184,0.18)" strokeWidth="2" />
            <polyline
              fill="none"
              stroke={THEME.emeraldSoft}
              strokeWidth="6"
              strokeLinecap="round"
              strokeLinejoin="round"
              points={pts.join(" ")}
            />
          </svg>
        </div>

        {/* Right: Blood pressure & Cortisol falling bars */}
        <div style={{ flex: 1, display: "flex", flexDirection: "column", gap: 34 }}>
          <div
            style={{
              padding: "36px 40px",
              borderRadius: 28,
              backgroundColor: "rgba(12, 20, 38, 0.92)",
              border: `3px solid ${activeCard === 1 ? THEME.cyan : "rgba(148,163,184,0.3)"}`,
              opacity: activeCard === 1 ? 1 : 0.48,
              boxShadow: activeCard === 1 ? `0 0 36px ${THEME.cyan}44` : "none",
            }}
          >
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 22 }}>
              <span style={{ fontFamily: FONT_SANS, fontSize: 44, fontWeight: 800, color: THEME.text }}>
                血管擴張・血壓
              </span>
              <span style={{ fontFamily: FONT_SANS, fontSize: 44, fontWeight: 900, color: THEME.cyan }}>
                下降 ↓
              </span>
            </div>
            <div style={{ height: 38, borderRadius: 19, backgroundColor: "rgba(255,255,255,0.1)", overflow: "hidden" }}>
              <div style={{ width: `${bpPct}%`, height: "100%", borderRadius: 19, backgroundColor: THEME.cyan }} />
            </div>
          </div>

          <div
            style={{
              padding: "36px 40px",
              borderRadius: 28,
              backgroundColor: "rgba(12, 20, 38, 0.92)",
              border: `3px solid ${activeCard === 2 ? THEME.amber : "rgba(148,163,184,0.3)"}`,
              opacity: activeCard === 2 ? 1 : 0.48,
              boxShadow: activeCard === 2 ? `0 0 36px ${THEME.amber}44` : "none",
            }}
          >
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 22 }}>
              <span style={{ fontFamily: FONT_SANS, fontSize: 44, fontWeight: 800, color: THEME.text }}>
                壓力荷爾蒙皮質醇
              </span>
              <span style={{ fontFamily: FONT_SANS, fontSize: 44, fontWeight: 900, color: THEME.amberSoft }}>
                下降 ↓
              </span>
            </div>
            <div style={{ height: 38, borderRadius: 19, backgroundColor: "rgba(255,255,255,0.1)", overflow: "hidden" }}>
              <div style={{ width: `${cortPct}%`, height: "100%", borderRadius: 19, backgroundColor: THEME.amber }} />
            </div>
          </div>
        </div>
      </div>
    </AbsoluteFill>
  );
};

const RisingSteamFx: React.FC = () => {
  const frame = useCurrentFrame();
  return (
    <AbsoluteFill style={{ pointerEvents: "none", overflow: "hidden" }}>
      {Array.from({ length: 8 }).map((_, i) => {
        const prog = ((frame * 0.008 + i * 0.13) % 1);
        const x = 420 + i * 145 + Math.sin(frame * 0.04 + i) * 30;
        const y = interpolate(prog, [0, 1], [860, 220]);
        const op = Math.sin(prog * Math.PI) * 0.22;
        return (
          <div
            key={i}
            style={{
              position: "absolute",
              left: x,
              top: y,
              width: 140,
              height: 140,
              borderRadius: "50%",
              background: "radial-gradient(circle, rgba(255,248,230,0.65) 0%, transparent 72%)",
              filter: "blur(18px)",
              opacity: op,
            }}
          />
        );
      })}
    </AbsoluteFill>
  );
};
