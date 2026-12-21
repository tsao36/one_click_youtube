import React from "react";
import { AbsoluteFill, Img, staticFile } from "remotion";
import { FONT_DISPLAY, FONT_SANS, THEME } from "./theme";

export const BununIkulunShort1Thumbnail: React.FC = () => {
  const fontCss = `
    @font-face {
      font-family: 'OpenHuninn';
      src: url('${staticFile("bunun-ikulun-short1/fonts/jf-openhuninn-2.1.ttf")}') format('truetype');
    }
    @font-face {
      font-family: 'GenYoMin';
      src: url('${staticFile("bunun-ikulun-short1/fonts/GenYoMin2TW-B.otf")}') format('opentype');
      font-weight: bold;
    }
  `;

  return (
    <AbsoluteFill style={{ backgroundColor: "#060A0E", overflow: "hidden" }}>
      <style>{fontCss}</style>

      {/* Background Key Art */}
      <Img
        src={staticFile("bunun-ikulun-short1/images/thumb_bg.png")}
        style={{
          position: "absolute",
          inset: 0,
          width: "100%",
          height: "100%",
          objectFit: "cover",
          filter: "contrast(1.18) saturate(1.14) brightness(0.76)",
        }}
      />

      {/* Strong left-heavy dark editorial vignette for mobile feed legibility */}
      <div
        style={{
          position: "absolute",
          inset: 0,
          background:
            "linear-gradient(96deg, rgba(6,10,14,0.96) 0%, rgba(6,10,14,0.84) 48%, rgba(6,10,14,0.28) 76%, rgba(6,10,14,0.52) 100%)",
        }}
      />

      {/* Gold-to-Jade diagonal divider */}
      <div
        style={{
          position: "absolute",
          top: -60,
          left: 848,
          width: 12,
          height: 860,
          background: `linear-gradient(180deg, ${THEME.jadeGlow} 0%, ${THEME.gold} 100%)`,
          transform: "rotate(9deg)",
          boxShadow: "0 0 32px rgba(250,204,21,0.75)",
        }}
      />

      {/* Main Content */}
      <div
        style={{
          position: "relative",
          width: "100%",
          height: "100%",
          padding: "42px 46px",
          display: "flex",
          justifyContent: "space-between",
          alignItems: "stretch",
          gap: 28,
        }}
      >
        {/* Left: High-CTR Mobile-First Headline */}
        <div
          style={{
            flex: 1.5,
            display: "flex",
            flexDirection: "column",
            justifyContent: "space-between",
          }}
        >
          <div style={{ display: "flex", alignItems: "center", gap: 14 }}>
            <div
              style={{
                padding: "10px 22px",
                backgroundColor: THEME.crimson,
                color: "#FFFFFF",
                fontFamily: FONT_SANS,
                fontSize: 30,
                fontWeight: 900,
                borderRadius: 12,
                boxShadow: "0 10px 26px rgba(239,68,68,0.62)",
              }}
            >
              台灣地底神秘傳說
            </div>
            <div
              style={{
                padding: "9px 20px",
                borderRadius: 12,
                backgroundColor: "rgba(250,204,21,0.18)",
                border: `3px solid ${THEME.gold}`,
                color: "#FEF08A",
                fontFamily: FONT_SANS,
                fontSize: 30,
                fontWeight: 900,
              }}
            >
              布農族 × 邵族
            </div>
          </div>

          <div>
            <div
              style={{
                fontFamily: FONT_DISPLAY,
                fontSize: 100,
                fontWeight: 900,
                color: "#FFFFFF",
                lineHeight: 1.06,
                letterSpacing: "-0.02em",
                whiteSpace: "nowrap",
                textShadow: "0 7px 0 #060A0E, 0 18px 40px rgba(0,0,0,0.98)",
              }}
            >
              只聞香氣果腹?!
            </div>
            <div
              style={{
                fontFamily: FONT_DISPLAY,
                fontSize: 94,
                fontWeight: 900,
                color: THEME.gold,
                lineHeight: 1.08,
                marginTop: 14,
                letterSpacing: "-0.02em",
                whiteSpace: "nowrap",
                textShadow: "0 7px 0 #060A0E, 0 18px 42px rgba(0,0,0,0.98)",
              }}
            >
              地底長尾神秘種族
            </div>
          </div>

          <div
            style={{
              display: "inline-flex",
              alignSelf: "flex-start",
              alignItems: "center",
              padding: "14px 28px",
              borderRadius: 16,
              backgroundColor: "rgba(6, 10, 14, 0.92)",
              border: `3px solid ${THEME.jadeGlow}`,
              fontFamily: FONT_SANS,
              fontSize: 36,
              fontWeight: 900,
              color: "#A7F3D0",
              boxShadow: "0 12px 28px rgba(0,0,0,0.75)",
            }}
          >
            為何永遠封死地底入口？
          </div>
        </div>

        {/* Right: Framed Folklore Portrait Card */}
        <div
          style={{
            width: 344,
            display: "flex",
            flexDirection: "column",
            justifyContent: "center",
          }}
        >
          <div
            style={{
              position: "relative",
              height: 556,
              borderRadius: 24,
              overflow: "hidden",
              border: `5px solid ${THEME.gold}`,
              boxShadow: "0 22px 54px rgba(0,0,0,0.92)",
            }}
          >
            <Img
              src={staticFile("bunun-ikulun-short1/images/img_02_ikulun_figure.png")}
              style={{
                width: "100%",
                height: "100%",
                objectFit: "cover",
                objectPosition: "50% 30%",
              }}
            />
            <div
              style={{
                position: "absolute",
                inset: 0,
                background:
                  "linear-gradient(180deg, transparent 58%, rgba(6,10,14,0.94) 100%)",
              }}
            />
            <div
              style={{
                position: "absolute",
                bottom: 20,
                left: 16,
                right: 16,
                textAlign: "center",
                fontFamily: FONT_SANS,
                fontSize: 34,
                fontWeight: 900,
                color: THEME.gold,
                textShadow: "0 4px 12px rgba(0,0,0,0.98)",
              }}
            >
              伊庫倫人傳說
            </div>
          </div>
        </div>
      </div>
    </AbsoluteFill>
  );
};
