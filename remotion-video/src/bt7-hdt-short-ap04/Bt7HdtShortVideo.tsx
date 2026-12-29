import React from "react";
import { AbsoluteFill, Audio, Sequence, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import timelineData from "./timeline.json";
import { ASSET_PREFIX, FONT_DISPLAY, FONT_SANS, SAFE, THEME } from "./theme";

export const BT7_HDT_SHORT_TOTAL_FRAMES = timelineData.totalFrames;

interface SceneTiming { scene: string; sceneId: number; section: string; startFrame: number; durationInFrames: number; }
interface SubtitleCue { index: number; text: string; startFrame: number; endFrame: number; }
const SCENES = timelineData.scenes as unknown as SceneTiming[];
const SUBTITLES = timelineData.subtitles as unknown as SubtitleCue[];

const Diagram: React.FC<{ sceneId: number; p: number; accent: string }> = ({ sceneId, p, accent }) => {
  const boxStyle: React.CSSProperties = {
    width: "100%", height: 560, borderRadius: 30, border: `5px solid ${accent}88`,
    background: "linear-gradient(160deg, #0B152A 0%, #050A16 100%)", padding: 36,
    display: "flex", flexDirection: "column", justifyContent: "space-between",
    boxShadow: "0 20px 52px rgba(0,0,0,0.65)", boxSizing: "border-box",
  };
  if (sceneId === 1 || sceneId === 2) {
    return (
      <div style={boxStyle}>
        <div style={{ fontFamily: FONT_SANS, fontSize: 38, fontWeight: 900, color: sceneId === 1 ? THEME.crimson : THEME.amberBright }}>
          {sceneId === 1 ? "無損音樂 vs 傳統藍牙水管" : "EDR 實際頻寬只有 2–3 Mbps"}
        </div>
        <div style={{ display: "flex", flexDirection: "column", gap: 34 }}>
          <div>
            <div style={{ fontFamily: FONT_SANS, fontSize: 34, fontWeight: 900, color: THEME.cyan, marginBottom: 12 }}>CD 無損音訊需求：1.41 Mbps+</div>
            <div style={{ width: "100%", height: 74, borderRadius: 16, backgroundColor: "rgba(56,189,248,0.16)", border: `4px solid ${THEME.cyan}`, padding: 6, boxSizing: "border-box" }}>
              <div style={{ width: "86%", height: "100%", borderRadius: 10, backgroundColor: THEME.cyan }} />
            </div>
          </div>
          <div>
            <div style={{ fontFamily: FONT_SANS, fontSize: 34, fontWeight: 900, color: THEME.crimson, marginBottom: 12 }}>SBC / AAC 壓縮後：0.3 Mbps</div>
            <div style={{ width: "100%", height: 74, borderRadius: 16, backgroundColor: "rgba(239,68,68,0.14)", border: `4px solid ${THEME.crimson}`, padding: 6, boxSizing: "border-box" }}>
              <div style={{ width: "22%", height: "100%", borderRadius: 10, backgroundColor: THEME.crimson }} />
            </div>
          </div>
        </div>
        <div style={{ fontFamily: FONT_SANS, fontSize: 34, fontWeight: 900, color: "#CBD5E1", textAlign: "center" }}>細節被狠狠砍掉，才能塞進細水管</div>
      </div>
    );
  }
  if (sceneId === 3) {
    return (
      <div style={boxStyle}>
        <div style={{ fontFamily: FONT_SANS, fontSize: 40, fontWeight: 900, color: THEME.emerald, textAlign: "center" }}>HDT 物理速度暴衝近 4 倍！</div>
        <div style={{ display: "flex", alignItems: "flex-end", justifyContent: "space-around", height: 320 }}>
          <div style={{ display: "flex", flexDirection: "column", alignItems: "center", gap: 12 }}>
            <div style={{ width: 170, height: 84, borderRadius: 18, backgroundColor: THEME.crimson, display: "flex", alignItems: "center", justifyContent: "center", fontFamily: FONT_SANS, fontSize: 36, fontWeight: 900, color: "#FFFFFF" }}>EDR</div>
            <div style={{ fontFamily: FONT_SANS, fontSize: 38, fontWeight: 900, color: "#FCA5A5" }}>2 Mbps</div>
          </div>
          <div style={{ display: "flex", flexDirection: "column", alignItems: "center", gap: 12 }}>
            <div style={{ width: 170, height: Math.max(90, Math.round(285 * Math.min(1, 0.35 + p * 0.65))), borderRadius: 18, backgroundColor: THEME.emerald, boxShadow: "0 0 28px rgba(52,211,153,0.5)", display: "flex", alignItems: "center", justifyContent: "center", fontFamily: FONT_SANS, fontSize: 40, fontWeight: 900, color: THEME.ink }}>HDT</div>
            <div style={{ fontFamily: FONT_SANS, fontSize: 40, fontWeight: 900, color: THEME.emerald }}>7.5 Mbps</div>
          </div>
        </div>
        <div style={{ fontFamily: FONT_SANS, fontSize: 34, fontWeight: 900, color: THEME.amberBright, textAlign: "center" }}>耗電更低・無損音訊終於裝得下</div>
      </div>
    );
  }
  if (sceneId === 4) {
    return (
      <div style={boxStyle}>
        <div style={{ fontFamily: FONT_SANS, fontSize: 38, fontWeight: 900, color: THEME.cyan }}>逃離爆滿 2.4GHz 擁擠戰場</div>
        <div style={{ display: "flex", flexDirection: "column", gap: 22 }}>
          {[
            { name: "2.4 GHz", desc: "塞滿 Wi-Fi / 微波爐", c: THEME.crimson, badge: "超擁擠" },
            { name: "5 GHz", desc: "高頻寬・干擾極低", c: THEME.cyan, badge: "新通道" },
            { name: "6 GHz", desc: "最乾淨・超低延遲", c: THEME.emerald, badge: "未來王牌" },
          ].map((b) => (
            <div key={b.name} style={{ display: "flex", alignItems: "center", justifyContent: "space-between", padding: "22px 26px", borderRadius: 20, border: `4px solid ${b.c}`, backgroundColor: "rgba(255,255,255,0.05)" }}>
              <div>
                <div style={{ fontFamily: FONT_SANS, fontSize: 42, fontWeight: 900, color: b.c }}>{b.name}</div>
                <div style={{ fontFamily: FONT_SANS, fontSize: 30, fontWeight: 700, color: "#CBD5E1" }}>{b.desc}</div>
              </div>
              <div style={{ display: "inline-flex", width: "fit-content", padding: "8px 20px", borderRadius: 999, backgroundColor: b.c, color: THEME.ink, fontFamily: FONT_SANS, fontSize: 30, fontWeight: 900 }}>{b.badge}</div>
            </div>
          ))}
        </div>
      </div>
    );
  }
  return (
    <div style={boxStyle}>
      <div style={{ fontFamily: FONT_SANS, fontSize: 40, fontWeight: 900, color: THEME.emerald, textAlign: "center" }}>現在買耳機就能無損嗎？</div>
      <div style={{ display: "flex", flexDirection: "column", gap: 22 }}>
        {["✓ 手機與耳機晶片須雙端支援", "✓ 5/6GHz 穿牆較弱適合貼身", "✓ 串流來源必須提供無損原檔"].map((line) => (
          <div key={line} style={{ padding: "24px 28px", borderRadius: 20, backgroundColor: "rgba(52,211,153,0.12)", border: `4px solid ${THEME.emerald}`, fontFamily: FONT_SANS, fontSize: 38, fontWeight: 900, color: "#FFFFFF" }}>{line}</div>
        ))}
      </div>
      <div style={{ fontFamily: FONT_SANS, fontSize: 34, fontWeight: 900, color: THEME.amberBright, textAlign: "center" }}>完整版含 3 大避雷清單</div>
    </div>
  );
};

const SceneView: React.FC<{ scene: SceneTiming }> = ({ scene }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const pop = spring({ frame, fps, config: { damping: 14, stiffness: 150 } });
  const accent = [THEME.crimson, THEME.amberBright, THEME.emerald, THEME.cyan, THEME.emerald][scene.sceneId - 1] || THEME.cyan;
  const copy = [
    { big: "8千耳機輸給2百有線？", sub: "卡在20年沒變的速度牆", cards: ["問題不在耳機單體", "關鍵是藍牙頻寬上限"] },
    { big: "只有 2–3 Mbps 細水管", sub: "逼手機砍掉高頻細節", cards: ["扣掉干擾重傳空間更少", "SBC/AAC 只能一路壓縮"] },
    { big: "HDT 飆上 7.5 Mbps", sub: "藍牙 7.0 速度翻近4倍", cards: ["無損音訊終於裝得下", "晶片更快收工更省電"] },
    { big: "準備跳進 5/6 GHz！", sub: "告別 2.4GHz 干擾戰場", cards: ["避開老舊 Wi-Fi 撞車", "AR 眼鏡與電競大升級"] },
    { big: "現在買能無損嗎？", sub: "3 大避雷條件一次看", cards: ["點左下角看完整解析", "買前少踩一個大坑"] },
  ][scene.sceneId - 1];
  const activeIdx = frame < scene.durationInFrames * 0.5 ? 0 : 1;

  return (
    <AbsoluteFill style={{ background: `radial-gradient(circle at 28% 18%, ${accent}26 0%, #070E20 55%, #040710 100%)` }}>
      <div style={{ position: "absolute", top: 0, left: 0, right: 0, height: 10, backgroundColor: "rgba(255,255,255,0.16)" }}>
        <div style={{ height: "100%", width: `${Math.min(100, ((scene.startFrame + frame) / BT7_HDT_SHORT_TOTAL_FRAMES) * 100)}%`, backgroundColor: accent }} />
      </div>
      <div style={{ position: "absolute", top: SAFE.top, left: SAFE.left, display: "inline-flex", width: "fit-content", padding: "10px 26px", borderRadius: 999, backgroundColor: THEME.surfaceDark, border: `4px solid ${accent}`, color: accent, fontFamily: FONT_SANS, fontSize: 34, fontWeight: 900 }}>{scene.section}</div>
      <div style={{ position: "absolute", top: 140, left: SAFE.left, right: SAFE.right, display: "flex", flexDirection: "column", gap: 26, transform: `translateY(${interpolate(pop, [0, 1], [28, 0])}px)`, opacity: interpolate(pop, [0, 1], [0.25, 1]) }}>
        <div style={{ fontFamily: FONT_DISPLAY, fontSize: 74, fontWeight: 900, color: "#FFFFFF", lineHeight: 1.12 }}>{copy.big}</div>
        <div style={{ display: "inline-flex", width: "fit-content", padding: "10px 26px", borderRadius: 16, backgroundColor: accent, color: THEME.ink, fontFamily: FONT_SANS, fontSize: 38, fontWeight: 900 }}>{copy.sub}</div>
        <Diagram sceneId={scene.sceneId} p={frame / Math.max(1, scene.durationInFrames)} accent={accent} />
        <div style={{ display: "flex", flexDirection: "column", gap: 18 }}>
          {copy.cards.map((t, i) => (
            <div key={i} style={{ display: "flex", alignItems: "center", gap: 20, padding: "20px 28px", borderRadius: 22, backgroundColor: i === activeIdx ? "rgba(15,23,42,0.94)" : "rgba(15,23,42,0.48)", border: `4px solid ${i === activeIdx ? accent : "rgba(255,255,255,0.16)"}`, opacity: i === activeIdx ? 1 : 0.45 }}>
              <div style={{ width: 46, height: 46, borderRadius: 999, backgroundColor: i === activeIdx ? accent : "rgba(255,255,255,0.18)", color: THEME.ink, display: "flex", alignItems: "center", justifyContent: "center", fontFamily: FONT_SANS, fontSize: 32, fontWeight: 900, flexShrink: 0 }}>{i + 1}</div>
              <div style={{ fontFamily: FONT_SANS, fontSize: 42, fontWeight: 900, color: "#FFFFFF" }}>{t}</div>
            </div>
          ))}
        </div>
      </div>
      {scene.sceneId === 5 && (
        <div style={{ position: "absolute", left: SAFE.left, bottom: 350, display: "inline-flex", width: "fit-content", padding: "14px 28px", borderRadius: 999, backgroundColor: THEME.amberBright, color: THEME.ink, fontFamily: FONT_SANS, fontSize: 38, fontWeight: 900 }}>↓ 點左下角看完整版</div>
      )}
    </AbsoluteFill>
  );
};

export const Bt7HdtShortVideo: React.FC = () => {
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
          <div style={{ display: "inline-flex", width: "fit-content", maxWidth: 1080 - SAFE.left - SAFE.right, padding: "16px 32px", borderRadius: 22, backgroundColor: "rgba(4,9,20,0.94)", border: "3px solid rgba(255,255,255,0.22)", color: "#FFFFFF", fontFamily: FONT_SANS, fontSize: 48, fontWeight: 900, lineHeight: 1.25, textAlign: "center" }}>{cue.text}</div>
        </div>
      )}
    </AbsoluteFill>
  );
};
