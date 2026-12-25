import React from "react";
import { AbsoluteFill, staticFile } from "remotion";
import { FONT_DISPLAY, FONT_SANS, THEME } from "./theme";

export const BluetoothClassicVsBleShort1Thumbnail: React.FC = () => {
  const fontCss = `
    @font-face {
      font-family: 'OpenHuninn';
      src: url('${staticFile("bluetooth-classic-vs-ble-short1/fonts/jf-openhuninn-2.1.ttf")}') format('truetype');
    }
    @font-face {
      font-family: 'GenYoMin';
      src: url('${staticFile("bluetooth-classic-vs-ble-short1/fonts/GenYoMin2TW-B.otf")}') format('opentype');
      font-weight: bold;
    }
  `;

  return (
    <AbsoluteFill style={{ backgroundColor: "#040914", overflow: "hidden" }}>
      <style>{fontCss}</style>

      {/* Deep studio blueprint glow */}
      <AbsoluteFill
        style={{
          background:
            "radial-gradient(ellipse 68% 72% at 78% 50%, rgba(56,189,248,0.28) 0%, rgba(5,10,20,0.92) 64%, #030711 100%)",
        }}
      />

      {/* Diagonal energy slash */}
      <div
        style={{
          position: "absolute",
          top: -80,
          left: 810,
          width: 14,
          height: 900,
          background: `linear-gradient(180deg, ${THEME.crimson} 0%, ${THEME.gold} 55%, ${THEME.emerald} 100%)`,
          transform: "rotate(11deg)",
          boxShadow: "0 0 36px rgba(255,208,0,0.75)",
        }}
      />

      <div
        style={{
          position: "relative",
          width: "100%",
          height: "100%",
          padding: "46px 52px",
          display: "flex",
          justifyContent: "space-between",
          alignItems: "stretch",
          gap: 36,
        }}
      >
        {/* Left copy block: mobile-first giant high-contrast typography */}
        <div
          style={{
            flex: 1.45,
            display: "flex",
            flexDirection: "column",
            justifyContent: "space-between",
          }}
        >
          <div style={{ display: "flex", alignItems: "center", gap: 16 }}>
            <div
              style={{
                padding: "10px 24px",
                borderRadius: 14,
                backgroundColor: THEME.crimson,
                fontFamily: FONT_SANS,
                fontSize: 34,
                fontWeight: 900,
                color: "#FFFFFF",
                boxShadow: "0 10px 26px rgba(239,68,68,0.65)",
              }}
            >
              SHORTS 60秒科普
            </div>
            <div
              style={{
                padding: "9px 22px",
                borderRadius: 14,
                backgroundColor: "rgba(52,211,153,0.18)",
                border: `3px solid ${THEME.emerald}`,
                fontFamily: FONT_SANS,
                fontSize: 34,
                fontWeight: 900,
                color: THEME.emeraldSoft,
              }}
            >
              藍牙 5.3 真相
            </div>
          </div>

          <div>
            <div
              style={{
                fontFamily: FONT_DISPLAY,
                fontSize: 92,
                fontWeight: 900,
                color: "#FFFFFF",
                lineHeight: 1.06,
                textShadow: "0 8px 0 #030711, 0 18px 40px rgba(0,0,0,0.96)",
              }}
            >
              滑鼠別再傻傻插
            </div>
            <div
              style={{
                fontFamily: FONT_DISPLAY,
                fontSize: 102,
                fontWeight: 900,
                color: THEME.gold,
                lineHeight: 1.08,
                marginTop: 12,
                textShadow: "0 8px 0 #030711, 0 18px 44px rgba(0,0,0,0.98)",
              }}
            >
              USB 接收器！
            </div>
          </div>

          <div
            style={{
              display: "inline-flex",
              alignSelf: "flex-start",
              alignItems: "center",
              gap: 18,
              padding: "14px 28px",
              borderRadius: 18,
              backgroundColor: "rgba(7, 13, 25, 0.94)",
              border: `4px solid ${THEME.cyan}`,
              fontFamily: FONT_SANS,
              fontSize: 38,
              fontWeight: 900,
              color: THEME.cyanSoft,
            }}
          >
            BLE 133Hz 省電半年 vs 2.4G 1000Hz
          </div>
        </div>

        {/* Right visual badge: USB Dongle crossed out + BLE icon */}
        <div
          style={{
            flex: 0.72,
            display: "flex",
            flexDirection: "column",
            justifyContent: "center",
            alignItems: "center",
            gap: 24,
          }}
        >
          <svg width={340} height={360} viewBox="0 0 340 360">
            {/* Mouse silhouette */}
            <rect x={85} y={30} width={170} height={240} rx={85} fill="#0F172A" stroke={THEME.emerald} strokeWidth={8} />
            <line x1={170} y1={30} x2={170} y2={125} stroke={THEME.emerald} strokeWidth={6} />
            <rect x={156} y={62} width={28} height={46} rx={14} fill={THEME.gold} />
            <text x={170} y={208} fill={THEME.emeraldSoft} fontSize={44} fontWeight={900} textAnchor="middle" fontFamily={FONT_SANS}>
              BLE
            </text>

            {/* Crossed-out USB Dongle badge */}
            <g transform="translate(185, 210)">
              <circle cx={72} cy={72} r={68} fill="#1E0B10" stroke={THEME.crimson} strokeWidth={8} />
              <rect x={44} y={40} width={56} height={64} rx={10} fill="#334155" stroke={THEME.gold} strokeWidth={5} />
              <text x={72} y={84} fill="#FFFFFF" fontSize={26} fontWeight={900} textAnchor="middle" fontFamily={FONT_SANS}>
                USB
              </text>
              <line x1={26} y1={26} x2={118} y2={118} stroke={THEME.crimson} strokeWidth={12} strokeLinecap="round" />
            </g>
          </svg>
        </div>
      </div>
    </AbsoluteFill>
  );
};
