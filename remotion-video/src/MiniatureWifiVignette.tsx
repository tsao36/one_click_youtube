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

const clamp = { extrapolateLeft: "clamp" as const, extrapolateRight: "clamp" as const };

export const MiniatureWifiVignette: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const cameraScale = interpolate(frame, [0, 300], [1, 1.045], clamp);
  const technicianIn = spring({
    frame: frame - 12,
    fps,
    config: { damping: 16, stiffness: 90 },
  });
  const technicianX = interpolate(technicianIn, [0, 1], [-125, 0]);
  const technicianBob = Math.sin(frame / 11) * 3;
  const signal = spring({
    frame: frame - 112,
    fps,
    config: { damping: 20, stiffness: 75 },
  });
  const phoneWake = spring({
    frame: frame - 205,
    fps,
    config: { damping: 13, stiffness: 100 },
  });
  const signalOpacity = interpolate(frame, [80, 115, 205, 225], [0, 1, 1, 0.25], clamp);
  const phoneGlow = interpolate(phoneWake, [0, 1], [0, 1]);
  const captionSwap = interpolate(frame, [218, 238], [0, 1], clamp);

  return (
    <AbsoluteFill style={{ backgroundColor: "#1d2827", overflow: "hidden" }}>
      <AbsoluteFill
        style={{
          transform: `scale(${cameraScale})`,
          transformOrigin: "50% 62%",
        }}
      >
        <Img
          src={staticFile("miniatures/router-room/background.png")}
          style={{ position: "absolute", inset: 0, width: "100%", height: "100%", objectFit: "cover" }}
        />

        {/* Handcrafted character cutout with a gentle entrance and idle movement. */}
        <Img
          src={staticFile("miniatures/router-room/technician.png")}
          style={{
            position: "absolute",
            width: 430,
            height: 645,
            left: 390,
            top: 345 + technicianBob,
            objectFit: "contain",
            opacity: technicianIn,
            transform: `translateX(${technicianX}px)`,
            filter: "drop-shadow(0 18px 16px rgba(25, 18, 11, 0.34))",
          }}
        />

        {/* Router: simple code-drawn prop so the status lights stay crisp. */}
        <div style={{ position: "absolute", left: 1010, top: 665, width: 300, height: 170 }}>
          <div
            style={{
              position: "absolute",
              left: 22,
              top: 34,
              width: 260,
              height: 116,
              borderRadius: 24,
              background: "linear-gradient(145deg, #547d76, #203c3b)",
              border: "5px solid #193231",
              boxShadow: "0 18px 24px rgba(27, 17, 10, 0.34), inset 0 5px 8px rgba(255,255,255,0.2)",
            }}
          />
          <div style={{ position: "absolute", left: 72, top: 0, width: 12, height: 72, borderRadius: 8, background: "#264542", transform: "rotate(-10deg)" }} />
          <div style={{ position: "absolute", left: 228, top: 0, width: 12, height: 72, borderRadius: 8, background: "#264542", transform: "rotate(10deg)" }} />
          {[0, 1, 2, 3].map((dot) => (
            <div
              key={dot}
              style={{
                position: "absolute",
                left: 95 + dot * 38,
                top: 118,
                width: 12,
                height: 12,
                borderRadius: "50%",
                backgroundColor: dot < 3 ? `rgba(255, 196, 96, ${0.45 + signal * 0.5})` : `rgba(142, 230, 174, ${0.2 + phoneGlow * 0.8})`,
                boxShadow: dot === 3 && phoneGlow > 0.1 ? "0 0 20px #8ee6ae" : "none",
              }}
            />
          ))}
        </div>

        {/* Animated signal path from router to the sleeping phone. */}
        <svg
          width={1920}
          height={1080}
          viewBox="0 0 1920 1080"
          style={{ position: "absolute", inset: 0, opacity: signalOpacity }}
        >
          <path
            d="M 1250 700 C 1330 610, 1410 610, 1490 700"
            fill="none"
            stroke="#9be5c2"
            strokeWidth="9"
            strokeLinecap="round"
            strokeDasharray="20 18"
            strokeDashoffset={interpolate(signal, [0, 1], [340, 0])}
            filter="drop-shadow(0 0 12px rgba(122, 255, 197, 0.9))"
          />
        </svg>

        {/* Phone screen wakes when the signal reaches it. */}
        <div
          style={{
            position: "absolute",
            left: 1460,
            top: 660,
            width: 136,
            height: 230,
            borderRadius: 28,
            padding: 9,
            boxSizing: "border-box",
            background: "linear-gradient(145deg, #ecbf7b, #9e6739)",
            boxShadow: `0 15px 26px rgba(25, 15, 9, 0.4), 0 0 ${36 * phoneGlow}px rgba(123, 255, 190, 0.8)`,
            transform: `translateY(${interpolate(phoneWake, [0, 1], [34, 0])}px) rotate(${interpolate(phoneWake, [0, 1], [7, 0])}deg)`,
          }}
        >
          <div
            style={{
              width: "100%",
              height: "100%",
              borderRadius: 20,
              background: `linear-gradient(160deg, rgba(189,255,219,${0.14 + phoneGlow * 0.86}), rgba(57,142,112,${0.22 + phoneGlow * 0.78}))`,
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
            }}
          >
            <svg width="58" height="58" viewBox="0 0 58 58">
              <path d="M 12 29 Q 29 11 46 29 M 19 36 Q 29 26 39 36 M 26 43 Q 29 40 32 43" fill="none" stroke="#f6fffa" strokeWidth="4" strokeLinecap="round" opacity={phoneGlow} />
              <circle cx="29" cy="49" r="3" fill="#f6fffa" opacity={phoneGlow} />
            </svg>
          </div>
        </div>
      </AbsoluteFill>

      {/* Fixed graphic frame: stable chapter tag and a two-beat subtitle. */}
      <div
        style={{
          position: "absolute",
          top: 48,
          left: 70,
          padding: "12px 20px",
          borderRadius: 7,
          color: "#fff5df",
          background: "rgba(23, 38, 36, 0.88)",
          borderLeft: "7px solid #f0b34c",
          fontFamily: "Arial, 'Microsoft JhengHei', sans-serif",
          fontSize: 24,
          fontWeight: 800,
          letterSpacing: 1,
        }}
      >
        MINIATURE TECH STORY · 01
      </div>
      <div
        style={{
          position: "absolute",
          left: 0,
          right: 0,
          bottom: 45,
          margin: "0 auto",
          width: 980,
          padding: "18px 30px",
          boxSizing: "border-box",
          borderRadius: 12,
          textAlign: "center",
          color: "#fffaf0",
          background: "rgba(21, 30, 29, 0.78)",
          fontFamily: "Arial, 'Microsoft JhengHei', sans-serif",
          fontSize: 40,
          fontWeight: 800,
          letterSpacing: 1,
        }}
      >
        <span style={{ opacity: 1 - captionSwap }}>訊號太弱，裝置連不上。</span>
        <span style={{ position: "absolute", left: 0, right: 0, opacity: captionSwap }}>訊號回來了。</span>
      </div>
    </AbsoluteFill>
  );
};
