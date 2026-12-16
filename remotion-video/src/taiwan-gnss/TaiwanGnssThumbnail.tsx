import React from "react";
import { AbsoluteFill, Img, staticFile } from "remotion";
import { FONT_DISPLAY, FONT_MONO, FONT_SANS, THEME } from "./theme";

export const TaiwanGnssThumbnail: React.FC = () => {
  const fontCss = `
    @font-face {
      font-family: 'GenYoMin';
      src: url('${staticFile("taiwan-gnss/fonts/GenYoMin2TW-B.otf")}') format('opentype');
      font-weight: bold;
    }
  `;

  return (
    <AbsoluteFill style={{ backgroundColor: "#070A0F", overflow: "hidden" }}>
      <style>{fontCss}</style>

      {/* Background: Authentic Taiwan apartment rooftop + white mushroom antenna positioned cleanly in open gap */}
      <Img
        src={staticFile("taiwan-gnss/broll/broll_01_taiwan_rooftop.png")}
        style={{
          position: "absolute",
          left: -360,
          top: -210,
          width: 1660,
          height: 940,
          maxWidth: "none",
          objectFit: "cover",
          transform: "scaleX(-1)",
          filter: "contrast(1.22) saturate(1.16) brightness(0.82)",
        }}
      />

      {/* Strong left-heavy editorial dark gradient preserving rooftop antenna clarity */}
      <div
        style={{
          position: "absolute",
          inset: 0,
          background:
            "linear-gradient(96deg, rgba(7,10,15,0.92) 0%, rgba(7,10,15,0.68) 42%, rgba(7,10,15,0.16) 66%, rgba(7,10,15,0.34) 100%)",
        }}
      />

      {/* Tactical targeting reticle locking directly onto the white rooftop mushroom antenna */}
      <div
        style={{
          position: "absolute",
          left: 636,
          top: 142,
          width: 176,
          height: 176,
          borderRadius: "50%",
          border: `4px dashed ${THEME.crimson}`,
          boxShadow: "0 0 34px rgba(239,68,68,0.7), inset 0 0 24px rgba(239,68,68,0.22)",
          pointerEvents: "none",
        }}
      >
        <div
          style={{
            position: "absolute",
            top: -16,
            left: "50%",
            transform: "translateX(-50%)",
            backgroundColor: THEME.crimson,
            color: "#FFFFFF",
            fontFamily: FONT_SANS,
            fontSize: 18,
            fontWeight: 900,
            padding: "4px 12px",
            borderRadius: 6,
            whiteSpace: "nowrap",
            boxShadow: "0 4px 14px rgba(0,0,0,0.6)",
          }}
        >
          神秘屋頂天線
        </div>
      </div>
      <div
        style={{
          position: "absolute",
          top: -140,
          left: -100,
          width: 680,
          height: 680,
          borderRadius: "50%",
          background: "radial-gradient(circle, rgba(239,68,68,0.28) 0%, transparent 70%)",
        }}
      />

      {/* Tactical grid lines */}
      <div
        style={{
          position: "absolute",
          inset: 0,
          backgroundImage:
            "linear-gradient(to right, rgba(255,255,255,0.03) 1px, transparent 1px), linear-gradient(to bottom, rgba(255,255,255,0.03) 1px, transparent 1px)",
          backgroundSize: "56px 56px",
        }}
      />

      {/* Diagonal warning slash */}
      <div
        style={{
          position: "absolute",
          top: -50,
          left: 810,
          width: 12,
          height: 860,
          background: `linear-gradient(180deg, ${THEME.crimson} 0%, ${THEME.orange} 100%)`,
          transform: "rotate(10deg)",
          boxShadow: "0 0 30px rgba(239,68,68,0.65)",
        }}
      />

      {/* Main Content */}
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
        {/* Left: Impact Headline */}
        <div style={{ flex: 1.45, display: "flex", flexDirection: "column", justifyContent: "space-between" }}>
          <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
            <div
              style={{
                padding: "9px 20px",
                backgroundColor: THEME.crimson,
                color: "#FFFFFF",
                fontFamily: FONT_SANS,
                fontSize: 25,
                fontWeight: 900,
                borderRadius: 10,
                letterSpacing: "0.04em",
                boxShadow: "0 10px 26px rgba(239,68,68,0.55)",
              }}
            >
              47 座重疊紅色沙灘
            </div>
            <div
              style={{
                padding: "8px 16px",
                borderRadius: 10,
                backgroundColor: "rgba(249,115,22,0.22)",
                border: `2px solid ${THEME.orange}`,
                color: "#FDE68A",
                fontFamily: FONT_MONO,
                fontSize: 21,
                fontWeight: 800,
              }}
            >
              GNSS / RTK
            </div>
          </div>

          <div>
            <div
              style={{
                fontFamily: FONT_DISPLAY,
                fontSize: 120,
                fontWeight: 900,
                color: "#FFFFFF",
                lineHeight: 1.02,
                letterSpacing: "-0.02em",
                textShadow: "0 7px 0 #070A0F, 0 18px 40px rgba(0,0,0,0.98)",
              }}
            >
              年賺1萬6
            </div>
            <div
              style={{
                fontFamily: FONT_DISPLAY,
                fontSize: 112,
                fontWeight: 900,
                color: "#FACC15",
                lineHeight: 1.05,
                marginTop: 10,
                letterSpacing: "-0.02em",
                textShadow: "0 7px 0 #070A0F, 0 18px 42px rgba(0,0,0,0.98)",
              }}
            >
              竟幫飛彈指路?!
            </div>

            <div
              style={{
                display: "inline-flex",
                alignItems: "center",
                gap: 14,
                marginTop: 24,
                padding: "12px 24px",
                borderRadius: 12,
                backgroundColor: "rgba(11, 16, 25, 0.94)",
                border: `2.5px solid ${THEME.crimson}`,
                boxShadow: "0 10px 26px rgba(0,0,0,0.65)",
              }}
            >
              <span style={{ fontFamily: FONT_SANS, fontSize: 29, fontWeight: 900, color: "#FCA5A5" }}>
                誤差壓到2公分
              </span>
              <span style={{ color: "#64748B", fontSize: 26 }}>|</span>
              <span style={{ fontFamily: FONT_SANS, fontSize: 29, fontWeight: 900, color: "#FDE047" }}>
                最高罰20萬
              </span>
            </div>
          </div>

          {/* Bottom warning pill strip */}
          <div style={{ display: "flex", alignItems: "center", gap: 14 }}>
            {["桃園 / 高雄 / 宜蘭沿海", "千尋軍工鏈揭密", "國安法未設防破口"].map((pill, i) => (
              <div
                key={i}
                style={{
                  padding: "8px 16px",
                  borderRadius: 8,
                  backgroundColor: "rgba(17, 24, 39, 0.92)",
                  border: i === 2 ? `1.5px solid rgba(239,68,68,0.6)` : "1.5px solid #334155",
                  fontFamily: FONT_SANS,
                  fontSize: 19,
                  fontWeight: 800,
                  color: i === 2 ? "#FCA5A5" : "#E2E8F0",
                }}
              >
                {pill}
              </div>
            ))}
          </div>
        </div>

        {/* Right: Presenter Card + Rooftop Alert Tag */}
        <div style={{ width: 352, display: "flex", flexDirection: "column", justifyContent: "center", gap: 18 }}>
          <div
            style={{
              position: "relative",
              height: 504,
              borderRadius: 20,
              overflow: "hidden",
              border: `4px solid ${THEME.crimson}`,
              boxShadow: "0 20px 50px rgba(0,0,0,0.85)",
            }}
          >
            <Img
              src={staticFile("taiwan-gnss/avatar/portrait.png")}
              style={{
                width: "100%",
                height: "100%",
                objectFit: "cover",
                objectPosition: "52% 16%",
                transform: "scale(1.12)",
              }}
            />
            <div
              style={{
                position: "absolute",
                inset: 0,
                background: "linear-gradient(180deg, transparent 58%, rgba(7,10,15,0.92) 100%)",
              }}
            />
            <div
              style={{
                position: "absolute",
                top: 14,
                right: 14,
                padding: "6px 14px",
                borderRadius: 8,
                backgroundColor: THEME.crimson,
                color: "#FFFFFF",
                fontFamily: FONT_MONO,
                fontSize: 18,
                fontWeight: 900,
              }}
            >
              47 SITES
            </div>
            <div
              style={{
                position: "absolute",
                left: 18,
                right: 18,
                bottom: 16,
                fontFamily: FONT_SANS,
                fontSize: 24,
                fontWeight: 900,
                color: "#FFFFFF",
              }}
            >
              全台民宅屋頂的隱形危機
            </div>
          </div>
        </div>
      </div>

      {/* Crisp frame border */}
      <div
        style={{
          position: "absolute",
          inset: 0,
          border: "4px solid rgba(239,68,68,0.55)",
          pointerEvents: "none",
        }}
      />
    </AbsoluteFill>
  );
};
