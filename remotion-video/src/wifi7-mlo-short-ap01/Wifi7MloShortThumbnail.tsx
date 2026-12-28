import React from "react";
import { AbsoluteFill, staticFile } from "remotion";
import { ASSET_PREFIX, FONT_DISPLAY, FONT_SANS, THEME } from "./theme";

export const Wifi7MloShortThumbnail: React.FC = () => {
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

      {/* Top kicker pill */}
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
          Wi-Fi 7 MLO 硬傷
        </div>
      </div>

      {/* Clean native RF Self-Interference graphic (zero clipped baked text) */}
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
          background: "radial-gradient(circle at 50% 45%, #1A1026 0%, #070D1C 72%)",
          display: "flex",
          flexDirection: "column",
          alignItems: "center",
          justifyContent: "center",
          gap: 32,
          padding: 40,
          boxSizing: "border-box",
        }}
      >
        <div style={{ fontFamily: FONT_SANS, fontSize: 48, fontWeight: 900, color: "#FB7185" }}>
          ⚠ 自我干擾現場
        </div>
        <div style={{ display: "flex", alignItems: "center", justifyContent: "center", gap: 22, width: "100%" }}>
          <div
            style={{
              width: 240,
              height: 240,
              borderRadius: 34,
              backgroundColor: "rgba(239,68,68,0.22)",
              border: "8px solid #EF4444",
              display: "flex",
              flexDirection: "column",
              alignItems: "center",
              justifyContent: "center",
              gap: 8,
            }}
          >
            <div style={{ fontFamily: FONT_SANS, fontSize: 54, fontWeight: 900, color: "#EF4444" }}>5 GHz</div>
            <div style={{ fontFamily: FONT_SANS, fontSize: 38, fontWeight: 900, color: "#FFFFFF" }}>全力發射</div>
          </div>
          <div style={{ fontFamily: FONT_SANS, fontSize: 66, fontWeight: 900, color: "#FFD23F" }}>
            ⚡
          </div>
          <div
            style={{
              width: 240,
              height: 240,
              borderRadius: 34,
              backgroundColor: "rgba(56,189,248,0.18)",
              border: "8px solid #38BDF8",
              display: "flex",
              flexDirection: "column",
              alignItems: "center",
              justifyContent: "center",
              gap: 8,
            }}
          >
            <div style={{ fontFamily: FONT_SANS, fontSize: 54, fontWeight: 900, color: "#38BDF8" }}>6 GHz</div>
            <div style={{ fontFamily: FONT_SANS, fontSize: 38, fontWeight: 900, color: "#FFFFFF" }}>遭蓋台!</div>
          </div>
        </div>
        <div
          style={{
            display: "inline-flex",
            width: "fit-content",
            padding: "12px 34px",
            borderRadius: 999,
            backgroundColor: "#EF4444",
            color: "#FFFFFF",
            fontFamily: FONT_SANS,
            fontSize: 40,
            fontWeight: 900,
          }}
        >
          STR vs eMLSR 真相
        </div>
      </div>

      {/* Complementary bold 2-line hook */}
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
          天線互相干擾？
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
          被迫降級假同時
        </div>
      </div>
    </AbsoluteFill>
  );
};
