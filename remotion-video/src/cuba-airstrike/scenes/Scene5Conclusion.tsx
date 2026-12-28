import React from "react";
import {
  AbsoluteFill,
  interpolate,
  spring,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import {
  CinemaFrame,
  HudTitleBlock,
  SceneWindow,
  TacticalBackdrop,
} from "../components/SharedHud";
import { FONT_MONO, FONT_SANS, FONT_SIZE, LAYOUT, THEME } from "../theme";

/** Scene 11 (34.8s): 4-phase Conclusion — 5-Pillar Recap -> Next Signal -> Dawn Question -> End Screen */
export const Scene5Conclusion: React.FC<{ scenes: Record<string, SceneWindow> }> = ({ scenes }) => {
  const s11 = scenes.s11;
  const frame = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();
  const t = Math.max(0, Math.min(1, frame / Math.max(1, durationInFrames - 1)));

  // Phase 1 (0.00..0.34): 5 Strategic Pillars converging
  if (t < 0.34) {
    const lt = t / 0.34;
    const activeIdx = Math.min(4, Math.floor(lt * 5.2));
    const pillars = [
      { num: "01", title: "國會換屆窗口期", color: THEME.cyan },
      { num: "02", title: "90 英里觀光地產", color: THEME.amber },
      { num: "03", title: "美中俄大國威懾", color: THEME.radar },
      { num: "04", title: "內政頭條與票倉", color: THEME.cyan },
      { num: "05", title: "逼 GAESA 選邊站", color: THEME.red },
    ];
    return (
      <AbsoluteFill>
        <TacticalBackdrop accent={THEME.cyan} />
        <HudTitleBlock
          title="五層盤算遠比「無人機」更具解釋力"
          subtitle="從華府內政到古巴軍方金庫的完整拆解"
          accent={THEME.amberSoft}
        />
        <div
          style={{
            position: "absolute",
            top: 286,
            left: LAYOUT.padX,
            right: LAYOUT.padX,
            display: "flex",
            flexWrap: "wrap",
            gap: 28,
            justifyContent: "center",
          }}
        >
          {pillars.map((p, idx) => {
            const lit = idx <= activeIdx;
            const current = idx === activeIdx;
            return (
              <div
                key={p.num}
                style={{
                  width: 540,
                  padding: "30px 36px",
                  borderRadius: 24,
                  backgroundColor: current ? "rgba(11,22,41,0.96)" : "rgba(11,22,41,0.72)",
                  border: `3.5px solid ${lit ? p.color : "rgba(148,163,184,0.25)"}`,
                  boxShadow: current ? `0 0 36px ${p.color}55` : "none",
                  opacity: lit ? (current ? 1 : 0.72) : 0.32,
                  display: "flex",
                  alignItems: "center",
                  gap: 22,
                }}
              >
                <span style={{ fontFamily: FONT_MONO, fontSize: FONT_SIZE.headline, fontWeight: 900, color: p.color }}>
                  {p.num}
                </span>
                <span style={{ fontFamily: FONT_SANS, fontSize: FONT_SIZE.cardTitle, fontWeight: 800, color: THEME.text }}>
                  {p.title}
                </span>
              </div>
            );
          })}
        </div>
      </AbsoluteFill>
    );
  }

  // Phase 2 (0.34..0.60): Key Next Signal Comparison
  if (t < 0.60) {
    const lt = (t - 0.34) / 0.26;
    const focusRight = lt >= 0.35;
    return (
      <AbsoluteFill>
        <TacticalBackdrop accent={THEME.radar} />
        <HudTitleBlock
          title="接下來最值得觀察的指標"
          subtitle="別只盯著空中戰機，真正的風向在哈瓦那內部"
          accent={THEME.amberSoft}
        />
        <div
          style={{
            position: "absolute",
            top: 300,
            left: LAYOUT.padX,
            right: LAYOUT.padX,
            display: "flex",
            gap: 44,
          }}
        >
          <div
            style={{
              flex: 1,
              padding: "46px 48px",
              borderRadius: 28,
              backgroundColor: THEME.surface,
              border: `3px solid ${THEME.slate}`,
              opacity: focusRight ? 0.38 : 0.9,
            }}
          >
            <div style={{ fontFamily: FONT_SANS, fontSize: FONT_SIZE.body, fontWeight: 800, color: THEME.slate }}>
              ✕ 不是看這個
            </div>
            <div style={{ marginTop: 18, fontFamily: FONT_SANS, fontSize: FONT_SIZE.headline, fontWeight: 900, color: THEME.textMuted }}>
              美軍是否派第二波戰機
            </div>
          </div>

          <div
            style={{
              flex: 1,
              padding: "46px 48px",
              borderRadius: 28,
              backgroundColor: THEME.surfaceStrong,
              border: `4px solid ${THEME.radar}`,
              boxShadow: focusRight ? `0 0 46px ${THEME.radar}55` : "none",
              opacity: focusRight ? 1 : 0.45,
            }}
          >
            <div style={{ fontFamily: FONT_SANS, fontSize: FONT_SIZE.body, fontWeight: 800, color: THEME.amberSoft }}>
              ★ 關鍵風向球
            </div>
            <div style={{ marginTop: 18, fontFamily: FONT_SANS, fontSize: FONT_SIZE.headline, fontWeight: 900, color: THEME.text }}>
              哈瓦那軍方高層異常人事異動
            </div>
          </div>
        </div>
      </AbsoluteFill>
    );
  }

  // Phase 3 (0.60..0.82): Havana Dawn Cinema + Viewer Question
  if (t < 0.82) {
    return (
      <CinemaFrame
        src="cuba-airstrike/broll/s11_havana_dawn.png"
        durationFrames={Math.round(durationInFrames * 0.22)}
        motion="slow_zoom_out"
        callout="留言分享你的判斷"
        accent={THEME.amberSoft}
        dim={0.34}
      >
        <div
          style={{
            position: "absolute",
            left: LAYOUT.padX,
            right: LAYOUT.padX,
            top: 340,
            display: "flex",
            justifyContent: "center",
          }}
        >
          <div
            style={{
              padding: "40px 56px",
              borderRadius: 28,
              backgroundColor: "rgba(5, 11, 22, 0.88)",
              border: `4px solid ${THEME.amberSoft}`,
              boxShadow: "0 20px 60px rgba(0,0,0,0.75)",
              textAlign: "center",
            }}
          >
            <div style={{ fontFamily: FONT_SANS, fontSize: FONT_SIZE.headline, fontWeight: 900, color: THEME.text }}>
              這 5 個盤算裡，哪一個最接近華府真實想法？
            </div>
          </div>
        </div>
      </CinemaFrame>
    );
  }

  // Phase 4 (0.82..1.00): Clean End Screen (Next Video + Subscribe)
  const endPop = spring({
    frame: Math.max(0, frame - Math.round(durationInFrames * 0.82)),
    fps,
    config: { damping: 18, stiffness: 150 },
  });

  return (
    <AbsoluteFill>
      <CinemaFrame
        src="cuba-airstrike/broll/s11_havana_dawn.png"
        durationFrames={Math.round(durationInFrames * 0.20)}
        motion="slow_zoom_in"
        dim={0.62}
      >
        <div
          style={{
            position: "absolute",
            inset: 0,
            display: "flex",
            flexDirection: "column",
            alignItems: "center",
            justifyContent: "center",
            padding: "0 110px",
            gap: 28,
            opacity: endPop,
            transform: `translateY(${interpolate(endPop, [0, 1], [22, 0])}px)`,
          }}
        >
          <div
            style={{
              padding: "12px 32px",
              borderRadius: 16,
              backgroundColor: THEME.radar,
              fontFamily: FONT_SANS,
              fontSize: FONT_SIZE.body,
              fontWeight: 900,
              color: "#FFFFFF",
            }}
          >
            下一支影片接著拆解
          </div>
          <div
            style={{
              fontFamily: FONT_SANS,
              fontSize: 72,
              fontWeight: 900,
              color: THEME.text,
              textAlign: "center",
              lineHeight: 1.2,
              textShadow: "0 6px 26px rgba(0,0,0,0.8)",
            }}
          >
            GAESA 一旦倒戈，如何改變加勒比海局勢？
          </div>
          <div
            style={{
              marginTop: 10,
              padding: "18px 44px",
              borderRadius: 20,
              backgroundColor: "rgba(5,11,22,0.92)",
              border: `3px solid ${THEME.amberSoft}`,
              fontFamily: FONT_SANS,
              fontSize: FONT_SIZE.cardTitle,
              fontWeight: 800,
              color: THEME.amberSoft,
            }}
          >
            訂閱頻道並開啟小鈴鐺 · 不錯過最新地緣拆解
          </div>
        </div>
      </CinemaFrame>
    </AbsoluteFill>
  );
};
