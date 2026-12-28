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
import { FONT_SANS, LAYOUT, THEME } from "../theme";

/** Hook: Scenes #1–#3 (rapid 3–6s cuts) */
export const Scene1Hook: React.FC<{ scenes: Record<string, SceneWindow> }> = ({
  scenes,
}) => {
  const s01 = scenes.s01;
  const s02 = scenes.s02;
  const s03 = scenes.s03;

  return (
    <AbsoluteFill>
      {s01 && (
        <Sequence from={s01.localStart} durationInFrames={s01.durationFrames + 14}>
          <CinemaFrame
            src="haircut-sleep/broll/s01_salon_chair.png"
            durationFrames={s01.durationFrames + 14}
            motion="slow_zoom_in"
            callout="睡滿 8 小時照樣斷電"
            accent={THEME.amber}
          />
        </Sequence>
      )}
      {s02 && (
        <Sequence from={s02.localStart} durationInFrames={s02.durationFrames + 14}>
          <EyelidClosingOverlay durationFrames={s02.durationFrames + 14}>
            <CinemaFrame
              src="haircut-sleep/broll/s02_cape_drowsy.png"
              durationFrames={s02.durationFrames + 14}
              motion="pan_right"
              callout="坐上椅子不到 5 分鐘"
              accent={THEME.amber}
              nodJoltAt={0.55}
            />
          </EyelidClosingOverlay>
        </Sequence>
      )}
      {s03 && (
        <Sequence from={s03.localStart} durationInFrames={s03.durationFrames + 22}>
          <CinemaFrame
            src="haircut-sleep/broll/s03_scissors_ear.png"
            durationFrames={s03.durationFrames + 22}
            motion="zoom_out"
            callout="耳邊動刀卻直接關機"
            accent={THEME.red}
          >
            <MetallicGlint durationFrames={s03.durationFrames + 22} />
          </CinemaFrame>
        </Sequence>
      )}
    </AbsoluteFill>
  );
};

const EyelidClosingOverlay: React.FC<{
  durationFrames: number;
  children: React.ReactNode;
}> = ({ durationFrames, children }) => {
  const frame = useCurrentFrame();
  const t = frame / Math.max(1, durationFrames);
  const lid = interpolate(t, [0.15, 0.72, 1], [0, 21, 14], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  return (
    <AbsoluteFill>
      {children}
      {/* Subtle cinematic heavy-eyelid vignette */}
      <div
        style={{
          position: "absolute",
          top: 0,
          left: 0,
          right: 0,
          height: `${lid}%`,
          background: "linear-gradient(180deg, #020409 40%, transparent 100%)",
          pointerEvents: "none",
          zIndex: 25,
        }}
      />
      <div
        style={{
          position: "absolute",
          bottom: 0,
          left: 0,
          right: 0,
          height: `${lid * 0.7}%`,
          background: "linear-gradient(0deg, #020409 45%, transparent 100%)",
          pointerEvents: "none",
          zIndex: 25,
        }}
      />
    </AbsoluteFill>
  );
};

const MetallicGlint: React.FC<{ durationFrames: number }> = ({ durationFrames }) => {
  const frame = useCurrentFrame();
  const t = frame / Math.max(1, durationFrames);
  const x = interpolate(t, [0.22, 0.52], [-400, 2200], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  const op = interpolate(t, [0.22, 0.36, 0.52], [0, 0.35, 0], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  return (
    <div
      style={{
        position: "absolute",
        inset: 0,
        overflow: "hidden",
        pointerEvents: "none",
      }}
    >
      <div
        style={{
          position: "absolute",
          top: -200,
          left: x,
          width: 240,
          height: 1600,
          transform: "rotate(22deg)",
          background:
            "linear-gradient(90deg, transparent 0%, rgba(255,255,255,0.8) 50%, transparent 100%)",
          opacity: op,
        }}
      />
    </div>
  );
};

/** Intro: Scene #4 — 三重感官劫持 Brain Node HUD */
export const Scene2Intro: React.FC<{ scenes: Record<string, SceneWindow> }> = ({
  scenes,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const s04 = scenes.s04;
  const dur = s04?.durationFrames ?? 180;
  const t = Math.max(0, Math.min(1, frame / Math.max(1, dur)));

  const activeNode = t < 0.34 ? 0 : t < 0.67 ? 1 : 2;
  const pulse = 1 + Math.sin(frame * 0.16) * 0.08;

  const nodes = [
    { cx: 340, cy: 230, label: "01", color: THEME.amber },
    { cx: 530, cy: 170, label: "02", color: THEME.rose },
    { cx: 470, cy: 360, label: "03", color: THEME.red },
  ];

  const cards = [
    { label: "01 頭皮規律觸覺訊號", color: THEME.amber },
    { label: "02 粉紅噪音與視覺模糊", color: THEME.rose },
    { label: "03 遠古安全感進化錯覺", color: THEME.red },
  ];

  const drawPath = spring({ frame: Math.max(0, frame - 8), fps, config: { damping: 20 } });

  return (
    <AbsoluteFill>
      <NeuralBackdrop accent={THEME.red} />
      <HudTitleBlock
        title="大腦遭遇三重感官劫持"
        subtitle="不是太累，也不是洗髮精的問題"
        accent={THEME.red}
      />

      <div
        style={{
          position: "absolute",
          top: 290,
          left: LAYOUT.padX,
          right: LAYOUT.padX,
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          gap: 56,
        }}
      >
        {/* Stylized non-gory vector brain outline with 3 glowing hijack nodes */}
        <div
          style={{
            width: 820,
            height: 540,
            borderRadius: 28,
            backgroundColor: "rgba(12, 20, 38, 0.85)",
            border: "3px solid rgba(239, 68, 68, 0.4)",
            boxShadow: "0 20px 55px rgba(0,0,0,0.55)",
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            position: "relative",
          }}
        >
          <svg width="780" height="500" viewBox="0 0 780 500">
            {/* Clean stylized geometric brain silhouette */}
            <path
              d="M210,330 C130,320 110,220 170,165 C180,95 270,65 340,90 C400,52 515,65 555,125 C645,135 675,235 615,305 C600,360 540,390 485,380 C470,420 435,445 415,445 L415,365 C355,375 280,365 210,330 Z"
              fill="rgba(56, 189, 248, 0.08)"
              stroke="rgba(148, 163, 184, 0.65)"
              strokeWidth="6"
              strokeLinejoin="round"
            />
            {/* Minimal internal neural contour lines */}
            <path
              d="M245,180 C295,140 365,165 390,210 C425,185 495,185 525,220"
              fill="none"
              stroke="rgba(56, 189, 248, 0.35)"
              strokeWidth="4"
              strokeLinecap="round"
            />
            <path
              d="M240,260 C300,285 375,275 420,295 C470,310 535,285 570,255"
              fill="none"
              stroke="rgba(56, 189, 248, 0.30)"
              strokeWidth="4"
              strokeLinecap="round"
            />

            {/* Animated dashed connecting triangle between the 3 hijack nodes */}
            <path
              d={`M ${nodes[0].cx} ${nodes[0].cy} L ${nodes[1].cx} ${nodes[1].cy} L ${nodes[2].cx} ${nodes[2].cy} Z`}
              fill="none"
              stroke={THEME.red}
              strokeWidth="5"
              strokeDasharray="14 10"
              strokeDashoffset={-frame * 2.2}
              opacity={0.75 * drawPath}
            />

            {nodes.map((n, idx) => {
              const isAct = idx <= activeNode;
              const isCur = idx === activeNode;
              return (
                <g key={idx} opacity={isAct ? 1 : 0.35}>
                  {isCur && (
                    <circle
                      cx={n.cx}
                      cy={n.cy}
                      r={48 * pulse}
                      fill={`${n.color}22`}
                      stroke={n.color}
                      strokeWidth="4"
                    />
                  )}
                  <circle
                    cx={n.cx}
                    cy={n.cy}
                    r={32}
                    fill="#0B1325"
                    stroke={n.color}
                    strokeWidth="6"
                  />
                  <text
                    x={n.cx}
                    y={n.cy + 12}
                    textAnchor="middle"
                    fill="#FFFFFF"
                    fontFamily={FONT_SANS}
                    fontSize="32"
                    fontWeight="900"
                  >
                    {n.label}
                  </text>
                </g>
              );
            })}
          </svg>
        </div>

        {/* Right: 3 progressive large summary cards */}
        <ProgressiveCardStack
          items={cards}
          activeIndex={activeNode}
          style={{ width: 820 }}
          accent={THEME.red}
        />
      </div>
    </AbsoluteFill>
  );
};
