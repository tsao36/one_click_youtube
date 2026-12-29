import React from "react";
import { AbsoluteFill, staticFile } from "remotion";
import { ASSET_PREFIX, FONT_DISPLAY, FONT_SANS, THEME } from "./theme";

export const WifiFullbarsShortThumbnail: React.FC = () => {
  const fontCss = `
    @font-face { font-family: 'OpenHuninn'; src: url('${staticFile(`${ASSET_PREFIX}/fonts/jf-openhuninn-2.1.ttf`)}') format('truetype'); }
    @font-face { font-family: 'GenYoMin'; src: url('${staticFile(`${ASSET_PREFIX}/fonts/GenYoMin2TW-B.otf`)}') format('opentype'); font-weight: bold; }
  `;
  return (
    <AbsoluteFill style={{ background: "radial-gradient(circle at 26% 24%, #FFD23F 0%, #FDB800 58%, #EAA600 100%)" }}>
      <style>{fontCss}</style>
      <div style={{ position: "absolute", inset: 30, borderRadius: 34, border: `12px solid ${THEME.ink}` }} />
      <div style={{ position: "absolute", top: 126, left: 0, right: 0, display: "flex", justifyContent: "center" }}>
        <div style={{ display: "inline-flex", width: "fit-content", padding: "20px 46px", borderRadius: 999, backgroundColor: THEME.ink, color: THEME.amberBright, fontFamily: FONT_SANS, fontSize: 54, fontWeight: 900 }}>
          Wi-Fi 滿格真相
        </div>
      </div>
      <div style={{ position: "absolute", top: 290, left: 145, width: 790, height: 790, borderRadius: 999, overflow: "hidden", border: `16px solid ${THEME.ink}`, boxShadow: "0 22px 48px rgba(0,0,0,0.45)", background: "radial-gradient(circle at 50% 45%, #111F3A 0%, #050B16 74%)", display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center", gap: 36, padding: 48, boxSizing: "border-box" }}>
        <div style={{ display: "flex", alignItems: "flex-end", gap: 28, height: 280 }}>
          {[95, 150, 210, 270].map((h, i) => (
            <div key={i} style={{ width: 68, height: h, borderRadius: 16, backgroundColor: THEME.emerald, boxShadow: "0 0 24px rgba(52,211,153,0.45)" }} />
          ))}
        </div>
        <div style={{ fontFamily: FONT_SANS, fontSize: 66, fontWeight: 900, color: THEME.crimson }}>0.8 Mbps 卡死!</div>
        <div style={{ display: "inline-flex", width: "fit-content", padding: "12px 34px", borderRadius: 999, backgroundColor: THEME.crimson, color: "#FFFFFF", fontFamily: FONT_SANS, fontSize: 40, fontWeight: 900 }}>
          1台老機拖慢100倍
        </div>
      </div>
      <div style={{ position: "absolute", top: 1130, left: 52, right: 52, display: "flex", flexDirection: "column", alignItems: "center", gap: 18 }}>
        <div style={{ fontFamily: FONT_DISPLAY, fontSize: 96, fontWeight: 900, color: THEME.ink, textAlign: "center", lineHeight: 1.08 }}>滿格卻轉圈？</div>
        <div style={{ fontFamily: FONT_DISPLAY, fontSize: 120, fontWeight: 900, color: "#FFFFFF", WebkitTextStroke: `16px ${THEME.ink}`, paintOrder: "stroke fill", textShadow: `10px 10px 0 ${THEME.ink}`, textAlign: "center", lineHeight: 1.08 }}>元兇在隔壁！</div>
      </div>
    </AbsoluteFill>
  );
};
