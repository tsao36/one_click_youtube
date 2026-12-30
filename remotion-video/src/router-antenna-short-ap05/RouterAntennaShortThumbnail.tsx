import React from "react";
import { AbsoluteFill, staticFile } from "remotion";
import { ASSET_PREFIX, FONT_DISPLAY, FONT_SANS, THEME } from "./theme";

export const RouterAntennaShortThumbnail: React.FC = () => {
  const fontCss = `
    @font-face { font-family: 'OpenHuninn'; src: url('${staticFile(`${ASSET_PREFIX}/fonts/jf-openhuninn-2.1.ttf`)}') format('truetype'); }
    @font-face { font-family: 'GenYoMin'; src: url('${staticFile(`${ASSET_PREFIX}/fonts/GenYoMin2TW-B.otf`)}') format('opentype'); font-weight: bold; }
  `;
  return (
    <AbsoluteFill style={{ background: "radial-gradient(circle at 26% 24%, #FFD23F 0%, #FDB800 58%, #EAA600 100%)" }}>
      <style>{fontCss}</style>
      <div style={{ position: "absolute", inset: 30, borderRadius: 34, border: `12px solid ${THEME.ink}` }} />
      <div style={{ position: "absolute", top: 120, left: 0, right: 0, display: "flex", justifyContent: "center" }}>
        <div style={{ display: "inline-flex", width: "fit-content", padding: "20px 46px", borderRadius: 999, backgroundColor: THEME.ink, color: THEME.amberBright, fontFamily: FONT_SANS, fontSize: 54, fontWeight: 900 }}>
          Wi-Fi 物理真相
        </div>
      </div>
      <div style={{ position: "absolute", top: 286, left: 145, width: 790, height: 790, borderRadius: 999, overflow: "hidden", border: `16px solid ${THEME.ink}`, boxShadow: "0 22px 48px rgba(0,0,0,0.45)", background: "radial-gradient(circle at 50% 45%, #0D203B 0%, #050B16 74%)", display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center" }}>
        <div style={{ fontFamily: FONT_SANS, fontSize: 42, fontWeight: 900, color: "#FCA5A5", marginBottom: 24, padding: "8px 26px", borderRadius: 16, backgroundColor: "rgba(239,68,68,0.28)", border: `4px solid ${THEME.crimson}` }}>NULL 訊號空洞 ↑</div>
        <div style={{ display: "flex", alignItems: "center", justifyContent: "center" }}>
          <div style={{ width: 220, height: 220, borderRadius: 999, backgroundColor: "rgba(56,189,248,0.42)", border: `10px solid ${THEME.cyan}`, display: "flex", alignItems: "center", justifyContent: "center", fontFamily: FONT_SANS, fontSize: 38, fontWeight: 900, color: "#FFFFFF" }}>最強側面</div>
          <div style={{ width: 30, height: 340, borderRadius: 14, backgroundColor: THEME.amber, border: "4px solid #FFF7ED", margin: "0 8px" }} />
          <div style={{ width: 220, height: 220, borderRadius: 999, backgroundColor: "rgba(251,146,60,0.42)", border: `10px solid ${THEME.orange}`, display: "flex", alignItems: "center", justifyContent: "center", fontFamily: FONT_SANS, fontSize: 38, fontWeight: 900, color: "#FFFFFF" }}>最強側面</div>
        </div>
        <div style={{ width: 220, height: 52, borderRadius: 14, backgroundColor: "#1E293B", border: "5px solid #94A3B8", marginTop: -22 }} />
        <div style={{ marginTop: 26, display: "inline-flex", width: "fit-content", padding: "12px 34px", borderRadius: 999, backgroundColor: THEME.cyan, color: THEME.ink, fontFamily: FONT_SANS, fontSize: 40, fontWeight: 900 }}>
          真實形狀是甜甜圈！
        </div>
      </div>
      <div style={{ position: "absolute", top: 1130, left: 52, right: 52, display: "flex", flexDirection: "column", alignItems: "center", gap: 18 }}>
        <div style={{ fontFamily: FONT_DISPLAY, fontSize: 108, fontWeight: 900, color: THEME.ink, textAlign: "center", lineHeight: 1.08 }}>天線尖端</div>
        <div style={{ fontFamily: FONT_DISPLAY, fontSize: 122, fontWeight: 900, color: "#FFFFFF", WebkitTextStroke: `16px ${THEME.ink}`, paintOrder: "stroke fill", textShadow: `10px 10px 0 ${THEME.ink}`, textAlign: "center", lineHeight: 1.08 }}>其實是死角！</div>
      </div>
    </AbsoluteFill>
  );
};
