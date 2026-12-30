import React from "react";
import { AbsoluteFill, staticFile } from "remotion";
import { ASSET_PREFIX, FONT_DISPLAY, FONT_SANS, THEME } from "./theme";

export const FiveGSlowerShortThumbnail: React.FC = () => {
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
          5G 底層解密
        </div>
      </div>
      <div style={{ position: "absolute", top: 286, left: 145, width: 790, height: 790, borderRadius: 999, overflow: "hidden", border: `16px solid ${THEME.ink}`, boxShadow: "0 22px 48px rgba(0,0,0,0.45)", background: "radial-gradient(circle at 50% 45%, #0D203B 0%, #050B16 74%)", display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center", gap: 36, padding: 52, boxSizing: "border-box" }}>
        <div style={{ display: "flex", alignItems: "flex-end", gap: 50, height: 270 }}>
          <div style={{ display: "flex", flexDirection: "column", alignItems: "center", gap: 14 }}>
            <div style={{ width: 150, height: 100, borderRadius: 20, backgroundColor: THEME.crimson, display: "flex", alignItems: "center", justifyContent: "center", fontFamily: FONT_DISPLAY, fontSize: 52, fontWeight: 900, color: "#FFFFFF" }}>5G</div>
            <div style={{ fontFamily: FONT_SANS, fontSize: 38, fontWeight: 900, color: "#FCA5A5" }}>轉圈卡爆</div>
          </div>
          <div style={{ display: "flex", flexDirection: "column", alignItems: "center", gap: 14 }}>
            <div style={{ width: 150, height: 250, borderRadius: 20, backgroundColor: THEME.emerald, boxShadow: "0 0 32px rgba(52,211,153,0.5)", display: "flex", alignItems: "center", justifyContent: "center", fontFamily: FONT_DISPLAY, fontSize: 52, fontWeight: 900, color: THEME.ink }}>4G</div>
            <div style={{ fontFamily: FONT_SANS, fontSize: 38, fontWeight: 900, color: THEME.emerald }}>反而更穩</div>
          </div>
        </div>
        <div style={{ display: "inline-flex", width: "fit-content", padding: "12px 34px", borderRadius: 999, backgroundColor: THEME.cyan, color: THEME.ink, fontFamily: FONT_SANS, fontSize: 40, fontWeight: 900 }}>
          NSA 錨點＋切換耗損
        </div>
      </div>
      <div style={{ position: "absolute", top: 1130, left: 52, right: 52, display: "flex", flexDirection: "column", alignItems: "center", gap: 18 }}>
        <div style={{ fontFamily: FONT_DISPLAY, fontSize: 106, fontWeight: 900, color: THEME.ink, textAlign: "center", lineHeight: 1.08 }}>假 5G 切換</div>
        <div style={{ fontFamily: FONT_DISPLAY, fontSize: 122, fontWeight: 900, color: "#FFFFFF", WebkitTextStroke: `16px ${THEME.ink}`, paintOrder: "stroke fill", textShadow: `10px 10px 0 ${THEME.ink}`, textAlign: "center", lineHeight: 1.08 }}>拖垮網速！</div>
      </div>
    </AbsoluteFill>
  );
};
