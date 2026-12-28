import React from "react";
import { AbsoluteFill, Img, staticFile } from "remotion";
import { ASSET_PREFIX, FONT_DISPLAY, FONT_SANS, THEME } from "./theme";

export const CubaAirstrikeShortThumbnail: React.FC = () => {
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
    <AbsoluteFill
      style={{
        background: "radial-gradient(circle at 26% 24%, #FFD23F 0%, #FDB800 58%, #EAA600 100%)",
      }}
    >
      <style>{fontCss}</style>

      <div
        style={{
          position: "absolute",
          inset: 30,
          borderRadius: 34,
          border: `12px solid ${THEME.ink}`,
        }}
      />

      <div
        style={{
          position: "absolute",
          top: 126,
          left: 0,
          right: 0,
          display: "flex",
          justifyContent: "center",
        }}
      >
        <div
          style={{
            display: "inline-flex",
            width: "fit-content",
            padding: "20px 46px",
            borderRadius: 999,
            backgroundColor: THEME.ink,
            color: THEME.amberBright,
            fontFamily: FONT_SANS,
            fontSize: 54,
            fontWeight: 900,
          }}
        >
          美軍空襲古巴真相
        </div>
      </div>

      <div
        style={{
          position: "absolute",
          top: 290,
          left: 145,
          width: 790,
          height: 790,
          borderRadius: 999,
          overflow: "hidden",
          border: `16px solid ${THEME.ink}`,
          boxShadow: "0 22px 48px rgba(0,0,0,0.45)",
          backgroundColor: "#060B18",
        }}
      >
        <Img
          src={staticFile(`${ASSET_PREFIX}/broll/thumb_hero.png`)}
          style={{
            width: "100%",
            height: "100%",
            objectFit: "cover",
            objectPosition: "50% 30%",
            transform: "scale(1.12)",
          }}
        />
      </div>

      <div
        style={{
          position: "absolute",
          top: 1130,
          left: 52,
          right: 52,
          display: "flex",
          flexDirection: "column",
          alignItems: "center",
          gap: 18,
        }}
      >
        <div
          style={{
            fontFamily: FONT_DISPLAY,
            fontSize: 96,
            fontWeight: 900,
            color: THEME.ink,
            textAlign: "center",
            lineHeight: 1.08,
          }}
        >
          真正目標是它？
        </div>
        <div
          style={{
            fontFamily: FONT_DISPLAY,
            fontSize: 120,
            fontWeight: 900,
            color: "#FFFFFF",
            WebkitTextStroke: `16px ${THEME.ink}`,
            paintOrder: "stroke fill",
            textShadow: `10px 10px 0 ${THEME.ink}`,
            textAlign: "center",
            lineHeight: 1.08,
          }}
        >
          掌控37%經濟
        </div>
      </div>
    </AbsoluteFill>
  );
};
