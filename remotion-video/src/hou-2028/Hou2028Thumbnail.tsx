import React from "react";
import { AbsoluteFill, Img, staticFile } from "remotion";
import { FONT_DISPLAY, FONT_MONO, FONT_SANS, THEME } from "./theme";

export const Hou2028Thumbnail: React.FC = () => {
  const fontCss = `
    @font-face {
      font-family: 'GenYoMin';
      src: url('${staticFile("hou-2028/fonts/GenYoMin2TW-B.otf")}') format('opentype');
      font-weight: bold;
    }
  `;

  return (
    <AbsoluteFill style={{ backgroundColor: "#070B12", overflow: "hidden" }}>
      <style>{fontCss}</style>

      {/* Background: Dramatic Political Chessboard War-Room */}
      <Img
        src={staticFile("hou-2028/broll/broll_01_political_chessboard.png")}
        style={{
          position: "absolute",
          inset: 0,
          width: "100%",
          height: "100%",
          objectFit: "cover",
          filter: "contrast(1.24) saturate(1.18) brightness(0.76)",
        }}
      />

      {/* Strong left-heavy editorial dark gradient for instant mobile feed legibility */}
      <div
        style={{
          position: "absolute",
          inset: 0,
          background:
            "linear-gradient(96deg, rgba(7,11,18,0.95) 0%, rgba(7,11,18,0.78) 48%, rgba(7,11,18,0.28) 72%, rgba(7,11,18,0.52) 100%)",
        }}
      />

      {/* Red-to-Cyan Diagonal Power Slash */}
      <div
        style={{
          position: "absolute",
          top: -60,
          left: 840,
          width: 12,
          height: 860,
          background: `linear-gradient(180deg, ${THEME.crimson} 0%, ${THEME.cyan} 100%)`,
          transform: "rotate(10deg)",
          boxShadow: "0 0 32px rgba(34,211,238,0.75)",
        }}
      />

      {/* Main Content */}
      <div
        style={{
          position: "relative",
          width: "100%",
          height: "100%",
          padding: "40px 48px",
          display: "flex",
          justifyContent: "space-between",
          alignItems: "stretch",
          gap: 28,
        }}
      >
        {/* Left: Ultra-Readable Mobile-First CTR Headline */}
        <div style={{ flex: 1.5, display: "flex", flexDirection: "column", justifyContent: "space-between" }}>
          <div style={{ display: "flex", alignItems: "center", gap: 14 }}>
            <div
              style={{
                padding: "10px 22px",
                backgroundColor: THEME.crimson,
                color: "#FFFFFF",
                fontFamily: FONT_SANS,
                fontSize: 30,
                fontWeight: 900,
                borderRadius: 10,
                boxShadow: "0 10px 26px rgba(239,68,68,0.6)",
              }}
            >
              2028 藍營最大逆轉
            </div>
            <div
              style={{
                padding: "9px 18px",
                borderRadius: 10,
                backgroundColor: "rgba(34,211,238,0.20)",
                border: `2.5px solid ${THEME.cyan}`,
                color: "#E0F2FE",
                fontFamily: FONT_MONO,
                fontSize: 28,
                fontWeight: 900,
              }}
            >
              全看錯了
            </div>
          </div>

          <div>
            <div
              style={{
                fontFamily: FONT_DISPLAY,
                fontSize: 100,
                fontWeight: 900,
                color: "#FFFFFF",
                lineHeight: 1.08,
                letterSpacing: "-0.02em",
                whiteSpace: "nowrap",
                textShadow: "0 7px 0 #070B12, 0 18px 40px rgba(0,0,0,0.98)",
              }}
            >
              鄭敗・盧蔣不動
            </div>
            <div
              style={{
                fontFamily: FONT_DISPLAY,
                fontSize: 94,
                fontWeight: 900,
                color: "#FACC15",
                lineHeight: 1.1,
                marginTop: 14,
                letterSpacing: "-0.02em",
                whiteSpace: "nowrap",
                textShadow: "0 7px 0 #070B12, 0 18px 42px rgba(0,0,0,0.98)",
              }}
            >
              最大贏家竟是他?!
            </div>

            <div
              style={{
                display: "inline-flex",
                alignItems: "center",
                gap: 16,
                marginTop: 26,
                padding: "14px 26px",
                borderRadius: 14,
                backgroundColor: "rgba(10, 15, 26, 0.94)",
                border: `3px solid ${THEME.cyan}`,
                boxShadow: "0 12px 28px rgba(0,0,0,0.7)",
              }}
            >
              <span style={{ fontFamily: FONT_SANS, fontSize: 34, fontWeight: 900, color: THEME.cyan }}>
                12/25 卸任零包袱
              </span>
              <span style={{ color: "#64748B", fontSize: 30 }}>|</span>
              <span style={{ fontFamily: FONT_SANS, fontSize: 34, fontWeight: 900, color: "#FDE047" }}>
                坐等戰場清場
              </span>
            </div>
          </div>

          {/* Bottom High-Contrast Badges (all >= 28px readable on mobile thumbnail strip) */}
          <div style={{ display: "flex", alignItems: "center", gap: 16 }}>
            <div
              style={{
                padding: "10px 20px",
                borderRadius: 10,
                backgroundColor: "rgba(18, 26, 43, 0.94)",
                border: `2px solid ${THEME.crimson}`,
                fontFamily: FONT_SANS,
                fontSize: 28,
                fontWeight: 900,
                color: "#FCA5A5",
              }}
            >
              台中失守衝擊
            </div>
            <div
              style={{
                padding: "10px 20px",
                borderRadius: 10,
                backgroundColor: "rgba(18, 26, 43, 0.94)",
                border: `2px solid ${THEME.cyan}`,
                fontFamily: FONT_SANS,
                fontSize: 28,
                fontWeight: 900,
                color: "#A5F3FC",
              }}
            >
              守住 400 萬新北票倉
            </div>
          </div>
        </div>

        {/* Right: Host Card + Hou Yu-ih Darkhorse Callout */}
        <div style={{ width: 348, display: "flex", flexDirection: "column", justifyContent: "center" }}>
          <div
            style={{
              position: "relative",
              height: 550,
              borderRadius: 22,
              overflow: "hidden",
              border: `5px solid ${THEME.cyan}`,
              boxShadow: "0 22px 54px rgba(0,0,0,0.9)",
            }}
          >
            <Img
              src={staticFile("hou-2028/avatar/portrait.png")}
              style={{
                width: "100%",
                height: "100%",
                objectFit: "cover",
                objectPosition: "50% 16%",
                transform: "scale(1.12)",
              }}
            />
            <div
              style={{
                position: "absolute",
                inset: 0,
                background: "linear-gradient(180deg, transparent 52%, rgba(7,11,18,0.95) 100%)",
              }}
            />
            <div
              style={{
                position: "absolute",
                top: 16,
                right: 16,
                padding: "8px 16px",
                borderRadius: 10,
                backgroundColor: THEME.crimson,
                color: "#FFFFFF",
                fontFamily: FONT_MONO,
                fontSize: 28,
                fontWeight: 900,
              }}
            >
              2028 關鍵局
            </div>
            <div
              style={{
                position: "absolute",
                left: 18,
                right: 18,
                bottom: 18,
                fontFamily: FONT_SANS,
                fontSize: 34,
                fontWeight: 900,
                color: "#FACC15",
                textAlign: "center",
                textShadow: "0 2px 10px rgba(0,0,0,0.95)",
              }}
            >
              韜光養晦收割戰局
            </div>
          </div>
        </div>
      </div>

      <div
        style={{
          position: "absolute",
          inset: 0,
          border: "5px solid rgba(34,211,238,0.65)",
          pointerEvents: "none",
        }}
      />
    </AbsoluteFill>
  );
};
