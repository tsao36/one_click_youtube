import React from "react";
import { AbsoluteFill, Img, staticFile } from "remotion";
import { FONT_DISPLAY, FONT_MONO, FONT_SANS, THEME } from "./theme";

export const ChinaAiBlackmarketThumbnail: React.FC = () => {
  const fontCss = `
    @font-face {
      font-family: 'GenYoMin';
      src: url('${staticFile("china-ai-blackmarket/fonts/GenYoMin2TW-B.otf")}') format('opentype');
      font-weight: bold;
    }
  `;

  return (
    <AbsoluteFill style={{ backgroundColor: "#070B12", overflow: "hidden" }}>
      <style>{fontCss}</style>

      {/* Background: High-density Southeast Asia AI Server Racks */}
      <Img
        src={staticFile("china-ai-blackmarket/broll/broll_02_sea_datacenter.png")}
        style={{
          position: "absolute",
          inset: 0,
          width: "100%",
          height: "100%",
          objectFit: "cover",
          filter: "contrast(1.25) saturate(1.15) brightness(0.70)",
        }}
      />

      {/* Strong left-heavy editorial dark gradient for instant mobile feed legibility */}
      <div
        style={{
          position: "absolute",
          inset: 0,
          background:
            "linear-gradient(96deg, rgba(7,11,18,0.96) 0%, rgba(7,11,18,0.82) 48%, rgba(7,11,18,0.30) 74%, rgba(7,11,18,0.55) 100%)",
        }}
      />

      {/* Crimson-to-Amber Diagonal Power Slash */}
      <div
        style={{
          position: "absolute",
          top: -60,
          left: 842,
          width: 12,
          height: 860,
          background: `linear-gradient(180deg, ${THEME.crimson} 0%, ${THEME.amber} 100%)`,
          transform: "rotate(10deg)",
          boxShadow: "0 0 34px rgba(239,68,68,0.82)",
        }}
      />

      {/* Main Content */}
      <div
        style={{
          position: "relative",
          width: "100%",
          height: "100%",
          padding: "40px 46px",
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
                boxShadow: "0 10px 26px rgba(239,68,68,0.65)",
              }}
            >
              價差超過 6 倍
            </div>
            <div
              style={{
                padding: "9px 18px",
                borderRadius: 10,
                backgroundColor: "rgba(250,204,21,0.18)",
                border: `2.5px solid ${THEME.amber}`,
                color: "#FEF08A",
                fontFamily: FONT_MONO,
                fontSize: 28,
                fontWeight: 900,
              }}
            >
              B300 黑市直擊
            </div>
          </div>

          <div>
            <div
              style={{
                fontFamily: FONT_DISPLAY,
                fontSize: 102,
                fontWeight: 900,
                color: "#FFFFFF",
                lineHeight: 1.06,
                letterSpacing: "-0.02em",
                whiteSpace: "nowrap",
                textShadow: "0 7px 0 #070B12, 0 18px 40px rgba(0,0,0,0.98)",
              }}
            >
              50萬飆 320萬美元
            </div>
            <div
              style={{
                fontFamily: FONT_DISPLAY,
                fontSize: 100,
                fontWeight: 900,
                color: "#FACC15",
                lineHeight: 1.08,
                marginTop: 14,
                letterSpacing: "-0.02em",
                whiteSpace: "nowrap",
                textShadow: "0 7px 0 #070B12, 0 18px 42px rgba(0,0,0,0.98)",
              }}
            >
              寧冒險不用國產?!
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
                border: `3px solid ${THEME.crimson}`,
                boxShadow: "0 12px 28px rgba(0,0,0,0.72)",
              }}
            >
              <span style={{ fontFamily: FONT_SANS, fontSize: 34, fontWeight: 900, color: "#FCA5A5" }}>
                利潤堪比販毒
              </span>
              <span style={{ color: "#64748B", fontSize: 30 }}>|</span>
              <span style={{ fontFamily: FONT_SANS, fontSize: 34, fontWeight: 900, color: THEME.cyan }}>
                絕不當國產「炮灰」
              </span>
            </div>
          </div>

          <div style={{ display: "flex", alignItems: "center", gap: 16 }}>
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
              東南亞租賃封鎖
            </div>
            <div
              style={{
                padding: "10px 20px",
                borderRadius: 10,
                backgroundColor: "rgba(18, 26, 43, 0.94)",
                border: `2px solid ${THEME.orange}`,
                fontFamily: FONT_SANS,
                fontSize: 28,
                fontWeight: 900,
                color: "#FED7AA",
              }}
            >
              10萬卡通信鴻溝
            </div>
          </div>
        </div>

        {/* Right: Host Card */}
        <div style={{ width: 348, display: "flex", flexDirection: "column", justifyContent: "center" }}>
          <div
            style={{
              position: "relative",
              height: 550,
              borderRadius: 22,
              overflow: "hidden",
              border: `5px solid ${THEME.amber}`,
              boxShadow: "0 22px 54px rgba(0,0,0,0.92)",
            }}
          >
            <Img
              src={staticFile("china-ai-blackmarket/avatar/portrait.png")}
              style={{
                width: "100%",
                height: "100%",
                objectFit: "cover",
                objectPosition: "54% 18%",
                transform: "scale(1.22)",
              }}
            />
            <div
              style={{
                position: "absolute",
                inset: 0,
                background:
                  "linear-gradient(180deg, transparent 58%, rgba(7,11,18,0.92) 100%)",
              }}
            />
            <div
              style={{
                position: "absolute",
                bottom: 18,
                left: 18,
                right: 18,
                textAlign: "center",
                fontFamily: FONT_SANS,
                fontSize: 30,
                fontWeight: 900,
                color: "#FACC15",
                textShadow: "0 3px 10px rgba(0,0,0,0.98)",
              }}
            >
              中美算力戰幕後
            </div>
          </div>
        </div>
      </div>
    </AbsoluteFill>
  );
};
