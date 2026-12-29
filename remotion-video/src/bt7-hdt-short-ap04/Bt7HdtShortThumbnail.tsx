import React from "react";
import { AbsoluteFill, staticFile } from "remotion";
import { ASSET_PREFIX, FONT_DISPLAY, FONT_SANS, THEME } from "./theme";

export const Bt7HdtShortThumbnail: React.FC = () => {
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
          藍牙 7.0 HDT 突破
        </div>
      </div>
      <div style={{ position: "absolute", top: 290, left: 145, width: 790, height: 790, borderRadius: 999, overflow: "hidden", border: `16px solid ${THEME.ink}`, boxShadow: "0 22px 48px rgba(0,0,0,0.45)", background: "radial-gradient(circle at 50% 45%, #0D203B 0%, #050B16 74%)", display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center", gap: 34, padding: 48, boxSizing: "border-box" }}>
        <div style={{ display: "flex", alignItems: "flex-end", gap: 46, height: 290 }}>
          <div style={{ display: "flex", flexDirection: "column", alignItems: "center", gap: 12 }}>
            <div style={{ width: 130, height: 80, borderRadius: 18, backgroundColor: THEME.crimson }} />
            <div style={{ fontFamily: FONT_SANS, fontSize: 40, fontWeight: 900, color: "#FCA5A5" }}>2 Mbps</div>
          </div>
          <div style={{ display: "flex", flexDirection: "column", alignItems: "center", gap: 12 }}>
            <div style={{ width: 130, height: 260, borderRadius: 18, backgroundColor: THEME.emerald, boxShadow: "0 0 32px rgba(52,211,153,0.5)" }} />
            <div style={{ fontFamily: FONT_SANS, fontSize: 42, fontWeight: 900, color: THEME.emerald }}>7.5 Mbps</div>
          </div>
        </div>
        <div style={{ display: "inline-flex", width: "fit-content", padding: "12px 34px", borderRadius: 999, backgroundColor: THEME.cyan, color: THEME.ink, fontFamily: FONT_SANS, fontSize: 42, fontWeight: 900 }}>
          速度暴衝近 4 倍！
        </div>
      </div>
      <div style={{ position: "absolute", top: 1130, left: 52, right: 52, display: "flex", flexDirection: "column", alignItems: "center", gap: 18 }}>
        <div style={{ fontFamily: FONT_DISPLAY, fontSize: 96, fontWeight: 900, color: THEME.ink, textAlign: "center", lineHeight: 1.08 }}>藍牙音質差10年</div>
        <div style={{ fontFamily: FONT_DISPLAY, fontSize: 120, fontWeight: 900, color: "#FFFFFF", WebkitTextStroke: `16px ${THEME.ink}`, paintOrder: "stroke fill", textShadow: `10px 10px 0 ${THEME.ink}`, textAlign: "center", lineHeight: 1.08 }}>終於要解放？</div>
      </div>
    </AbsoluteFill>
  );
};
