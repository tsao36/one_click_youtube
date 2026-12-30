import React from "react";
import { AbsoluteFill, Audio, Sequence, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import timelineData from "./timeline.json";
import { ASSET_PREFIX, FONT_DISPLAY, FONT_SANS, SAFE, THEME } from "./theme";

export const ROUTER_ANTENNA_SHORT_TOTAL_FRAMES = timelineData.totalFrames;

interface SceneTiming { scene: string; sceneId: number; section: string; startFrame: number; durationInFrames: number; }
interface SubtitleCue { index: number; text: string; startFrame: number; endFrame: number; }
const SCENES = timelineData.scenes as unknown as SceneTiming[];
const SUBTITLES = timelineData.subtitles as unknown as SubtitleCue[];

const DipoleDiagram: React.FC<{ sceneId: number; p: number; accent: string }> = ({ sceneId, p, accent }) => {
  const boxStyle: React.CSSProperties = {
    width: "100%", height: 560, borderRadius: 30, border: `5px solid ${accent}88`,
    background: "linear-gradient(160deg, #0B152A 0%, #050A16 100%)", padding: 34,
    display: "flex", flexDirection: "column", justifyContent: "space-between",
    boxShadow: "0 20px 52px rgba(0,0,0,0.65)", boxSizing: "border-box",
  };
  const pulse = 0.85 + Math.sin(p * Math.PI * 6) * 0.15;

  if (sceneId === 1) {
    return (
      <div style={boxStyle}>
        <div style={{ fontFamily: FONT_SANS, fontSize: 38, fontWeight: 900, color: "#FCA5A5", textAlign: "center" }}>天線尖端直指 2F = 直接送進死角！</div>
        <div style={{ position: "relative", height: 340, display: "flex", alignItems: "center", justifyContent: "center" }}>
          <div style={{ position: "absolute", top: 10, left: 60, right: 60, height: 110, borderRadius: 20, border: `4px dashed ${THEME.crimson}`, backgroundColor: "rgba(239,68,68,0.18)", display: "flex", alignItems: "center", justifyContent: "center", fontFamily: FONT_SANS, fontSize: 36, fontWeight: 900, color: "#FCA5A5" }}>2F 臥室：訊號空洞（NULL）</div>
          <div style={{ position: "absolute", top: 146, left: 30, right: 30, height: 14, borderRadius: 8, backgroundColor: "#475569" }} />
          <div style={{ position: "absolute", top: 190, left: 40, right: 40, height: 110, borderRadius: 55, backgroundColor: "rgba(56,189,248,0.28)", border: `4px solid ${THEME.cyan}`, display: "flex", alignItems: "center", justifyContent: "space-between", padding: "0 38px", boxSizing: "border-box", transform: `scaleX(${pulse})` }}>
            <span style={{ fontFamily: FONT_SANS, fontSize: 32, fontWeight: 900, color: "#FFFFFF" }}>← 最強</span>
            <span style={{ fontFamily: FONT_SANS, fontSize: 32, fontWeight: 900, color: "#FFFFFF" }}>最強 →</span>
          </div>
          <div style={{ position: "absolute", top: 170, width: 22, height: 120, borderRadius: 10, backgroundColor: THEME.amber, boxShadow: "0 0 18px rgba(245,158,11,0.75)" }} />
          <div style={{ position: "absolute", top: 282, width: 170, height: 42, borderRadius: 12, backgroundColor: "#1E293B", border: "3px solid #94A3B8" }} />
        </div>
        <div style={{ fontFamily: FONT_SANS, fontSize: 32, fontWeight: 900, color: THEME.amberBright, textAlign: "center" }}>能量只往左右巷子噴，樓上收不到</div>
      </div>
    );
  }
  if (sceneId === 2) {
    return (
      <div style={boxStyle}>
        <div style={{ fontFamily: FONT_SANS, fontSize: 38, fontWeight: 900, color: THEME.cyan, textAlign: "center" }}>燈泡球體迷思 vs 甜甜圈真相</div>
        <div style={{ display: "flex", gap: 24, height: 340, alignItems: "stretch" }}>
          <div style={{ flex: 1, borderRadius: 22, border: `4px solid ${THEME.crimson}`, backgroundColor: "rgba(239,68,68,0.12)", display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center", gap: 22, padding: 18 }}>
            <div style={{ fontFamily: FONT_SANS, fontSize: 34, fontWeight: 900, color: "#FCA5A5" }}>✕ 錯誤想像</div>
            <div style={{ width: 160, height: 160, borderRadius: 999, border: `6px dashed ${THEME.crimson}`, display: "flex", alignItems: "center", justifyContent: "center", fontFamily: FONT_SANS, fontSize: 56, fontWeight: 900, color: THEME.crimson }}>✕</div>
            <div style={{ fontFamily: FONT_SANS, fontSize: 30, fontWeight: 900, color: "#CBD5E1" }}>均勻球體</div>
          </div>
          <div style={{ flex: 1, borderRadius: 22, border: `4px solid ${THEME.cyan}`, backgroundColor: "rgba(56,189,248,0.14)", display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center", gap: 22, padding: 18 }}>
            <div style={{ fontFamily: FONT_SANS, fontSize: 34, fontWeight: 900, color: THEME.cyan }}>✓ 物理真相</div>
            <div style={{ position: "relative", display: "flex", alignItems: "center", justifyContent: "center", width: 240, height: 160 }}>
              <div style={{ width: 108, height: 90, borderRadius: 999, backgroundColor: "rgba(56,189,248,0.4)", border: `4px solid ${THEME.cyan}` }} />
              <div style={{ width: 18, height: 146, borderRadius: 8, backgroundColor: THEME.amber, margin: "0 4px" }} />
              <div style={{ width: 108, height: 90, borderRadius: 999, backgroundColor: "rgba(251,146,60,0.4)", border: `4px solid ${THEME.orange}` }} />
            </div>
            <div style={{ fontFamily: FONT_SANS, fontSize: 30, fontWeight: 900, color: THEME.amberBright }}>挖空甜甜圈</div>
          </div>
        </div>
        <div style={{ fontFamily: FONT_SANS, fontSize: 32, fontWeight: 900, color: "#CBD5E1", textAlign: "center" }}>天線就是插在甜甜圈中心那根吸管</div>
      </div>
    );
  }
  if (sceneId === 3) {
    return (
      <div style={boxStyle}>
        <div style={{ fontFamily: FONT_SANS, fontSize: 38, fontWeight: 900, color: THEME.amberBright, textAlign: "center" }}>半波偶極輻射強弱分布</div>
        <div style={{ display: "flex", flexDirection: "column", gap: 22 }}>
          {[
            { label: "正上方尖端", val: "極弱死角", w: "14%", col: THEME.crimson },
            { label: "側面水平腰帶", val: "訊號最強", w: "94%", col: THEME.emerald },
            { label: "正下方底座", val: "極弱死角", w: "14%", col: THEME.crimson },
          ].map((row) => (
            <div key={row.label} style={{ display: "flex", flexDirection: "column", gap: 10 }}>
              <div style={{ display: "flex", justifyContent: "space-between", fontFamily: FONT_SANS, fontSize: 34, fontWeight: 900, color: "#FFFFFF" }}>
                <span>{row.label}</span>
                <span style={{ color: row.col }}>{row.val}</span>
              </div>
              <div style={{ width: "100%", height: 58, borderRadius: 14, backgroundColor: "rgba(255,255,255,0.08)", border: `3px solid ${row.col}88`, padding: 5, boxSizing: "border-box" }}>
                <div style={{ width: row.w, height: "100%", borderRadius: 10, backgroundColor: row.col }} />
              </div>
            </div>
          ))}
        </div>
        <div style={{ fontFamily: FONT_SANS, fontSize: 32, fontWeight: 900, color: THEME.cyan, textAlign: "center" }}>能量永遠垂直於金屬天線本體發射</div>
      </div>
    );
  }
  if (sceneId === 4) {
    return (
      <div style={boxStyle}>
        <div style={{ fontFamily: FONT_SANS, fontSize: 38, fontWeight: 900, color: THEME.emerald, textAlign: "center" }}>立刻對號入座：你家怎麼擺？</div>
        <div style={{ display: "flex", flexDirection: "column", gap: 26 }}>
          <div style={{ padding: "26px 28px", borderRadius: 22, border: `4px solid ${THEME.cyan}`, backgroundColor: "rgba(56,189,248,0.12)" }}>
            <div style={{ fontFamily: FONT_SANS, fontSize: 38, fontWeight: 900, color: THEME.cyan, marginBottom: 8 }}>單層公寓 → 全部豎直</div>
            <div style={{ fontFamily: FONT_SANS, fontSize: 31, fontWeight: 700, color: "#E2E8F0" }}>甜甜圈貼著同樓層鋪滿客廳與房間</div>
          </div>
          <div style={{ padding: "26px 28px", borderRadius: 22, border: `4px solid ${THEME.emerald}`, backgroundColor: "rgba(52,211,153,0.14)" }}>
            <div style={{ fontFamily: FONT_SANS, fontSize: 38, fontWeight: 900, color: THEME.emerald, marginBottom: 8 }}>透天／樓中樓 → 撥平 1 根！</div>
            <div style={{ fontFamily: FONT_SANS, fontSize: 31, fontWeight: 700, color: "#E2E8F0" }}>一垂直一水平，補齊上下樓層覆蓋</div>
          </div>
        </div>
        <div style={{ fontFamily: FONT_SANS, fontSize: 31, fontWeight: 900, color: THEME.amberBright, textAlign: "center" }}>免花一毛錢，今晚回家立刻調整</div>
      </div>
    );
  }
  return (
    <div style={boxStyle}>
      <div style={{ fontFamily: FONT_SANS, fontSize: 40, fontWeight: 900, color: THEME.amberBright, textAlign: "center" }}>完整 3D 解析還揭曉：</div>
      <div style={{ display: "flex", flexDirection: "column", gap: 22 }}>
        {["✓ 易開罐鋁箔紙真的能翻倍？", "✓ 6 根／8 根天線怎麼交叉擺？", "✓ 圓筒 Mesh 路由器內部陣列"].map((line) => (
          <div key={line} style={{ padding: "24px 28px", borderRadius: 20, backgroundColor: "rgba(255,210,63,0.12)", border: `4px solid ${THEME.amberBright}`, fontFamily: FONT_SANS, fontSize: 36, fontWeight: 900, color: "#FFFFFF" }}>{line}</div>
        ))}
      </div>
      <div style={{ fontFamily: FONT_SANS, fontSize: 33, fontWeight: 900, color: THEME.cyan, textAlign: "center" }}>點下方相關影片一次擺對！</div>
    </div>
  );
};

const SceneView: React.FC<{ scene: SceneTiming }> = ({ scene }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const pop = spring({ frame, fps, config: { damping: 14, stiffness: 150 } });
  const accent = [THEME.crimson, THEME.cyan, THEME.orange, THEME.emerald, THEME.amberBright][scene.sceneId - 1] || THEME.cyan;
  const copy = [
    { big: "天線全朝天都擺錯！", sub: "2F 剛好掉進訊號死角", cards: ["住透天的先別急著換機器", "尖端對準哪裡就死在哪裡"] },
    { big: "不是燈泡，是甜甜圈", sub: "真實 Wi-Fi 輻射場型", cards: ["廣告畫成球體是錯的", "能量集中在側面腰帶"] },
    { big: "上下兩端幾乎沒訊號", sub: "偶極天線的軸線空洞", cards: ["側面水平能量最強", "正上方正下方最微弱"] },
    { big: "1 招救回樓上訊號", sub: "一垂直一水平鋪開樓層", cards: ["單層公寓全豎直就好", "透天記得撥平其中一根"] },
    { big: "鋁箔紙＋6 根怎麼擺？", sub: "完整 3D 電磁場拆解", cards: ["點下方相關影片直接看", "別再被弱電箱吃掉訊號"] },
  ][scene.sceneId - 1];
  const activeIdx = frame < scene.durationInFrames * 0.5 ? 0 : 1;

  return (
    <AbsoluteFill style={{ background: `radial-gradient(circle at 28% 18%, ${accent}26 0%, #070E20 55%, #040710 100%)` }}>
      <div style={{ position: "absolute", top: 0, left: 0, right: 0, height: 10, backgroundColor: "rgba(255,255,255,0.16)" }}>
        <div style={{ height: "100%", width: `${Math.min(100, ((scene.startFrame + frame) / ROUTER_ANTENNA_SHORT_TOTAL_FRAMES) * 100)}%`, backgroundColor: accent }} />
      </div>
      <div style={{ position: "absolute", top: SAFE.top, left: SAFE.left, display: "inline-flex", width: "fit-content", padding: "10px 26px", borderRadius: 999, backgroundColor: THEME.surfaceDark, border: `4px solid ${accent}`, color: accent, fontFamily: FONT_SANS, fontSize: 34, fontWeight: 900 }}>{scene.section}</div>
      <div style={{ position: "absolute", top: 140, left: SAFE.left, right: SAFE.right, display: "flex", flexDirection: "column", gap: 26, transform: `translateY(${interpolate(pop, [0, 1], [28, 0])}px)`, opacity: interpolate(pop, [0, 1], [0.25, 1]) }}>
        <div style={{ fontFamily: FONT_DISPLAY, fontSize: 72, fontWeight: 900, color: "#FFFFFF", lineHeight: 1.12 }}>{copy.big}</div>
        <div style={{ display: "inline-flex", width: "fit-content", padding: "10px 26px", borderRadius: 16, backgroundColor: accent, color: THEME.ink, fontFamily: FONT_SANS, fontSize: 36, fontWeight: 900 }}>{copy.sub}</div>
        <DipoleDiagram sceneId={scene.sceneId} p={frame / Math.max(1, scene.durationInFrames)} accent={accent} />
        <div style={{ display: "flex", flexDirection: "column", gap: 18 }}>
          {copy.cards.map((t, i) => (
            <div key={i} style={{ display: "flex", alignItems: "center", gap: 20, padding: "20px 28px", borderRadius: 22, backgroundColor: i === activeIdx ? "rgba(15,23,42,0.94)" : "rgba(15,23,42,0.48)", border: `4px solid ${i === activeIdx ? accent : "rgba(255,255,255,0.16)"}`, opacity: i === activeIdx ? 1 : 0.45 }}>
              <div style={{ width: 46, height: 46, borderRadius: 999, backgroundColor: i === activeIdx ? accent : "rgba(255,255,255,0.18)", color: THEME.ink, display: "flex", alignItems: "center", justifyContent: "center", fontFamily: FONT_SANS, fontSize: 32, fontWeight: 900, flexShrink: 0 }}>{i + 1}</div>
              <div style={{ fontFamily: FONT_SANS, fontSize: 40, fontWeight: 900, color: "#FFFFFF" }}>{t}</div>
            </div>
          ))}
        </div>
      </div>
      {scene.sceneId === 5 && (
        <div style={{ position: "absolute", left: SAFE.left, bottom: 350, display: "inline-flex", width: "fit-content", padding: "14px 28px", borderRadius: 999, backgroundColor: THEME.amberBright, color: THEME.ink, fontFamily: FONT_SANS, fontSize: 38, fontWeight: 900 }}>↓ 點下方看 3D 完整版</div>
      )}
    </AbsoluteFill>
  );
};

export const RouterAntennaShortVideo: React.FC = () => {
  const frame = useCurrentFrame();
  const cue = SUBTITLES.find((s) => frame >= s.startFrame && frame <= s.endFrame);
  const fontCss = `
    @font-face { font-family: 'OpenHuninn'; src: url('${staticFile(`${ASSET_PREFIX}/fonts/jf-openhuninn-2.1.ttf`)}') format('truetype'); }
    @font-face { font-family: 'GenYoMin'; src: url('${staticFile(`${ASSET_PREFIX}/fonts/GenYoMin2TW-B.otf`)}') format('opentype'); font-weight: bold; }
  `;
  return (
    <AbsoluteFill style={{ backgroundColor: THEME.bg }}>
      <style>{fontCss}</style>
      <Audio src={staticFile(`${ASSET_PREFIX}/${timelineData.audioFile}`)} />
      {SCENES.map((sc) => (
        <Sequence key={sc.scene} from={sc.startFrame} durationInFrames={sc.durationInFrames}><SceneView scene={sc} /></Sequence>
      ))}
      {cue && (
        <div style={{ position: "absolute", left: SAFE.left, right: SAFE.right, bottom: SAFE.bottom, display: "flex", justifyContent: "center", zIndex: 95 }}>
          <div style={{ display: "inline-flex", width: "fit-content", maxWidth: 1080 - SAFE.left - SAFE.right, padding: "16px 32px", borderRadius: 22, backgroundColor: "rgba(4,9,20,0.94)", border: "3px solid rgba(255,255,255,0.22)", color: "#FFFFFF", fontFamily: FONT_SANS, fontSize: 46, fontWeight: 900, lineHeight: 1.25, textAlign: "center" }}>{cue.text}</div>
        </div>
      )}
    </AbsoluteFill>
  );
};
