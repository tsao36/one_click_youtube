import React from "react";
import {
  AbsoluteFill,
  Audio,
  Sequence,
  interpolate,
  spring,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import timelineData from "./timeline.json";
import {
  KineticCard,
  LabGridBackground,
  ShortsSubtitleBar,
  SubtitleItem,
  TopHeaderAndProgress,
} from "./components/ShortsHud";
import { FONT_DISPLAY, FONT_SANS, SAFE, THEME } from "./theme";

export const BT_SHORT1_TOTAL_FRAMES = timelineData.totalFrames;

interface SceneTiming {
  scene: string;
  section: string;
  text: string;
  audioFile: string;
  audioStartFrame: number;
  audioEndFrame: number;
  audioDurationSec: number;
  startFrame: number;
  endFrame: number;
  durationInFrames: number;
  beatSplits: number[];
}

const SCENES = timelineData.scenes as unknown as SceneTiming[];
const SUBTITLES = timelineData.subtitles as unknown as SubtitleItem[];

function getScene(id: string): SceneTiming {
  const s = SCENES.find((x) => x.scene === id);
  if (!s) throw new Error(`Missing scene ${id}`);
  return s;
}

/* ── Scene 1: Hook (滑鼠別再傻傻插 USB 接收器) ───────────────────────────── */
const Scene1Hook: React.FC<{ duration: number; split: number }> = ({ duration, split }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const splitF = Math.round(duration * split);
  const slam = spring({ frame, fps, config: { damping: 12, stiffness: 220 } });
  const isPartB = frame >= splitF;
  const shake = !isPartB ? Math.sin(frame * 0.9) * Math.max(0, 1 - frame / 18) * 10 : 0;

  return (
    <AbsoluteFill>
      <LabGridBackground accent={isPartB ? THEME.emerald : THEME.crimson} />
      {!isPartB ? (
        <div
          style={{
            position: "absolute",
            top: 230,
            left: SAFE.left,
            width: SAFE.contentWidth,
            display: "flex",
            flexDirection: "column",
            gap: 28,
            transform: `translateX(${shake}px) scale(${interpolate(slam, [0, 1], [1.16, 1])})`,
            opacity: interpolate(slam, [0, 0.35], [0, 1], { extrapolateRight: "clamp" }),
          }}
        >
          <div
            style={{
              alignSelf: "flex-start",
              padding: "14px 30px",
              borderRadius: 18,
              backgroundColor: THEME.crimson,
              fontFamily: FONT_SANS,
              fontSize: 44,
              fontWeight: 900,
              color: "#FFFFFF",
              boxShadow: "0 12px 32px rgba(239,68,68,0.65)",
            }}
          >
            別再傻傻插這顆！
          </div>

          <div
            style={{
              fontFamily: FONT_DISPLAY,
              fontSize: 94,
              fontWeight: 900,
              color: THEME.gold,
              lineHeight: 1.12,
              textShadow: "0 8px 0 #030711, 0 20px 44px rgba(0,0,0,0.95)",
            }}
          >
            滑鼠還在用
            <br />
            USB 接收器？
          </div>

          {/* Crisp SVG USB Dongle + Red X */}
          <KineticCard accent={THEME.crimson} style={{ padding: "36px 34px" }}>
            <svg width={840} height={310} viewBox="0 0 840 310">
              {/* Laptop edge */}
              <rect x={30} y={85} width={220} height={140} rx={18} fill="#1E293B" stroke="#64748B" strokeWidth={6} />
              <rect x={210} y={125} width={40} height={60} rx={6} fill="#0F172A" stroke={THEME.crimson} strokeWidth={5} />
              <text x={115} y={168} fill="#E2E8F0" fontSize={36} fontWeight={900} textAnchor="middle" fontFamily={FONT_SANS}>
                筆電
              </text>

              {/* USB Dongle */}
              <g transform={`translate(${interpolate(frame, [0, 22], [380, 258], { extrapolateRight: "clamp" })}, 115)`}>
                <rect x={0} y={14} width={68} height={52} rx={6} fill="#CBD5E1" stroke="#475569" strokeWidth={5} />
                <rect x={68} y={0} width={116} height={80} rx={14} fill="#334155" stroke={THEME.gold} strokeWidth={6} />
                <text x={126} y={52} fill={THEME.gold} fontSize={34} fontWeight={900} textAnchor="middle" fontFamily={FONT_SANS}>
                  USB
                </text>
              </g>

              {/* Warning X */}
              <g transform="translate(620, 75)">
                <circle cx={80} cy={80} r={74} fill="rgba(239,68,68,0.22)" stroke={THEME.crimson} strokeWidth={8} />
                <line x1={44} y1={44} x2={116} y2={116} stroke={THEME.crimson} strokeWidth={12} strokeLinecap="round" />
                <line x1={116} y1={44} x2={44} y2={116} stroke={THEME.crimson} strokeWidth={12} strokeLinecap="round" />
              </g>
            </svg>
          </KineticCard>
        </div>
      ) : (
        <Sequence from={splitF} durationInFrames={duration - splitF} layout="none">
          <div
            style={{
              position: "absolute",
              top: 250,
              left: SAFE.left,
              width: SAFE.contentWidth,
              display: "flex",
              flexDirection: "column",
              gap: 30,
            }}
          >
            <div
              style={{
                fontFamily: FONT_DISPLAY,
                fontSize: 82,
                fontWeight: 900,
                color: "#FFFFFF",
                lineHeight: 1.15,
                textShadow: "0 6px 24px rgba(0,0,0,0.95)",
              }}
            >
              兩大日常痛點
            </div>
            <KineticCard accent={THEME.coral}>
              <div style={{ fontFamily: FONT_SANS, fontSize: 64, fontWeight: 900, color: THEME.coral }}>
                01 · 佔滿筆電 USB 孔
              </div>
              <div style={{ fontFamily: FONT_SANS, fontSize: 40, fontWeight: 700, color: THEME.muted, marginTop: 12 }}>
                輕薄筆電孔位本來就不夠用
              </div>
            </KineticCard>
            <KineticCard accent={THEME.gold}>
              <div style={{ fontFamily: FONT_SANS, fontSize: 64, fontWeight: 900, color: THEME.gold }}>
                02 · 拔來拔去超易弄丟
              </div>
              <div style={{ fontFamily: FONT_SANS, fontSize: 40, fontWeight: 700, color: THEME.muted, marginTop: 12 }}>
                一弄丟整支滑鼠直接報廢
              </div>
            </KineticCard>
          </div>
        </Sequence>
      )}
    </AbsoluteFill>
  );
};

/* ── Scene 2: BLE 99% Deep Sleep ─────────────────────────────────────────── */
const Scene2BleSleep: React.FC<{ duration: number; split: number }> = ({ duration, split }) => {
  const frame = useCurrentFrame();
  const splitF = Math.round(duration * split);
  const isPartB = frame >= splitF;
  const pulseX = ((frame * 14) % 760) + 40;
  const clickFlash = Math.abs(pulseX - 420) < 42;

  return (
    <AbsoluteFill>
      <LabGridBackground accent={THEME.emerald} />
      <div
        style={{
          position: "absolute",
          top: 225,
          left: SAFE.left,
          width: SAFE.contentWidth,
          display: "flex",
          flexDirection: "column",
          gap: 28,
        }}
      >
        <div
          style={{
            alignSelf: "flex-start",
            padding: "12px 28px",
            borderRadius: 16,
            backgroundColor: "rgba(52, 211, 153, 0.2)",
            border: `3px solid ${THEME.emerald}`,
            fontFamily: FONT_SANS,
            fontSize: 40,
            fontWeight: 900,
            color: THEME.emeraldSoft,
          }}
        >
          文書辦公首選 · BLE 低功耗藍牙
        </div>

        <div
          style={{
            fontFamily: FONT_DISPLAY,
            fontSize: 108,
            fontWeight: 900,
            color: THEME.emerald,
            lineHeight: 1.04,
            textShadow: "0 8px 30px rgba(52,211,153,0.4)",
          }}
        >
          99% 深層睡眠
        </div>

        <KineticCard accent={THEME.emerald} style={{ padding: "30px 32px" }}>
          <div style={{ fontFamily: FONT_SANS, fontSize: 42, fontWeight: 900, color: "#FFFFFF", marginBottom: 18 }}>
            {isPartB ? "按左鍵 / 移動瞬間 才醒來傳資料！" : "平常幾乎零耗電（微瓦等級）"}
          </div>
          {/* Oscilloscope sleep-wake waveform */}
          <svg width={840} height={320} viewBox="0 0 840 320">
            {/* Baseline sleep zone */}
            <rect x={20} y={210} width={800} height={74} rx={12} fill="rgba(52,211,153,0.12)" stroke="rgba(52,211,153,0.35)" strokeWidth={3} />
            <text x={50} y={258} fill={THEME.emeraldSoft} fontSize={36} fontWeight={900} fontFamily={FONT_SANS}>
              Zzz 99% 深層休眠區
            </text>

            {/* Signal line with sharp wake-up spike */}
            <path
              d="M 20 220 L 380 220 L 400 220 L 415 55 L 430 220 L 450 220 L 820 220"
              fill="none"
              stroke={THEME.emerald}
              strokeWidth={8}
              strokeLinecap="round"
              strokeLinejoin="round"
            />
            {/* Moving tracer dot */}
            <circle
              cx={pulseX}
              cy={clickFlash ? 65 : 220}
              r={clickFlash ? 20 : 14}
              fill={clickFlash ? THEME.gold : THEME.emerald}
              stroke="#FFFFFF"
              strokeWidth={5}
            />
            {/* Spike annotation */}
            <rect x={462} y={32} width={330} height={78} rx={16} fill="rgba(255,208,0,0.18)" stroke={THEME.gold} strokeWidth={4} />
            <text x={627} y={83} fill={THEME.gold} fontSize={36} fontWeight={900} textAnchor="middle" fontFamily={FONT_SANS}>
              瞬間醒來傳封包！
            </text>
          </svg>
        </KineticCard>

        {isPartB && (
          <KineticCard accent={THEME.gold} style={{ padding: "24px 32px" }}>
            <div style={{ fontFamily: FONT_SANS, fontSize: 44, fontWeight: 900, color: THEME.gold }}>
              ⚡ 傳完立刻躺回去睡覺
            </div>
          </KineticCard>
        )}
      </div>
    </AbsoluteFill>
  );
};

/* ── Scene 3: Office Payoff (免佔孔 + 撐半年) ────────────────────────────── */
const Scene3OfficePayoff: React.FC<{ duration: number; split: number }> = ({ duration, split }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const splitF = Math.round(duration * split);
  const pop2 = spring({ frame: Math.max(0, frame - splitF), fps, config: { damping: 13, stiffness: 200 } });

  return (
    <AbsoluteFill>
      <LabGridBackground accent={THEME.emerald} />
      <div
        style={{
          position: "absolute",
          top: 230,
          left: SAFE.left,
          width: SAFE.contentWidth,
          display: "flex",
          flexDirection: "column",
          gap: 32,
        }}
      >
        <div
          style={{
            fontFamily: FONT_DISPLAY,
            fontSize: 82,
            fontWeight: 900,
            color: "#FFFFFF",
            lineHeight: 1.12,
          }}
        >
          BLE 藍牙滑鼠兩大爽點
        </div>

        <KineticCard accent={THEME.cyan}>
          <div style={{ fontFamily: FONT_SANS, fontSize: 38, fontWeight: 900, color: THEME.cyanSoft }}>
            攜帶零負擔
          </div>
          <div style={{ fontFamily: FONT_DISPLAY, fontSize: 78, fontWeight: 900, color: "#FFFFFF", marginTop: 10 }}>
            免佔 USB 孔
          </div>
          <div style={{ fontFamily: FONT_SANS, fontSize: 40, fontWeight: 700, color: THEME.muted, marginTop: 12 }}>
            出門開筆電秒連・再也不怕丟接收器
          </div>
        </KineticCard>

        <div
          style={{
            transform: `scale(${frame >= splitF ? interpolate(pop2, [0, 1], [0.9, 1]) : 0.96})`,
            opacity: frame >= splitF ? 1 : 0.45,
          }}
        >
          <KineticCard accent={THEME.emerald}>
            <div style={{ fontFamily: FONT_SANS, fontSize: 38, fontWeight: 900, color: THEME.emeraldSoft }}>
              極致省電續航
            </div>
            <div style={{ fontFamily: FONT_DISPLAY, fontSize: 86, fontWeight: 900, color: THEME.gold, marginTop: 8 }}>
              1 顆電池 撐半年
            </div>
            <div style={{ fontFamily: FONT_SANS, fontSize: 40, fontWeight: 700, color: THEME.muted, marginTop: 12 }}>
              三號電池直接穩用 6 個月以上
            </div>
          </KineticCard>
        </div>
      </div>
    </AbsoluteFill>
  );
};

/* ── Scene 4: Gaming Twist (7.5ms / 133 Hz 游標會飄) ─────────────────────── */
const Scene4GamingTwist: React.FC<{ duration: number; split: number }> = ({ duration, split }) => {
  const frame = useCurrentFrame();
  const splitF = Math.round(duration * split);
  const isPartB = frame >= splitF;

  // Sparse 133 Hz cursor dots along a curve
  const progress = Math.min(1, ((frame - splitF) % 60) / 50);
  const totalSparseDots = 9;

  return (
    <AbsoluteFill>
      <LabGridBackground accent={THEME.crimson} />
      <div
        style={{
          position: "absolute",
          top: 220,
          left: SAFE.left,
          width: SAFE.contentWidth,
          display: "flex",
          flexDirection: "column",
          gap: 26,
        }}
      >
        <div
          style={{
            alignSelf: "flex-start",
            padding: "14px 28px",
            borderRadius: 16,
            backgroundColor: THEME.crimson,
            fontFamily: FONT_SANS,
            fontSize: 44,
            fontWeight: 900,
            color: "#FFFFFF",
            boxShadow: "0 12px 30px rgba(239,68,68,0.6)",
          }}
        >
          ⚠️ 但打射擊遊戲 千萬別用藍牙！
        </div>

        <KineticCard accent={THEME.coral}>
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "baseline" }}>
            <div>
              <div style={{ fontFamily: FONT_SANS, fontSize: 36, fontWeight: 900, color: THEME.muted }}>
                BLE 最小連線間隔
              </div>
              <div style={{ fontFamily: FONT_DISPLAY, fontSize: 96, fontWeight: 900, color: THEME.coral }}>
                7.5 ms
              </div>
            </div>
            <div style={{ textAlign: "right" }}>
              <div style={{ fontFamily: FONT_SANS, fontSize: 36, fontWeight: 900, color: THEME.muted }}>
                最高回報率
              </div>
              <div style={{ fontFamily: FONT_DISPLAY, fontSize: 96, fontWeight: 900, color: THEME.gold }}>
                133 Hz
              </div>
            </div>
          </div>
        </KineticCard>

        {isPartB && (
          <KineticCard accent={THEME.orange} style={{ padding: "26px 30px" }}>
            <div style={{ fontFamily: FONT_SANS, fontSize: 42, fontWeight: 900, color: "#FFFFFF", marginBottom: 14 }}>
              實測體感：游標稀疏、飄飄慢半拍
            </div>
            <svg width={840} height={280} viewBox="0 0 840 280">
              <rect x={10} y={10} width={820} height={260} rx={18} fill="#081121" stroke="rgba(251,113,133,0.45)" strokeWidth={4} />
              {Array.from({ length: totalSparseDots }).map((_, i) => {
                const u = i / (totalSparseDots - 1);
                if (u > Math.max(0.15, progress)) return null;
                const x = 80 + u * 680;
                const y = 210 - Math.sin(u * Math.PI) * 145;
                return (
                  <circle
                    key={i}
                    cx={x}
                    cy={y}
                    r={16}
                    fill={THEME.coral}
                    opacity={0.35 + u * 0.65}
                    stroke="#FFFFFF"
                    strokeWidth={3}
                  />
                );
              })}
              <text x={420} y={248} fill={THEME.coral} fontSize={36} fontWeight={900} textAnchor="middle" fontFamily={FONT_SANS}>
                BLE 133 Hz · 採樣點稀疏卡頓
              </text>
            </svg>
          </KineticCard>
        )}
      </div>
    </AbsoluteFill>
  );
};

/* ── Scene 5: 2.4 GHz 1,000 Hz Showdown & Verdict ────────────────────────── */
const Scene5Verdict: React.FC<{ duration: number; split: number }> = ({ duration, split }) => {
  const frame = useCurrentFrame();
  const splitF = Math.round(duration * split);
  const isPartB = frame >= splitF;
  const raceP = Math.min(1, frame / Math.max(1, splitF - 6));

  return (
    <AbsoluteFill>
      <LabGridBackground accent={THEME.cyan} />
      <div
        style={{
          position: "absolute",
          top: 220,
          left: SAFE.left,
          width: SAFE.contentWidth,
          display: "flex",
          flexDirection: "column",
          gap: 26,
        }}
      >
        {!isPartB ? (
          <>
            <div style={{ fontFamily: FONT_DISPLAY, fontSize: 80, fontWeight: 900, color: THEME.cyan }}>
              電競專屬 2.4 GHz 接收器
            </div>
            <KineticCard accent={THEME.cyan} style={{ padding: "28px 30px" }}>
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "baseline", marginBottom: 16 }}>
                <span style={{ fontFamily: FONT_DISPLAY, fontSize: 96, fontWeight: 900, color: THEME.gold }}>
                  1,000 Hz
                </span>
                <span style={{ fontFamily: FONT_SANS, fontSize: 48, fontWeight: 900, color: THEME.cyanSoft }}>
                  1 ms 極速回報
                </span>
              </div>
              <svg width={840} height={340} viewBox="0 0 840 340">
                {/* Top track: BLE 133 Hz */}
                <text x={24} y={44} fill={THEME.coral} fontSize={36} fontWeight={900} fontFamily={FONT_SANS}>
                  BLE 藍牙 · 133 Hz (7.5 ms)
                </text>
                <line x1={30} y1={105} x2={810} y2={105} stroke="rgba(255,255,255,0.16)" strokeWidth={6} />
                {Array.from({ length: 8 }).map((_, i) => {
                  const u = i / 7;
                  if (u > raceP) return null;
                  return <circle key={i} cx={45 + u * 750} cy={105} r={14} fill={THEME.coral} />;
                })}

                {/* Bottom track: 2.4 GHz 1,000 Hz */}
                <text x={24} y={208} fill={THEME.cyan} fontSize={36} fontWeight={900} fontFamily={FONT_SANS}>
                  專屬 2.4 GHz · 1,000 Hz (1 ms)
                </text>
                <line x1={30} y1={270} x2={810} y2={270} stroke="rgba(56,189,248,0.28)" strokeWidth={6} />
                {Array.from({ length: 42 }).map((_, i) => {
                  const u = i / 41;
                  if (u > raceP) return null;
                  return <circle key={i} cx={45 + u * 750} cy={270} r={11} fill={THEME.cyan} />;
                })}
              </svg>
            </KineticCard>
          </>
        ) : (
          <>
            <div style={{ fontFamily: FONT_DISPLAY, fontSize: 82, fontWeight: 900, color: THEME.gold }}>
              一句話秒懂怎麼連！
            </div>
            <KineticCard accent={THEME.emerald}>
              <div style={{ fontFamily: FONT_SANS, fontSize: 40, fontWeight: 900, color: THEME.emeraldSoft }}>
                文書辦公・攜帶筆電
              </div>
              <div style={{ fontFamily: FONT_DISPLAY, fontSize: 74, fontWeight: 900, color: "#FFFFFF", marginTop: 8 }}>
                直接連 BLE 藍牙
              </div>
              <div style={{ fontFamily: FONT_SANS, fontSize: 38, fontWeight: 700, color: THEME.muted, marginTop: 10 }}>
                省電撐半年・免插 USB 接收器
              </div>
            </KineticCard>
            <KineticCard accent={THEME.cyan}>
              <div style={{ fontFamily: FONT_SANS, fontSize: 40, fontWeight: 900, color: THEME.cyanSoft }}>
                打射擊 / 電競遊戲
              </div>
              <div style={{ fontFamily: FONT_DISPLAY, fontSize: 74, fontWeight: 900, color: THEME.gold, marginTop: 8 }}>
                插 2.4 GHz 接收器
              </div>
              <div style={{ fontFamily: FONT_SANS, fontSize: 38, fontWeight: 700, color: THEME.muted, marginTop: 10 }}>
                1 毫秒 1,000 Hz 絲滑不飄移
              </div>
            </KineticCard>
          </>
        )}
      </div>
    </AbsoluteFill>
  );
};

/* ── Scene 6: Long-Video Lure + High-Contrast Animated CTA Button ────────── */
const Scene6LongCta: React.FC<{ duration: number; split: number }> = ({ duration, split }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const ctaPulse = 1 + Math.sin(frame * 0.24) * 0.045;
  const arrowBounce = Math.sin(frame * 0.28) * 14;
  const enter = spring({ frame, fps, config: { damping: 14, stiffness: 200 } });

  return (
    <AbsoluteFill>
      <LabGridBackground accent={THEME.gold} />
      <div
        style={{
          position: "absolute",
          top: 220,
          left: SAFE.left,
          width: SAFE.contentWidth,
          display: "flex",
          flexDirection: "column",
          gap: 28,
          transform: `scale(${interpolate(enter, [0, 1], [0.95, 1])})`,
        }}
      >
        <div
          style={{
            alignSelf: "flex-start",
            padding: "12px 28px",
            borderRadius: 16,
            backgroundColor: "rgba(255,208,0,0.2)",
            border: `3px solid ${THEME.gold}`,
            fontFamily: FONT_SANS,
            fontSize: 40,
            fontWeight: 900,
            color: THEME.goldSoft,
          }}
        >
          完整版長片更精彩！
        </div>

        <div
          style={{
            fontFamily: FONT_DISPLAY,
            fontSize: 78,
            fontWeight: 900,
            color: "#FFFFFF",
            lineHeight: 1.14,
          }}
        >
          同樣寫「藍牙 5.3」
          <br />
          耗電為何差幾十倍？
        </div>

        {/* Two-card teaser: Earbuds 6h vs AirTag 1 Year */}
        <div style={{ display: "flex", gap: 22 }}>
          <KineticCard accent={THEME.coral} style={{ flex: 1, padding: "26px 24px" }}>
            <div style={{ fontFamily: FONT_SANS, fontSize: 38, fontWeight: 900, color: THEME.coral }}>
              藍牙耳機
            </div>
            <div style={{ fontFamily: FONT_DISPLAY, fontSize: 80, fontWeight: 900, color: "#FFFFFF", marginTop: 8 }}>
              6 小時
            </div>
            <div style={{ fontFamily: FONT_SANS, fontSize: 34, fontWeight: 700, color: THEME.muted, marginTop: 8 }}>
              經典藍牙耗電
            </div>
          </KineticCard>

          <KineticCard accent={THEME.emerald} style={{ flex: 1, padding: "26px 24px" }}>
            <div style={{ fontFamily: FONT_SANS, fontSize: 38, fontWeight: 900, color: THEME.emerald }}>
              AirTag
            </div>
            <div style={{ fontFamily: FONT_DISPLAY, fontSize: 80, fontWeight: 900, color: THEME.gold, marginTop: 8 }}>
              撐 1 年
            </div>
            <div style={{ fontFamily: FONT_SANS, fontSize: 34, fontWeight: 700, color: THEME.muted, marginTop: 8 }}>
              BLE 鈕扣電池
            </div>
          </KineticCard>
        </div>

        {/* High-contrast pulsing CTA button pointing down to YouTube Shorts Related Video */}
        <div
          style={{
            marginTop: 18,
            display: "flex",
            flexDirection: "column",
            alignItems: "center",
            gap: 16,
          }}
        >
          <div
            style={{
              width: "100%",
              padding: "26px 32px",
              borderRadius: 26,
              background: "linear-gradient(90deg, #FFD000 0%, #FF8A00 100%)",
              border: "5px solid #FFFFFF",
              boxShadow: "0 18px 46px rgba(255, 208, 0, 0.55)",
              textAlign: "center",
              transform: `scale(${ctaPulse})`,
            }}
          >
            <div
              style={{
                fontFamily: FONT_SANS,
                fontSize: 48,
                fontWeight: 900,
                color: "#050A14",
                letterSpacing: "0.02em",
              }}
            >
              👇 點擊下方連結觀看完整版
            </div>
          </div>

          <div
            style={{
              fontFamily: FONT_SANS,
              fontSize: 56,
              fontWeight: 900,
              color: THEME.gold,
              transform: `translateY(${arrowBounce}px)`,
              textShadow: "0 6px 18px rgba(0,0,0,0.95)",
            }}
          >
            ⬇️⬇️⬇️
          </div>
        </div>
      </div>
    </AbsoluteFill>
  );
};

export const BluetoothClassicVsBleShort1Video: React.FC = () => {
  const frame = useCurrentFrame();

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

  const s1 = getScene("s01_hook");
  const s2 = getScene("s02_ble_sleep");
  const s3 = getScene("s03_office_payoff");
  const s4 = getScene("s04_gaming_twist");
  const s5 = getScene("s05_24ghz_verdict");
  const s6 = getScene("s06_long_cta");

  const activeScene = SCENES.find((s) => frame >= s.startFrame && frame < s.endFrame) ?? s6;
  const accentMap: Record<string, string> = {
    s01_hook: THEME.crimson,
    s02_ble_sleep: THEME.emerald,
    s03_office_payoff: THEME.emerald,
    s04_gaming_twist: THEME.coral,
    s05_24ghz_verdict: THEME.cyan,
    s06_long_cta: THEME.gold,
  };

  return (
    <AbsoluteFill style={{ backgroundColor: THEME.bg }}>
      <style>{fontCss}</style>

      {/* Pre-mixed -14 LUFS stereo master audio (narration + foley + 2200Hz LP 13% ducked BGM) */}
      <Audio src={staticFile(timelineData.masterAudio)} />

      <Sequence from={s1.startFrame} durationInFrames={s1.durationInFrames}>
        <Scene1Hook duration={s1.durationInFrames} split={s1.beatSplits[0]} />
      </Sequence>
      <Sequence from={s2.startFrame} durationInFrames={s2.durationInFrames}>
        <Scene2BleSleep duration={s2.durationInFrames} split={s2.beatSplits[0]} />
      </Sequence>
      <Sequence from={s3.startFrame} durationInFrames={s3.durationInFrames}>
        <Scene3OfficePayoff duration={s3.durationInFrames} split={s3.beatSplits[0]} />
      </Sequence>
      <Sequence from={s4.startFrame} durationInFrames={s4.durationInFrames}>
        <Scene4GamingTwist duration={s4.durationInFrames} split={s4.beatSplits[0]} />
      </Sequence>
      <Sequence from={s5.startFrame} durationInFrames={s5.durationInFrames}>
        <Scene5Verdict duration={s5.durationInFrames} split={s5.beatSplits[0]} />
      </Sequence>
      <Sequence from={s6.startFrame} durationInFrames={s6.durationInFrames}>
        <Scene6LongCta duration={s6.durationInFrames} split={s6.beatSplits[0]} />
      </Sequence>

      <TopHeaderAndProgress
        sectionLabel={activeScene.section}
        accent={accentMap[activeScene.scene] ?? THEME.cyan}
        totalFrames={BT_SHORT1_TOTAL_FRAMES}
      />

      <ShortsSubtitleBar subtitles={SUBTITLES} />
    </AbsoluteFill>
  );
};
