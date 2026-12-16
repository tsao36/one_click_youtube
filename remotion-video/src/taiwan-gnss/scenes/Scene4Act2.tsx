import React from "react";
import { AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { AiBrollPlate, SceneHeader, TacticalBackdrop } from "../components/SharedHud";
import { TaiwanStrategicMap } from "../components/TaiwanStrategicMap";
import { FONT_MONO, FONT_SANS, LAYOUT, THEME } from "../theme";

interface BeatWindow {
  localStart: number;
  localEnd: number;
}

export const Scene4Act2: React.FC<{ beats: Record<string, BeatWindow> }> = ({ beats }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const b2 = beats.act2_2?.localStart ?? 185;
  const b3 = beats.act2_3?.localStart ?? 693;
  const b4 = beats.act2_4?.localStart ?? 1108;

  const phase = frame >= b4 ? 4 : frame >= b3 ? 3 : frame >= b2 ? 2 : 1;

  const headerMap = {
    1: {
      eyebrow: "03 // 灰色地帶作戰結構拆解",
      title: "剝開商業外衣：一場極度精明的雙層灰色地帶作戰",
      badge: "GRAY-ZONE WARFARE",
      color: THEME.orange,
    },
    2: {
      eyebrow: "03 // 第一層威脅：戰時地面備援導航網",
      title: "衛星遭強力電子干擾時，台灣屋頂天線照樣導引無人載具登陸",
      badge: "LAYER 01 // 戰時備援網",
      color: THEME.amber,
    },
    3: {
      eyebrow: "03 // 第二層威脅：數位後門跳板",
      title: "軍工元件連上你家寬頻路由器，成為滲透基礎設施的駭客跳板",
      badge: "LAYER 02 // 數位跳板",
      color: THEME.crimson,
    },
    4: {
      eyebrow: "03 // 十一年的管制空窗期",
      title: "早在十一年前就曾示警——為何台灣防線一路拖延至今？",
      badge: "2015 – 2026 管制空窗",
      color: THEME.orange,
    },
  }[phase]!;

  const p3Local = Math.max(0, frame - b3);
  const pktPhase = (p3Local % 54) / 54;

  return (
    <AbsoluteFill>
      <TacticalBackdrop accent={headerMap.color} />
      <SceneHeader
        eyebrow={headerMap.eyebrow}
        title={headerMap.title}
        badgeText={headerMap.badge}
        badgeColor={headerMap.color}
      />

      <div
        style={{
          position: "absolute",
          top: LAYOUT.stageTop,
          left: LAYOUT.padX,
          right: LAYOUT.padX,
          bottom: LAYOUT.stageBottom,
        }}
      >
        {/* PHASE 1: Dual-Layer Gray-Zone Overview */}
        {phase === 1 && (
          <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 30, height: "100%", alignItems: "center" }}>
            {[
              {
                num: "LAYER 01",
                title: "戰時地面備援導航網",
                sub: "Wartime Ground Backup Navigation",
                desc: "當戰時敵方衛星遭到強力電戰干擾斷訊，佈設於台灣境內的 47 座屋頂基準站仍可即時運作，組成局部區域地面備援網，維持無人機與無人登陸載具精準度。",
                color: THEME.amber,
              },
              {
                num: "LAYER 02",
                title: "家用寬頻數位跳板",
                sub: "Broadband Backdoor Springboard",
                desc: "核心元件來自境外軍工鏈且必須直連台灣家用寬頻回傳數據。一旦預埋後門，屋主家中的路由器瞬間變成駭客滲透台灣能源、電信與關鍵設施的跳板。",
                color: THEME.crimson,
              },
            ].map((card, i) => {
              const p = spring({ frame: Math.max(0, frame - i * 14), fps, config: { damping: 18, stiffness: 140 } });
              return (
                <div
                  key={i}
                  style={{
                    height: 520,
                    backgroundColor: THEME.surface,
                    border: `2px solid ${card.color}70`,
                    borderTop: `6px solid ${card.color}`,
                    borderRadius: 18,
                    padding: "42px 38px",
                    display: "flex",
                    flexDirection: "column",
                    justifyContent: "space-between",
                    opacity: p,
                    transform: `translateY(${interpolate(p, [0, 1], [24, 0])}px)`,
                  }}
                >
                  <div>
                    <div style={{ fontFamily: FONT_MONO, fontSize: 16, fontWeight: 800, color: card.color }}>{card.num}</div>
                    <div style={{ fontFamily: FONT_SANS, fontSize: 38, fontWeight: 900, color: THEME.textPrimary, marginTop: 12 }}>
                      {card.title}
                    </div>
                    <div style={{ fontFamily: FONT_MONO, fontSize: 15, color: THEME.textMuted, marginTop: 6 }}>{card.sub}</div>
                  </div>
                  <div style={{ fontFamily: FONT_SANS, fontSize: 21, color: THEME.textSecondary, lineHeight: 1.65 }}>
                    {card.desc}
                  </div>
                  <div
                    style={{
                      padding: "12px 18px",
                      borderRadius: 10,
                      backgroundColor: `${card.color}18`,
                      border: `1px solid ${card.color}66`,
                      fontFamily: FONT_SANS,
                      fontSize: 17,
                      fontWeight: 700,
                      color: card.color,
                    }}
                  >
                    商業挖礦外衣下的雙重軍事／網安打擊能力
                  </div>
                </div>
              );
            })}
          </div>
        )}

        {/* PHASE 2: Layer 1 Wartime Ground Mesh + Coastal Dusk B-Roll */}
        {phase === 2 && (
          <div style={{ display: "grid", gridTemplateColumns: "1.2fr 1fr", gap: 26, height: "100%" }}>
            <div
              style={{
                backgroundColor: "rgba(11, 16, 25, 0.88)",
                border: `1.5px solid ${THEME.amber}70`,
                borderRadius: 16,
                position: "relative",
                overflow: "hidden",
              }}
            >
              <TaiwanStrategicMap width={920} height={740} mode="mesh_backup" revealProgress={1} />
              <div
                style={{
                  position: "absolute",
                  top: 16,
                  left: 16,
                  padding: "8px 14px",
                  borderRadius: 8,
                  backgroundColor: "rgba(7,10,15,0.9)",
                  border: `1px solid ${THEME.amber}`,
                  fontFamily: FONT_MONO,
                  fontSize: 13,
                  fontWeight: 700,
                  color: THEME.amber,
                }}
              >
                EW JAMMING DETECTED → GROUND MESH ACTIVE
              </div>
            </div>

            <div style={{ display: "flex", flexDirection: "column", gap: 18 }}>
              <div style={{ flex: 1.4, minHeight: 0 }}>
                <AiBrollPlate
                  imgRel="taiwan-gnss/broll/broll_05_coastal_beach_dusk.png"
                  tag="戰略沿海實景示意 // 潛在登陸沙灘"
                  caption="面對無人作戰載具登陸，沿岸民宅基準站組成最後一哩備援導航網"
                  accent={THEME.amber}
                  localFrame={frame - b2}
                  spanFrames={Math.max(120, b3 - b2)}
                  style={{ height: "100%" }}
                />
              </div>

              <div
                style={{
                  backgroundColor: THEME.surface,
                  border: `1.5px solid ${THEME.amber}66`,
                  borderRadius: 14,
                  padding: "18px 24px",
                }}
              >
                <div style={{ fontFamily: FONT_MONO, fontSize: 13, color: THEME.amber, fontWeight: 700 }}>
                  RESILIENT LOCAL PNT MESH
                </div>
                <div style={{ fontFamily: FONT_SANS, fontSize: 21, fontWeight: 800, color: THEME.textPrimary, marginTop: 4 }}>
                  衛星斷訊照樣登陸：地面節點提供局部替代座標
                </div>
                <div style={{ fontFamily: FONT_SANS, fontSize: 16, color: THEME.textSecondary, marginTop: 6 }}>
                  即使美台電戰反制成功干擾高空敵星，預埋於屋頂的基準站仍形成地面補盲網路。
                </div>
              </div>
            </div>
          </div>
        )}

        {/* PHASE 3: Layer 2 Digital Backdoor + Router B-Roll */}
        {phase === 3 && (
          <div style={{ display: "grid", gridTemplateColumns: "1fr 1.2fr", gap: 26, height: "100%" }}>
            <AiBrollPlate
              imgRel="taiwan-gnss/broll/broll_04_router_backdoor.png"
              tag="室內硬體鏈接示意 // 家用寬頻滲透點"
              caption="同軸電纜直入銀色基準站主機，再經乙太網路接上家用 Wi-Fi 路由器"
              accent={THEME.crimson}
              localFrame={frame - b3}
              spanFrames={Math.max(120, b4 - b3)}
            />

            <div
              style={{
                backgroundColor: THEME.surfaceDark,
                border: `1.5px solid ${THEME.crimsonBorder}`,
                borderRadius: 16,
                padding: "24px 28px",
                display: "flex",
                flexDirection: "column",
                justifyContent: "space-between",
              }}
            >
              <div>
                <div style={{ fontFamily: FONT_MONO, fontSize: 14, color: THEME.crimson, fontWeight: 700 }}>
                  NETWORK TOPOLOGY // 數位後門滲透拓撲
                </div>
                <div style={{ fontFamily: FONT_SANS, fontSize: 26, fontWeight: 800, color: THEME.textPrimary, marginTop: 4 }}>
                  從屋頂天線逆向滲透台灣關鍵基礎設施
                </div>
              </div>

              <svg width="100%" height="440" viewBox="0 0 860 440">
                {/* Node 1: Rooftop Antenna */}
                <rect x="40" y="40" width="210" height="84" rx="12" fill={THEME.surface} stroke={THEME.orange} strokeWidth="2" />
                <text x="145" y="75" textAnchor="middle" fill={THEME.textPrimary} fontFamily={FONT_SANS} fontSize="19" fontWeight="800">
                  屋頂 GNSS 天線
                </text>
                <text x="145" y="103" textAnchor="middle" fill={THEME.orange} fontFamily={FONT_MONO} fontSize="14">
                  境外軍工鏈核心元件
                </text>

                {/* Node 2: Home Broadband Router */}
                <rect x="325" y="175" width="220" height="90" rx="12" fill={THEME.surface} stroke={THEME.crimson} strokeWidth="2.5" />
                <text x="435" y="212" textAnchor="middle" fill={THEME.textPrimary} fontFamily={FONT_SANS} fontSize="19" fontWeight="800">
                  台灣家用寬頻路由器
                </text>
                <text x="435" y="242" textAnchor="middle" fill={THEME.crimson} fontFamily={FONT_SANS} fontSize="15" fontWeight="700">
                  淪為內網駭客跳板
                </text>

                {/* Node 3: External Unverified Server */}
                <rect x="610" y="40" width="210" height="84" rx="12" fill={THEME.crimsonSoft} stroke={THEME.crimson} strokeWidth="2" />
                <text x="715" y="75" textAnchor="middle" fill={THEME.textPrimary} fontFamily={FONT_SANS} fontSize="19" fontWeight="800">
                  外部未授權伺服器
                </text>
                <text x="715" y="103" textAnchor="middle" fill={THEME.crimson} fontFamily={FONT_MONO} fontSize="14">
                  指令控制 / 數據回傳
                </text>

                {/* Node 4: Taiwan Infrastructure */}
                <rect x="300" y="330" width="270" height="82" rx="12" fill="#18121E" stroke={THEME.crimson} strokeWidth="2.2" />
                <text x="435" y="365" textAnchor="middle" fill={THEME.textPrimary} fontFamily={FONT_SANS} fontSize="19" fontWeight="800">
                  台灣內網與關鍵基礎設施
                </text>
                <text x="435" y="392" textAnchor="middle" fill={THEME.orange} fontFamily={FONT_MONO} fontSize="14">
                  能源 · 通訊 · 醫療 · 交通節點
                </text>

                {/* Links + Red Packet Pulses */}
                <line x1="145" y1="124" x2="365" y2="175" stroke={THEME.orange} strokeWidth="2.5" />
                <line x1="715" y1="124" x2="505" y2="175" stroke={THEME.crimson} strokeWidth="2.5" strokeDasharray="6 4" />
                <line x1="435" y1="265" x2="435" y2="330" stroke={THEME.crimson} strokeWidth="3" />

                <circle
                  cx={interpolate(pktPhase, [0, 1], [715, 505])}
                  cy={interpolate(pktPhase, [0, 1], [124, 175])}
                  r="6"
                  fill={THEME.crimson}
                />
                <circle
                  cx={435}
                  cy={interpolate(pktPhase, [0, 1], [265, 330])}
                  r="7"
                  fill={THEME.crimson}
                />
              </svg>

              <div
                style={{
                  padding: "12px 18px",
                  borderRadius: 10,
                  backgroundColor: THEME.crimsonSoft,
                  borderLeft: `4px solid ${THEME.crimson}`,
                  fontFamily: FONT_SANS,
                  fontSize: 17,
                  fontWeight: 700,
                  color: THEME.textPrimary,
                }}
              >
                台灣 IP 信任白名單遭濫用：攻擊流量直接從本地民宅寬頻發動
              </div>
            </div>
          </div>
        )}

        {/* PHASE 4: 2015–2026 11-Year Regulatory Gap Chronology */}
        {phase === 4 && (
          <div style={{ display: "flex", flexDirection: "column", justifyContent: "space-between", height: "100%", gap: 24 }}>
            <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr 1fr", gap: 26, flex: 1 }}>
              {[
                {
                  year: "2015",
                  tag: "早期警告 // 科技部示警",
                  title: "北斗定位產品管制爭議",
                  body: "早在十一年前台灣即曾爆發北斗衛星產品管制爭議，當時科技部官員已公開警告：該類設備若未納管，將對飛彈精準度造成重大國安影響。",
                  color: THEME.cyan,
                },
                {
                  year: "2015 – 2025",
                  tag: "管制空窗 // 島內妥協心態",
                  title: "「別過度政治化」的麻痺效應",
                  body: "部分島內妥協聲音屢次以「商業科技勿過度政治化」淡化風險，導致跨部會電信管制與進口稽查機制延宕長達十一年。",
                  color: THEME.orange,
                },
                {
                  year: "2026.12",
                  tag: "破口浮現 // 全台 47 座現蹤",
                  title: "灰色滲透完成沿岸佈點",
                  body: "境外業者趁防線鬆弛以商業 Web3 話術滲透民宅，直到國安單位比對沿岸登陸沙灘座標，危機才正式浮上檯面。",
                  color: THEME.crimson,
                },
              ].map((col, idx) => {
                const p = spring({
                  frame: Math.max(0, frame - b4 - idx * 14),
                  fps,
                  config: { damping: 18, stiffness: 135 },
                });
                return (
                  <div
                    key={idx}
                    style={{
                      backgroundColor: THEME.surface,
                      border: `1.5px solid ${col.color}66`,
                      borderTop: `5px solid ${col.color}`,
                      borderRadius: 16,
                      padding: "32px 28px",
                      display: "flex",
                      flexDirection: "column",
                      justifyContent: "space-between",
                      opacity: p,
                      transform: `translateY(${interpolate(p, [0, 1], [22, 0])}px)`,
                    }}
                  >
                    <div>
                      <div style={{ fontFamily: FONT_MONO, fontSize: 54, fontWeight: 900, color: col.color, lineHeight: 1 }}>
                        {col.year}
                      </div>
                      <div style={{ fontFamily: FONT_MONO, fontSize: 13, fontWeight: 700, color: col.color, marginTop: 14 }}>
                        {col.tag}
                      </div>
                      <div style={{ fontFamily: FONT_SANS, fontSize: 28, fontWeight: 800, color: THEME.textPrimary, marginTop: 10 }}>
                        {col.title}
                      </div>
                    </div>
                    <div style={{ fontFamily: FONT_SANS, fontSize: 18, color: THEME.textSecondary, lineHeight: 1.65 }}>
                      {col.body}
                    </div>
                  </div>
                );
              })}
            </div>

            <div
              style={{
                backgroundColor: THEME.surfaceDark,
                border: `1.5px solid ${THEME.orangeBorder}`,
                borderRadius: 12,
                padding: "18px 28px",
                display: "flex",
                justifyContent: "space-between",
                alignItems: "center",
              }}
            >
              <span style={{ fontFamily: FONT_SANS, fontSize: 21, fontWeight: 800, color: THEME.textPrimary }}>
                歷史教訓：把軍事潛在威脅當成「純商業科技」，正是灰色地帶作戰最樂見的防線破口
              </span>
              <span style={{ fontFamily: FONT_MONO, fontSize: 20, fontWeight: 900, color: THEME.orange }}>
                11 YEARS DELAYED
              </span>
            </div>
          </div>
        )}
      </div>
    </AbsoluteFill>
  );
};
