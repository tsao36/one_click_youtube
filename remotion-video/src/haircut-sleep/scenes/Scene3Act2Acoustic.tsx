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
  CinemaFrame,
  HudTitleBlock,
  NeuralBackdrop,
  ProgressiveCardStack,
  SceneWindow,
} from "../components/SharedHud";
import { FONT_MONO, FONT_SANS, FONT_SIZE, LAYOUT, THEME } from "../theme";

export const Scene4Act2Acoustic: React.FC<{
  scenes: Record<string, SceneWindow>;
}> = ({ scenes }) => {
  const s11 = scenes.s11;
  const s12 = scenes.s12;
  const s13 = scenes.s13;
  const s14 = scenes.s14;
  const s15 = scenes.s15;

  return (
    <AbsoluteFill>
      {s11 && (
        <Sequence from={s11.localStart} durationInFrames={s11.durationFrames + 12}>
          <SalonSoundTracksHud durationFrames={s11.durationFrames} />
        </Sequence>
      )}
      {s12 && (
        <Sequence from={s12.localStart} durationInFrames={s12.durationFrames + 12}>
          <NoiseSpectrumCompareHud durationFrames={s12.durationFrames} />
        </Sequence>
      )}
      {s13 && (
        <Sequence from={s13.localStart} durationInFrames={s13.durationFrames + 12}>
          <AcousticBlanketHud durationFrames={s13.durationFrames} />
        </Sequence>
      )}
      {s14 && (
        <Sequence from={s14.localStart} durationInFrames={s14.durationFrames + 12}>
          <GlassesOffDefocusScene durationFrames={s14.durationFrames} />
        </Sequence>
      )}
      {s15 && (
        <Sequence from={s15.localStart} durationInFrames={s15.durationFrames + 22}>
          <ZeroLoadShutdownHud durationFrames={s15.durationFrames} />
        </Sequence>
      )}
    </AbsoluteFill>
  );
};

/** Scene #11: 3 Salon rhythmic sound waveforms */
const SalonSoundTracksHud: React.FC<{ durationFrames: number }> = ({ durationFrames }) => {
  const frame = useCurrentFrame();
  const t = Math.max(0, Math.min(1, frame / Math.max(1, durationFrames)));
  const activeIdx = t < 0.36 ? 0 : t < 0.68 ? 1 : 2;

  const tracks = [
    { label: "剪刀開合喀嚓聲", color: THEME.amber, freq: 0.14, amp: 34, type: "pulse" },
    { label: "吹風機低頻嗡嗡", color: THEME.rose, freq: 0.045, amp: 28, type: "smooth" },
    { label: "噴水瓶規律嘶嘶", color: THEME.cyan, freq: 0.09, amp: 20, type: "soft" },
  ];

  return (
    <AbsoluteFill>
      <NeuralBackdrop accent={THEME.rose} />
      <HudTitleBlock
        title="陷阱二：聲音與視覺屏蔽"
        subtitle="高度規律、零資訊量的環境音"
        accent={THEME.rose}
      />

      <div
        style={{
          position: "absolute",
          top: 300,
          left: LAYOUT.padX,
          right: LAYOUT.padX,
          display: "flex",
          flexDirection: "column",
          gap: 30,
        }}
      >
        {tracks.map((tr, idx) => {
          const isAct = idx === activeIdx;
          const pts: string[] = [];
          for (let x = 0; x <= 980; x += 10) {
            let y = 55;
            if (tr.type === "pulse") {
              const s = Math.sin((x + frame * 10) * tr.freq);
              y = 55 + (Math.abs(s) > 0.8 ? Math.sign(s) * tr.amp : s * 8);
            } else if (tr.type === "smooth") {
              y = 55 + Math.sin((x + frame * 6) * tr.freq) * tr.amp + Math.sin((x + frame * 3) * 0.09) * 8;
            } else {
              y = 55 + Math.sin((x + frame * 8) * tr.freq) * tr.amp * (0.5 + 0.5 * Math.sin(x * 0.015));
            }
            pts.push(`${x},${y.toFixed(1)}`);
          }
          return (
            <div
              key={idx}
              style={{
                padding: "24px 38px",
                borderRadius: 24,
                backgroundColor: isAct ? "rgba(15,23,42,0.95)" : "rgba(15,23,42,0.58)",
                border: `3px solid ${isAct ? tr.color : "rgba(148,163,184,0.24)"}`,
                boxShadow: isAct ? `0 0 36px ${tr.color}55` : "none",
                opacity: isAct ? 1 : 0.4,
                display: "flex",
                alignItems: "center",
                gap: 44,
              }}
            >
              <div
                style={{
                  width: 440,
                  fontFamily: FONT_SANS,
                  fontSize: FONT_SIZE.cardTitle,
                  fontWeight: 900,
                  color: THEME.text,
                  flexShrink: 0,
                }}
              >
                {tr.label}
              </div>
              <svg width="100%" height="110" viewBox="0 0 980 110">
                <line x1="0" y1="55" x2="980" y2="55" stroke="rgba(148,163,184,0.22)" strokeWidth="2" />
                <polyline
                  fill="none"
                  stroke={tr.color}
                  strokeWidth="6"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  points={pts.join(" ")}
                />
              </svg>
            </div>
          );
        })}
      </div>
    </AbsoluteFill>
  );
};

/** Scene #12: White Noise vs Pink Noise Spectrum Comparison */
const NoiseSpectrumCompareHud: React.FC<{ durationFrames: number }> = ({ durationFrames }) => {
  const frame = useCurrentFrame();
  const t = Math.max(0, Math.min(1, frame / Math.max(1, durationFrames)));
  const focusPink = t > 0.36;

  // Deterministic spectrum bars
  const whiteBars = Array.from({ length: 24 }).map((_, i) => {
    const jitter = Math.sin(frame * 0.45 + i * 2.1) * 14 + Math.cos(frame * 0.3 + i * 1.3) * 10;
    return Math.max(30, Math.min(92, 68 + jitter));
  });
  const pinkBars = Array.from({ length: 24 }).map((_, i) => {
    const slope = interpolate(i, [0, 23], [88, 22]);
    const jitter = Math.sin(frame * 0.28 + i * 1.4) * 6;
    return Math.max(14, Math.min(96, slope + jitter));
  });

  return (
    <AbsoluteFill>
      <NeuralBackdrop accent={THEME.rose} />
      <HudTitleBlock
        title="粉紅噪音比白噪音更好睡"
        subtitle="吹風機低頻能量更柔和、不刺耳"
        accent={THEME.rose}
      />

      <div
        style={{
          position: "absolute",
          top: 295,
          left: LAYOUT.padX,
          right: LAYOUT.padX,
          display: "flex",
          gap: 44,
        }}
      >
        {/* White Noise Panel */}
        <div
          style={{
            flex: 1,
            padding: "32px 36px",
            borderRadius: 28,
            backgroundColor: "rgba(15,23,42,0.88)",
            border: `3px solid ${!focusPink ? "#CBD5E1" : "rgba(148,163,184,0.22)"}`,
            opacity: focusPink ? 0.42 : 1,
            height: 490,
            display: "flex",
            flexDirection: "column",
            justifyContent: "space-between",
          }}
        >
          <div>
            <div style={{ fontFamily: FONT_SANS, fontSize: 50, fontWeight: 900, color: "#E2E8F0" }}>
              白噪音
            </div>
            <div style={{ fontFamily: FONT_SANS, fontSize: 36, fontWeight: 700, color: THEME.textMuted, marginTop: 8 }}>
              高頻能量平直・尖銳刺耳
            </div>
          </div>
          <div style={{ display: "flex", alignItems: "flex-end", gap: 8, height: 220 }}>
            {whiteBars.map((h, i) => (
              <div
                key={i}
                style={{
                  flex: 1,
                  height: `${h}%`,
                  borderRadius: 6,
                  backgroundColor: "#CBD5E1",
                }}
              />
            ))}
          </div>
          <div style={{ display: "flex", justifyContent: "space-between", fontFamily: FONT_SANS, fontSize: 34, fontWeight: 700, color: THEME.textMuted }}>
            <span>低頻</span>
            <span>高頻</span>
          </div>
        </div>

        {/* Pink Noise Panel */}
        <div
          style={{
            flex: 1,
            padding: "32px 36px",
            borderRadius: 28,
            backgroundColor: "rgba(80, 7, 36, 0.35)",
            border: `4px solid ${focusPink ? THEME.rose : "rgba(244,114,182,0.35)"}`,
            boxShadow: focusPink ? `0 0 46px ${THEME.rose}55` : "none",
            opacity: focusPink ? 1 : 0.6,
            height: 490,
            display: "flex",
            flexDirection: "column",
            justifyContent: "space-between",
          }}
        >
          <div>
            <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between" }}>
              <span style={{ fontFamily: FONT_SANS, fontSize: 50, fontWeight: 900, color: THEME.roseSoft }}>
                粉紅噪音
              </span>
              <span
                style={{
                  padding: "8px 20px",
                  borderRadius: 14,
                  backgroundColor: THEME.rose,
                  color: "#090D16",
                  fontFamily: FONT_SANS,
                  fontSize: 34,
                  fontWeight: 900,
                }}
              >
                吹風機低頻 ✓
              </span>
            </div>
            <div style={{ fontFamily: FONT_SANS, fontSize: 36, fontWeight: 700, color: "#FCE7F3", marginTop: 8 }}>
              高頻柔和遞減・像雨聲海浪
            </div>
          </div>
          <div style={{ display: "flex", alignItems: "flex-end", gap: 8, height: 220 }}>
            {pinkBars.map((h, i) => (
              <div
                key={i}
                style={{
                  flex: 1,
                  height: `${h}%`,
                  borderRadius: 6,
                  background: `linear-gradient(180deg, ${THEME.roseSoft} 0%, ${THEME.rose} 100%)`,
                }}
              />
            ))}
          </div>
          <div style={{ display: "flex", justifyContent: "space-between", fontFamily: FONT_SANS, fontSize: 34, fontWeight: 700, color: THEME.roseSoft }}>
            <span>低頻強</span>
            <span>高頻弱</span>
          </div>
        </div>
      </div>
    </AbsoluteFill>
  );
};

/** Scene #13: Pink Noise Blanket Sweeping Away Brain Anxiety Pills */
const AcousticBlanketHud: React.FC<{ durationFrames: number }> = ({ durationFrames }) => {
  const frame = useCurrentFrame();
  const t = Math.max(0, Math.min(1, frame / Math.max(1, durationFrames)));

  const wipeX = interpolate(t, [0.18, 0.72], [-100, 118], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  const worries = [
    { label: "未完待辦事項", x: 300, y: 390 },
    { label: "未讀訊息轟炸", x: 860, y: 510 },
    { label: "明天會議焦慮", x: 1380, y: 380 },
  ];

  const showAsmr = t > 0.62;

  return (
    <AbsoluteFill>
      <NeuralBackdrop accent={THEME.rose} />
      <HudTitleBlock
        title="大腦雜訊被隔音棉覆蓋"
        subtitle="不耗算力解讀語意・天然 ASMR"
        accent={THEME.rose}
      />

      {/* Stress bubbles fading out as the pink blanket sweeps across */}
      {worries.map((w, i) => {
        const pctX = (w.x / 1920) * 100;
        const faded = interpolate(wipeX - pctX, [-12, 18], [1, 0.14], {
          extrapolateLeft: "clamp",
          extrapolateRight: "clamp",
        });
        const floatY = Math.sin(frame * 0.08 + i * 2) * 12;
        return (
          <div
            key={i}
            style={{
              position: "absolute",
              left: w.x - 180,
              top: w.y + floatY,
              width: 360,
              padding: "26px 20px",
              borderRadius: 999,
              backgroundColor: "rgba(239, 68, 68, 0.2)",
              border: "3px solid rgba(239, 68, 68, 0.75)",
              textAlign: "center",
              fontFamily: FONT_SANS,
              fontSize: FONT_SIZE.cardTitle,
              fontWeight: 800,
              color: "#FECACA",
              opacity: faded,
              transform: `scale(${interpolate(faded, [0.14, 1], [0.85, 1])})`,
            }}
          >
            {w.label}
          </div>
        );
      })}

      {/* Flowing pink acoustic blanket */}
      <div
        style={{
          position: "absolute",
          top: 280,
          bottom: 220,
          left: 0,
          width: `${Math.max(0, Math.min(100, wipeX))}%`,
          background:
            "linear-gradient(90deg, rgba(244,114,182,0.16) 0%, rgba(244,114,182,0.42) 85%, rgba(249,168,212,0.75) 100%)",
          borderRight: "6px solid #F9A8D4",
          pointerEvents: "none",
          overflow: "hidden",
        }}
      >
        <svg width="1920" height="580" viewBox="0 0 1920 580" style={{ opacity: 0.6 }}>
          {Array.from({ length: 5 }).map((_, row) => {
            const pts: string[] = [];
            const cy = 90 + row * 100;
            for (let x = 0; x <= 1920; x += 24) {
              pts.push(`${x},${(cy + Math.sin(x * 0.012 + frame * 0.08 + row) * 24).toFixed(1)}`);
            }
            return <polyline key={row} fill="none" stroke="#FBCFE8" strokeWidth="4" points={pts.join(" ")} />;
          })}
        </svg>
      </div>

      {/* Reveal badge */}
      {showAsmr && (
        <div
          style={{
            position: "absolute",
            left: "50%",
            top: 470,
            transform: "translateX(-50%)",
            padding: "30px 64px",
            borderRadius: 28,
            backgroundColor: "rgba(9, 15, 28, 0.94)",
            border: `4px solid ${THEME.roseSoft}`,
            boxShadow: `0 0 60px ${THEME.rose}88`,
            fontFamily: FONT_SANS,
            fontSize: 64,
            fontWeight: 900,
            color: "#FFFFFF",
            whiteSpace: "nowrap",
          }}
        >
          天然 ASMR 觸發源
        </div>
      )}
    </AbsoluteFill>
  );
};

/** Scene #14: Glasses-Off Optical Blur POV */
const GlassesOffDefocusScene: React.FC<{ durationFrames: number }> = ({ durationFrames }) => {
  const frame = useCurrentFrame();
  const t = frame / Math.max(1, durationFrames);
  const showLock = t > 0.56;

  return (
    <CinemaFrame
      src="haircut-sleep/broll/s14_glasses_off_mirror.png"
      durationFrames={durationFrames + 12}
      motion="slow_zoom_in"
      callout="摘下眼鏡瞬間感官剝奪"
      accent={THEME.cyan}
      blurEnd={14}
      blurStartRatio={0.28}
      blurEndRatio={0.58}
    >
      {/* Subtle bokeh circles appear as vision blurs */}
      {t > 0.35 &&
        Array.from({ length: 6 }).map((_, i) => (
          <div
            key={i}
            style={{
              position: "absolute",
              left: 260 + i * 280,
              top: 240 + (i % 2) * 180,
              width: 140 + (i % 3) * 40,
              height: 140 + (i % 3) * 40,
              borderRadius: "50%",
              background: "radial-gradient(circle, rgba(252,211,77,0.38) 0%, transparent 72%)",
              opacity: interpolate(t, [0.35, 0.65], [0, 0.65], { extrapolateRight: "clamp" }),
              filter: "blur(8px)",
            }}
          />
        ))}
      {showLock && (
        <ProgressiveCardStack
          items={[
            { label: "摘眼鏡：視覺焦點模糊", color: THEME.cyan },
            { label: "披斗篷：雙手無法滑手機", color: THEME.amber },
          ]}
          activeIndex={t < 0.76 ? 0 : 1}
          style={{ position: "absolute", right: LAYOUT.padX, top: 290, width: 620 }}
          accent={THEME.amber}
        />
      )}
    </CinemaFrame>
  );
};

/** Scene #15: 3-Channel Zero-Load Shutdown Board + Final Mystery Switch */
const ZeroLoadShutdownHud: React.FC<{ durationFrames: number }> = ({ durationFrames }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = Math.max(0, Math.min(1, frame / Math.max(1, durationFrames)));

  const channels = [
    { label: "聽覺負荷", value: "0%", color: THEME.rose, offAt: 0.12 },
    { label: "視覺焦點", value: "0%", color: THEME.cyan, offAt: 0.28 },
    { label: "肢體決策", value: "0%", color: THEME.amber, offAt: 0.44 },
  ];

  const showMystery = t > 0.6;
  const pop = spring({ frame: Math.max(0, frame - Math.round(durationFrames * 0.6)), fps, config: { damping: 16 } });

  return (
    <AbsoluteFill>
      <NeuralBackdrop accent={THEME.amber} />
      <HudTitleBlock
        title="零負荷狀態仍缺最後開關"
        subtitle="觸覺＋聽覺＋視覺全部疊加"
        accent={THEME.amber}
      />

      <div
        style={{
          position: "absolute",
          top: 300,
          left: LAYOUT.padX,
          right: LAYOUT.padX,
          display: "flex",
          gap: 38,
        }}
      >
        {channels.map((ch, idx) => {
          const isOff = t >= ch.offAt;
          return (
            <div
              key={idx}
              style={{
                flex: 1,
                padding: "40px 30px",
                borderRadius: 28,
                backgroundColor: "rgba(12,20,38,0.92)",
                border: `4px solid ${isOff ? "rgba(148,163,184,0.32)" : ch.color}`,
                opacity: isOff ? 0.55 : 1,
                textAlign: "center",
              }}
            >
              <div style={{ fontFamily: FONT_SANS, fontSize: 44, fontWeight: 800, color: THEME.textMuted }}>
                {ch.label}
              </div>
              <div
                style={{
                  marginTop: 22,
                  fontFamily: FONT_MONO,
                  fontSize: FONT_SIZE.heroMetric,
                  fontWeight: 900,
                  color: isOff ? THEME.slate : ch.color,
                  lineHeight: 1,
                }}
              >
                {isOff ? ch.value : "100%"}
              </div>
              <div
                style={{
                  marginTop: 22,
                  fontFamily: FONT_SANS,
                  fontSize: 36,
                  fontWeight: 800,
                  color: isOff ? THEME.red : ch.color,
                }}
              >
                {isOff ? "已關閉" : "運作中"}
              </div>
            </div>
          );
        })}
      </div>

      {showMystery && (
        <div
          style={{
            position: "absolute",
            left: "50%",
            bottom: 220,
            transform: `translateX(-50%) scale(${interpolate(pop, [0, 1], [0.85, 1])})`,
            padding: "24px 58px",
            borderRadius: 24,
            backgroundColor: "rgba(120, 53, 15, 0.92)",
            border: `4px solid ${THEME.amberSoft}`,
            boxShadow: `0 0 48px ${THEME.amber}77`,
            fontFamily: FONT_SANS,
            fontSize: 52,
            fontWeight: 900,
            color: "#FFFFFF",
            whiteSpace: "nowrap",
          }}
        >
          ? 還少了一個最致命的開關
        </div>
      )}
    </AbsoluteFill>
  );
};
