import React from "react";
import { AbsoluteFill, Img, staticFile } from "remotion";
import { ASSET_PREFIX, FONT_DISPLAY, FONT_SANS, THEME } from "./theme";

export const BluetoothDisconnectShortThumbnail: React.FC = () => {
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
    <AbsoluteFill style={{ backgroundColor: "#040914", overflow: "hidden" }}>
      <style>{fontCss}</style>

      <AbsoluteFill
        style={{
          background:
            "radial-gradient(ellipse 68% 72% at 76% 52%, rgba(239,68,68,0.28) 0%, rgba(5,10,20,0.92) 64%, #030711 100%)",
        }}
      />

      <div
        style={{
          position: "absolute",
          top: -80,
          left: 730,
          width: 14,
          height: 900,
          background: `linear-gradient(180deg, ${THEME.crimson} 0%, ${THEME.gold} 55%, ${THEME.cyan} 100%)`,
          transform: "rotate(10deg)",
          boxShadow: "0 0 36px rgba(239,68,68,0.75)",
        }}
      />

      <div
        style={{
          position: "relative",
          width: "100%",
          height: "100%",
          padding: "48px 50px",
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          gap: 32,
        }}
      >
        {/* Left copy: complementary hook vs. title (max 3 concise text blocks) */}
        <div
          style={{
            flex: 1.25,
            height: "100%",
            display: "flex",
            flexDirection: "column",
            justifyContent: "space-between",
          }}
        >
          <div
            style={{
              alignSelf: "flex-start",
              padding: "12px 26px",
              borderRadius: 16,
              backgroundColor: THEME.crimson,
              fontFamily: FONT_SANS,
              fontSize: 38,
              fontWeight: 900,
              color: "#FFFFFF",
              boxShadow: "0 10px 28px rgba(239,68,68,0.65)",
            }}
          >
            SHORTS 真相揭密
          </div>

          <div>
            <div
              style={{
                fontFamily: FONT_DISPLAY,
                fontSize: 108,
                fontWeight: 900,
                color: "#FFFFFF",
                lineHeight: 1.06,
                textShadow: "0 8px 0 #030711, 0 18px 40px rgba(0,0,0,0.96)",
              }}
            >
              錯怪耳機
            </div>
            <div
              style={{
                fontFamily: FONT_DISPLAY,
                fontSize: 100,
                fontWeight: 900,
                color: THEME.gold,
                lineHeight: 1.08,
                marginTop: 8,
                whiteSpace: "nowrap",
                textShadow: "0 8px 0 #030711, 0 20px 46px rgba(0,0,0,0.98)",
              }}
            >
              整整十年！
            </div>
          </div>

          <div
            style={{
              alignSelf: "flex-start",
              padding: "14px 28px",
              borderRadius: 18,
              backgroundColor: "rgba(7, 13, 25, 0.94)",
              border: `4px solid ${THEME.cyan}`,
              fontFamily: FONT_SANS,
              fontSize: 44,
              fontWeight: 900,
              color: THEME.cyanSoft,
            }}
          >
            真兇在筆電跟手機裡
          </div>
        </div>

        {/* Right visual: 3D chip cutaway uncropped inside crimson frame */}
        <div
          style={{
            flex: 1.08,
            height: 360,
            position: "relative",
            borderRadius: 28,
            overflow: "hidden",
            border: `6px solid ${THEME.crimson}`,
            backgroundColor: "#060D1B",
            boxShadow: "0 22px 54px rgba(0,0,0,0.90), 0 0 48px rgba(239,68,68,0.55)",
          }}
        >
          <Img
            src={staticFile(`${ASSET_PREFIX}/stills/still_chip_clean.jpg`)}
            style={{ width: "100%", height: "100%", objectFit: "contain", backgroundColor: "#071021" }}
          />
          <div
            style={{
              position: "absolute",
              bottom: 16,
              right: 16,
              width: 82,
              height: 82,
              borderRadius: 999,
              backgroundColor: THEME.crimson,
              border: "5px solid #FFFFFF",
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
              fontSize: 48,
              fontWeight: 900,
              color: "#FFFFFF",
              boxShadow: "0 12px 28px rgba(0,0,0,0.85)",
            }}
          >
            ✕
          </div>
        </div>
      </div>
    </AbsoluteFill>
  );
};
