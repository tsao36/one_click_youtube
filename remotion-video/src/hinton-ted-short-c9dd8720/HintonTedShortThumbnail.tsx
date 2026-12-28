import React from "react";
import { AbsoluteFill, Img, staticFile } from "remotion";
import { ASSET_PREFIX, FONT_DISPLAY, FONT_SANS, THEME } from "./theme";

export const HintonTedShortThumbnail: React.FC = () => {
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

      {/* Outer black editorial border */}
      <div
        style={{
          position: "absolute",
          inset: 30,
          borderRadius: 34,
          border: `12px solid ${THEME.ink}`,
        }}
      />

      {/* Speech bubble kicker */}
      <div
        style={{
          position: "absolute",
          top: 138,
          left: 0,
          right: 0,
          display: "flex",
          justifyContent: "center",
        }}
      >
        <div
          style={{
            padding: "20px 44px",
            borderRadius: 999,
            backgroundColor: THEME.ink,
            color: THEME.yellow,
            fontFamily: FONT_SANS,
            fontSize: 54,
            fontWeight: 900,
          }}
        >
          2026 TED 現場警告
        </div>
      </div>

      {/* Circular solo portrait */}
      <div
        style={{
          position: "absolute",
          top: 300,
          left: 160,
          width: 760,
          height: 760,
          borderRadius: 999,
          overflow: "hidden",
          border: `16px solid ${THEME.ink}`,
          boxShadow: `0 22px 48px rgba(0,0,0,0.45)`,
          backgroundColor: "#060B18",
        }}
      >
        <Img
          src={staticFile(`${ASSET_PREFIX}/stills/cand_852.png`)}
          style={{
            width: "100%",
            height: "100%",
            objectFit: "cover",
            objectPosition: "52% 16%",
            transform: "scale(1.18)",
          }}
        />
      </div>

      {/* Complementary bold 2-line hook (single open loop, zero spoilers) */}
      <div
        style={{
          position: "absolute",
          top: 1125,
          left: 60,
          right: 60,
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
          美中竟非合作不可？
        </div>
        <div
          style={{
            fontFamily: FONT_DISPLAY,
            fontSize: 118,
            fontWeight: 900,
            color: "#FFFFFF",
            WebkitTextStroke: `16px ${THEME.ink}`,
            paintOrder: "stroke fill",
            textShadow: `10px 10px 0 ${THEME.ink}`,
            textAlign: "center",
            lineHeight: 1.08,
          }}
        >
          超智慧唯一鐵律
        </div>
      </div>
    </AbsoluteFill>
  );
};
