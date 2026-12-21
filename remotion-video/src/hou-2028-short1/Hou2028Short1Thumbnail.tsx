import React from "react";
import { AbsoluteFill, Img, staticFile } from "remotion";
import { FONT_DISPLAY, FONT_SANS, THEME } from "./theme";

export const Hou2028Short1Thumbnail: React.FC = () => {
  const fontCss = `
    @font-face {
      font-family: 'OpenHuninn';
      src: url('${staticFile("hou-2028/fonts/jf-openhuninn-2.1.ttf")}') format('truetype');
    }
    @font-face {
      font-family: 'GenYoMin';
      src: url('${staticFile("hou-2028/fonts/GenYoMin2TW-B.otf")}') format('opentype');
      font-weight: bold;
    }
  `;

  return (
    <AbsoluteFill style={{ backgroundColor: THEME.bg, overflow: "hidden" }}>
      <style>{fontCss}</style>

      <Img
        src={staticFile("hou-2028/broll/broll_01_political_chessboard.png")}
        style={{
          position: "absolute",
          inset: 0,
          width: "100%",
          height: "100%",
          objectFit: "cover",
          filter: "contrast(1.24) saturate(1.16) brightness(0.66)",
        }}
      />

      <div
        style={{
          position: "absolute",
          inset: 0,
          background:
            "linear-gradient(96deg, rgba(7,11,18,0.97) 0%, rgba(7,11,18,0.85) 50%, rgba(7,11,18,0.28) 76%, rgba(7,11,18,0.56) 100%)",
        }}
      />

      <div
        style={{
          position: "absolute",
          top: -60,
          left: 842,
          width: 12,
          height: 860,
          background: `linear-gradient(180deg, ${THEME.crimson} 0%, ${THEME.gold} 100%)`,
          transform: "rotate(10deg)",
          boxShadow: "0 0 34px rgba(239,68,68,0.85)",
        }}
      />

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
                fontSize: 32,
                fontWeight: 900,
                borderRadius: 12,
                boxShadow: "0 10px 26px rgba(239,68,68,0.65)",
              }}
            >
              SHORTS 60秒推演
            </div>
            <div
              style={{
                padding: "9px 20px",
                borderRadius: 12,
                backgroundColor: "rgba(250,204,21,0.18)",
                border: `3px solid ${THEME.gold}`,
                color: "#FEF08A",
                fontFamily: FONT_SANS,
                fontSize: 32,
                fontWeight: 900,
              }}
            >
              2028 大選
            </div>
          </div>

          <div>
            <div
              style={{
                fontFamily: FONT_DISPLAY,
                fontSize: 72,
                fontWeight: 900,
                color: "#FFFFFF",
                lineHeight: 1.08,
                letterSpacing: "-0.02em",
                whiteSpace: "nowrap",
                textShadow: "0 7px 0 #070B12, 0 18px 42px rgba(0,0,0,0.98)",
              }}
            >
              鄭麗文必敗・盧蔣不動
            </div>
            <div
              style={{
                fontFamily: FONT_DISPLAY,
                fontSize: 78,
                fontWeight: 900,
                color: THEME.gold,
                lineHeight: 1.08,
                marginTop: 16,
                letterSpacing: "-0.02em",
                whiteSpace: "nowrap",
                textShadow: "0 7px 0 #070B12, 0 18px 42px rgba(0,0,0,0.98)",
              }}
            >
              2028最大贏家侯友宜?!
            </div>
          </div>

          <div
            style={{
              display: "inline-flex",
              alignSelf: "flex-start",
              alignItems: "center",
              gap: 16,
              padding: "14px 28px",
              borderRadius: 16,
              backgroundColor: "rgba(7, 11, 18, 0.94)",
              border: `3px solid ${THEME.cyan}`,
              fontFamily: FONT_SANS,
              fontSize: 36,
              fontWeight: 900,
              color: THEME.cyanSoft,
              boxShadow: "0 12px 28px rgba(0,0,0,0.75)",
            }}
          >
            徹底韜光養晦・最後還沒倒下的人
          </div>
        </div>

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
              src={staticFile("hou-2028/avatar/portrait.png")}
              style={{
                width: "100%",
                height: "100%",
                objectFit: "cover",
                objectPosition: "54% 18%",
                transform: "scale(1.18)",
              }}
            />
            <div
              style={{
                position: "absolute",
                inset: 0,
                background:
                  "linear-gradient(180deg, transparent 58%, rgba(7,11,18,0.94) 100%)",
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
              藍營權力重組
            </div>
          </div>
        </div>
      </div>
    </AbsoluteFill>
  );
};
