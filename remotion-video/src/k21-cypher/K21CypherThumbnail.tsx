import React from "react";
import { AbsoluteFill, Img, staticFile } from "remotion";

const FONT_SANS = "'OpenHuninn', 'PingFang TC', 'Microsoft JhengHei', sans-serif";
const FONT_SERIF = "'GenYoMin', 'Noto Serif TC', serif";

const ARTIST_STRIP = [
  { name: "Leo王", photo: "k21/photos/photo_01_leo.jpg", accent: "#F59E0B" },
  { name: "Miss Ko", photo: "k21/photos/photo_09_missko.jpg", accent: "#FB7185" },
  { name: "陳嫺靜", photo: "k21/photos/photo_10_hsienching.jpg", accent: "#60A5FA" },
  { name: "蛋堡", photo: "k21/photos/photo_11_softlipa.jpg", accent: "#FBBF24" },
  { name: "國蛋", photo: "k21/photos/photo_12_gordon.jpg", accent: "#94A3B8" },
];

export const K21CypherThumbnail: React.FC = () => {
  const fontCss = `
    @font-face {
      font-family: 'OpenHuninn';
      src: url('${staticFile("k21/fonts/jf-openhuninn-2.1.ttf")}') format('truetype');
      font-weight: normal;
      font-style: normal;
    }
    @font-face {
      font-family: 'GenYoMin';
      src: url('${staticFile("k21/fonts/GenYoMin2TW-B.otf")}') format('opentype');
      font-weight: bold;
      font-style: normal;
    }
  `;

  return (
    <AbsoluteFill style={{ backgroundColor: "#0A090D", overflow: "hidden" }}>
      <style>{fontCss}</style>

      {/* Background: 12-artist lawn shot */}
      <Img
        src={staticFile("k21/photos/photo_13_dela.jpg")}
        style={{
          position: "absolute",
          inset: 0,
          width: "100%",
          height: "100%",
          objectFit: "cover",
          objectPosition: "center 38%",
          filter: "contrast(1.14) saturate(1.1) brightness(0.45)",
        }}
      />

      {/* Dramatic left-heavy hip-hop vignette + amber/crimson glow */}
      <div
        style={{
          position: "absolute",
          inset: 0,
          background:
            "linear-gradient(96deg, rgba(8,7,11,0.94) 0%, rgba(11,10,15,0.82) 54%, rgba(11,10,15,0.52) 100%)",
        }}
      />
      <div
        style={{
          position: "absolute",
          top: -120,
          left: -80,
          width: 620,
          height: 620,
          borderRadius: "50%",
          background: "radial-gradient(circle, rgba(245,158,11,0.28) 0%, transparent 68%)",
        }}
      />
      <div
        style={{
          position: "absolute",
          bottom: -140,
          right: -60,
          width: 560,
          height: 560,
          borderRadius: "50%",
          background: "radial-gradient(circle, rgba(251,113,133,0.26) 0%, transparent 68%)",
        }}
      />

      {/* Halftone dot texture */}
      <div
        style={{
          position: "absolute",
          inset: 0,
          backgroundImage: "radial-gradient(rgba(255,255,255,0.09) 1.2px, transparent 1.2px)",
          backgroundSize: "16px 16px",
          opacity: 0.35,
        }}
      />

      {/* Diagonal street-zine amber slash */}
      <div
        style={{
          position: "absolute",
          top: -60,
          left: 750,
          width: 14,
          height: 900,
          background: "linear-gradient(180deg, #F59E0B 0%, #FB7185 100%)",
          transform: "rotate(12deg)",
          opacity: 0.85,
          boxShadow: "0 0 28px rgba(245,158,11,0.55)",
        }}
      />

      {/* Subtle vinyl record SVG behind right host stack */}
      <svg
        width="540"
        height="540"
        viewBox="0 0 540 540"
        style={{
          position: "absolute",
          right: -130,
          top: 90,
          opacity: 0.14,
        }}
      >
        {[80, 120, 160, 200, 240].map((r) => (
          <circle
            key={r}
            cx="270"
            cy="270"
            r={r}
            fill="none"
            stroke="#FBBF24"
            strokeWidth={r === 80 ? 4 : 1.5}
            strokeDasharray={r === 160 ? "18 10" : undefined}
          />
        ))}
      </svg>

      {/* Main Layout */}
      <div
        style={{
          position: "relative",
          width: "100%",
          height: "100%",
          padding: "40px 44px",
          display: "flex",
          justifyContent: "space-between",
          alignItems: "stretch",
          gap: 28,
        }}
      >
        {/* Left: Bold Hip-Hop Headline + Artist Strip */}
        <div
          style={{
            flex: 1.38,
            display: "flex",
            flexDirection: "column",
            justifyContent: "space-between",
          }}
        >
          {/* Top street sticker tag */}
          <div style={{ display: "flex", alignItems: "center", gap: 14 }}>
            <div
              style={{
                display: "inline-block",
                padding: "9px 22px",
                backgroundColor: "#F59E0B",
                color: "#0A090D",
                fontFamily: FONT_SANS,
                fontSize: 25,
                fontWeight: 900,
                letterSpacing: 1.5,
                borderRadius: 10,
                transform: "rotate(-2deg)",
                boxShadow: "6px 6px 0px #0A090D, 0 12px 28px rgba(245,158,11,0.35)",
              }}
            >
              顏社 21 週年 · K21 CYPHER
            </div>
            <div
              style={{
                padding: "8px 16px",
                borderRadius: 10,
                background: "rgba(251,113,133,0.2)",
                border: "2px solid #FB7185",
                color: "#FFE4E6",
                fontFamily: FONT_SANS,
                fontSize: 20,
                fontWeight: 800,
              }}
            >
              全廠牌點名
            </div>
          </div>

          {/* Center Giant Stacked Headline */}
          <div style={{ marginTop: 6 }}>
            <div
              style={{
                fontFamily: FONT_SERIF,
                fontSize: 96,
                fontWeight: 900,
                color: "#FAF5EE",
                lineHeight: 1.06,
                letterSpacing: -1,
                textShadow:
                  "0 6px 0 #0A090D, 0 14px 32px rgba(0,0,0,0.95)",
              }}
            >
              12人一鏡到底
            </div>
            <div
              style={{
                fontFamily: FONT_SERIF,
                fontSize: 88,
                fontWeight: 900,
                color: "#FBBF24",
                lineHeight: 1.1,
                marginTop: 6,
                letterSpacing: -1,
                textShadow:
                  "0 6px 0 #0A090D, 0 14px 36px rgba(0,0,0,0.95)",
              }}
            >
              一次認懂全廠牌！
            </div>

            {/* Host reaction subtitle pill */}
            <div
              style={{
                display: "inline-flex",
                alignItems: "center",
                gap: 12,
                marginTop: 22,
                padding: "10px 22px",
                borderRadius: 14,
                background: "rgba(15,14,20,0.9)",
                border: "2px solid rgba(250,245,238,0.28)",
                boxShadow: "0 10px 24px rgba(0,0,0,0.65)",
              }}
            >
              <span
                style={{
                  fontFamily: FONT_SANS,
                  fontSize: 24,
                  fontWeight: 800,
                  color: "#F59E0B",
                }}
              >
                嘻哈小曹
              </span>
              <span
                style={{
                  fontFamily: FONT_SANS,
                  fontSize: 22,
                  fontWeight: 800,
                  color: "rgba(250,245,238,0.6)",
                }}
              >
                ×
              </span>
              <span
                style={{
                  fontFamily: FONT_SANS,
                  fontSize: 24,
                  fontWeight: 800,
                  color: "#FB7185",
                }}
              >
                Kelly
              </span>
              <span
                style={{
                  fontFamily: FONT_SANS,
                  fontSize: 23,
                  fontWeight: 700,
                  color: "#FAF5EE",
                }}
              >
                帶你看懂《饒舌歌》
              </span>
            </div>
          </div>

          {/* Bottom 5-artist photo strip */}
          <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
            {ARTIST_STRIP.map((a) => (
              <div
                key={a.name}
                style={{
                  position: "relative",
                  width: 128,
                  height: 86,
                  borderRadius: 12,
                  overflow: "hidden",
                  border: `2.5px solid ${a.accent}`,
                  boxShadow: "0 8px 18px rgba(0,0,0,0.7)",
                }}
              >
                <Img
                  src={staticFile(a.photo)}
                  style={{ width: "100%", height: "100%", objectFit: "cover" }}
                />
                <div
                  style={{
                    position: "absolute",
                    inset: 0,
                    background:
                      "linear-gradient(180deg, transparent 45%, rgba(8,8,12,0.9) 100%)",
                  }}
                />
                <div
                  style={{
                    position: "absolute",
                    left: 8,
                    bottom: 5,
                    fontFamily: FONT_SANS,
                    fontSize: 15,
                    fontWeight: 800,
                    color: "#FAF5EE",
                  }}
                >
                  {a.name}
                </div>
              </div>
            ))}
          </div>
        </div>

        {/* Right: Dual-Host Polaroid Cards */}
        <div
          style={{
            width: 410,
            display: "flex",
            flexDirection: "column",
            justifyContent: "center",
            gap: 22,
          }}
        >
          {/* 嘻哈小曹 Card */}
          <div
            style={{
              position: "relative",
              height: 292,
              borderRadius: 22,
              overflow: "hidden",
              border: "4px solid #F59E0B",
              transform: "rotate(-2deg)",
              boxShadow: "10px 12px 0px #0A090D, 0 20px 44px rgba(0,0,0,0.8)",
            }}
          >
            <Img
              src={staticFile("k21/avatars/tsao.png")}
              style={{
                width: "100%",
                height: "100%",
                objectFit: "cover",
                objectPosition: "center 18%",
              }}
            />
            <div
              style={{
                position: "absolute",
                inset: 0,
                background:
                  "linear-gradient(180deg, transparent 58%, rgba(10,9,13,0.9) 100%)",
              }}
            />
            <div
              style={{
                position: "absolute",
                left: 16,
                bottom: 12,
                padding: "5px 14px",
                borderRadius: 10,
                backgroundColor: "#F59E0B",
                color: "#0A090D",
                fontFamily: FONT_SANS,
                fontSize: 22,
                fontWeight: 900,
              }}
            >
              嘻哈小曹 · 導覽員
            </div>
          </div>

          {/* Kelly Card */}
          <div
            style={{
              position: "relative",
              height: 292,
              borderRadius: 22,
              overflow: "hidden",
              border: "4px solid #FB7185",
              transform: "rotate(2deg)",
              boxShadow: "10px 12px 0px #0A090D, 0 20px 44px rgba(0,0,0,0.8)",
            }}
          >
            <Img
              src={staticFile("k21/avatars/girl.png")}
              style={{
                width: "100%",
                height: "100%",
                objectFit: "cover",
                objectPosition: "center 18%",
              }}
            />
            <div
              style={{
                position: "absolute",
                inset: 0,
                background:
                  "linear-gradient(180deg, transparent 58%, rgba(10,9,13,0.9) 100%)",
              }}
            />
            <div
              style={{
                position: "absolute",
                left: 16,
                bottom: 12,
                padding: "5px 14px",
                borderRadius: 10,
                backgroundColor: "#FB7185",
                color: "#0A090D",
                fontFamily: FONT_SANS,
                fontSize: 22,
                fontWeight: 900,
              }}
            >
              Kelly · 觀眾代表
            </div>
          </div>
        </div>
      </div>

      {/* Crisp outer poster border */}
      <div
        style={{
          position: "absolute",
          inset: 0,
          border: "4px solid rgba(245,158,11,0.5)",
          pointerEvents: "none",
        }}
      />
    </AbsoluteFill>
  );
};
