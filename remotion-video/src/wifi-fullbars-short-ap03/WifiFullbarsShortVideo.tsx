import React from "react";
import { AbsoluteFill, Audio, Sequence, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import timelineData from "./timeline.json";
import { ASSET_PREFIX, FONT_DISPLAY, FONT_SANS, SAFE, THEME } from "./theme";

export const WIFI_FULLBARS_SHORT_TOTAL_FRAMES = timelineData.totalFrames;

interface SceneTiming { scene: string; sceneId: number; section: string; startFrame: number; durationInFrames: number; }
interface SubtitleCue { index: number; text: string; startFrame: number; endFrame: number; }
const SCENES = timelineData.scenes as unknown as SceneTiming[];
const SUBTITLES = timelineData.subtitles as unknown as SubtitleCue[];

const Diagram: React.FC<{ sceneId: number; p: number; accent: string }> = ({ sceneId, p, accent }) => {
  const pulse = (Math.sin(p * Math.PI * 6) + 1) * 0.5;
  const boxStyle: React.CSSProperties = {
    width: "100%", height: 560, borderRadius: 30, border: `5px solid ${accent}88`,
    background: "linear-gradient(160deg, #0B152A 0%, #050A16 100%)", padding: 36,
    display: "flex", flexDirection: "column", justifyContent: "space-between",
    boxShadow: "0 20px 52px rgba(0,0,0,0.65)", boxSizing: "border-box",
  };
  if (sceneId === 1) {
    return (
      <div style={boxStyle}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
          <div style={{ fontFamily: FONT_SANS, fontSize: 38, fontWeight: 900, color: THEME.emerald }}>滿格 -42 dBm</div>
          <div style={{ display: "inline-flex", width: "fit-content", padding: "8px 22px", borderRadius: 999, backgroundColor: THEME.crimson, color: "#FFFFFF", fontFamily: FONT_SANS, fontSize: 34, fontWeight: 900 }}>卡死</div>
        </div>
        <div style={{ display: "flex", alignItems: "flex-end", justifyContent: "space-around", height: 290 }}>
          <div style={{ display: "flex", alignItems: "flex-end", gap: 18, height: 220 }}>
            {[70, 115, 160, 210].map((h, i) => <div key={i} style={{ width: 46, height: h, borderRadius: 12, backgroundColor: THEME.emerald }} />)}
          </div>
          <div style={{ textAlign: "center" }}>
            <div style={{ fontFamily: FONT_DISPLAY, fontSize: 118, fontWeight: 900, color: THEME.crimson }}>{(0.6 + 0.6 * (1 - p)).toFixed(1)}</div>
            <div style={{ fontFamily: FONT_SANS, fontSize: 38, fontWeight: 900, color: "#FCA5A5" }}>Mbps</div>
          </div>
        </div>
        <div style={{ fontFamily: FONT_SANS, fontSize: 34, fontWeight: 900, color: THEME.amberBright, textAlign: "center" }}>格數只看電波強弱，不代表網速！</div>
      </div>
    );
  }
  if (sceneId === 2) {
    const active = Math.floor(p * 4) % 4;
    return (
      <div style={boxStyle}>
        <div style={{ fontFamily: FONT_SANS, fontSize: 38, fontWeight: 900, color: THEME.cyan }}>CSMA/CA：1 支麥克風輪流講</div>
        <div style={{ display: "flex", flexDirection: "column", gap: 22 }}>
          {["手機 A", "筆電 B", "平板 C", "手機 D"].map((nm, i) => (
            <div key={nm} style={{ display: "flex", alignItems: "center", gap: 20 }}>
              <div style={{ width: 145, fontFamily: FONT_SANS, fontSize: 36, fontWeight: 900, color: "#FFFFFF" }}>{nm}</div>
              <div style={{ flex: 1, height: 68, borderRadius: 16, backgroundColor: i === active ? THEME.emerald : THEME.amber, opacity: i === active ? 1 : 0.35, display: "flex", alignItems: "center", justifyContent: "center", fontFamily: FONT_SANS, fontSize: 32, fontWeight: 900, color: THEME.ink }}>
                {i === active ? "獨佔發射中" : "退避排隊等待"}
              </div>
            </div>
          ))}
        </div>
        <div style={{ fontFamily: FONT_SANS, fontSize: 32, fontWeight: 900, color: "#CBD5E1", textAlign: "center" }}>150 台裝置同時擠爆共享頻道</div>
      </div>
    );
  }
  if (sceneId === 3) {
    return (
      <div style={boxStyle}>
        <div style={{ fontFamily: FONT_SANS, fontSize: 38, fontWeight: 900, color: THEME.rose }}>隱藏節點：隔牆互聽不到 → 對撞</div>
        <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", height: 290 }}>
          <div style={{ width: 225, height: 225, borderRadius: 999, backgroundColor: "rgba(56,189,248,0.16)", border: `6px solid ${THEME.cyan}`, display: "flex", alignItems: "center", justifyContent: "center", fontFamily: FONT_SANS, fontSize: 40, fontWeight: 900, color: "#FFFFFF" }}>手機 A</div>
          <div style={{ width: 120 + pulse * 32, height: 120 + pulse * 32, borderRadius: 999, backgroundColor: THEME.crimson, boxShadow: "0 0 36px rgba(239,68,68,0.8)", display: "flex", alignItems: "center", justifyContent: "center", fontFamily: FONT_SANS, fontSize: 36, fontWeight: 900, color: "#FFFFFF" }}>撞車!</div>
          <div style={{ width: 225, height: 225, borderRadius: 999, backgroundColor: "rgba(52,211,153,0.16)", border: `6px solid ${THEME.emerald}`, display: "flex", alignItems: "center", justifyContent: "center", fontFamily: FONT_SANS, fontSize: 40, fontWeight: 900, color: "#FFFFFF" }}>手機 B</div>
        </div>
        <div style={{ fontFamily: FONT_SANS, fontSize: 34, fontWeight: 900, color: THEME.rose, textAlign: "center" }}>封包變亂碼 → 不斷重傳拖垮網速</div>
      </div>
    );
  }
  if (sceneId === 4) {
    return (
      <div style={boxStyle}>
        <div style={{ fontFamily: FONT_SANS, fontSize: 38, fontWeight: 900, color: THEME.amberBright }}>同 1 個封包搶走的空口時間</div>
        <div style={{ display: "flex", flexDirection: "column", gap: 38 }}>
          <div>
            <div style={{ fontFamily: FONT_SANS, fontSize: 34, fontWeight: 900, color: THEME.emerald, marginBottom: 14 }}>Wi-Fi 6 新手機：0.02 ms</div>
            <div style={{ width: "100%", height: 64, borderRadius: 14, backgroundColor: "rgba(255,255,255,0.08)", padding: 6, boxSizing: "border-box" }}>
              <div style={{ width: "4%", height: "100%", borderRadius: 10, backgroundColor: THEME.emerald }} />
            </div>
          </div>
          <div>
            <div style={{ fontFamily: FONT_SANS, fontSize: 34, fontWeight: 900, color: THEME.crimson, marginBottom: 14 }}>1 格老手機：2.00 ms（100 倍！）</div>
            <div style={{ width: "100%", height: 84, borderRadius: 16, backgroundColor: "rgba(239,68,68,0.16)", border: `4px solid ${THEME.crimson}`, padding: 6, boxSizing: "border-box" }}>
              <div style={{ width: `${Math.min(100, 62 + p * 38)}%`, height: "100%", borderRadius: 10, backgroundColor: THEME.crimson }} />
            </div>
          </div>
        </div>
        <div style={{ fontFamily: FONT_SANS, fontSize: 34, fontWeight: 900, color: THEME.amberBright, textAlign: "center" }}>1 台老手機卡住整排新手機！</div>
      </div>
    );
  }
  return (
    <div style={boxStyle}>
      <div style={{ fontFamily: FONT_SANS, fontSize: 38, fontWeight: 900, color: THEME.emerald, textAlign: "center" }}>OFDMA：一次並行載滿 4 人</div>
      <div style={{ display: "flex", flexDirection: "column", gap: 18 }}>
        {[
          { t: "用戶 1 資源單位 RU", c: THEME.cyan },
          { t: "用戶 2 資源單位 RU", c: THEME.emerald },
          { t: "用戶 3 資源單位 RU", c: THEME.amberBright },
          { t: "用戶 4 資源單位 RU", c: THEME.purple },
        ].map((r) => (
          <div key={r.t} style={{ height: 68, borderRadius: 16, backgroundColor: r.c, display: "flex", alignItems: "center", justifyContent: "center", fontFamily: FONT_SANS, fontSize: 34, fontWeight: 900, color: THEME.ink }}>{r.t}</div>
        ))}
      </div>
      <div style={{ fontFamily: FONT_SANS, fontSize: 34, fontWeight: 900, color: THEME.emerald, textAlign: "center" }}>完整版含 3 招當場自救法</div>
    </div>
  );
};

const SceneView: React.FC<{ scene: SceneTiming }> = ({ scene }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const pop = spring({ frame, fps, config: { damping: 14, stiffness: 150 } });
  const accent = [THEME.crimson, THEME.cyan, THEME.rose, THEME.amberBright, THEME.emerald][scene.sceneId - 1] || THEME.cyan;
  const copy = [
    { big: "滿格卻連圖都開不了", sub: "元兇根本不是網速慢", cards: ["滿格只代表訊號強度", "共享頻道早已被塞爆"] },
    { big: "150支手機搶1支麥", sub: "半雙工 CSMA/CA 死穴", cards: ["同時只能 1 台發射", "其餘全部退避苦等"] },
    { big: "隔牆對撞陷入死循環", sub: "隱藏節點問題", cards: ["兩邊聽不到對方訊號", "在路由器天線撞成亂碼"] },
    { big: "老手機霸佔100倍時間", sub: "Airtime 速率異常劫持", cards: ["同 1 封包拉長 100 倍", "所有新機陪它一起爬"] },
    { big: "OFDMA + 3招立刻自救", sub: "告別機場咖啡廳卡死", cards: ["點左下角看完整拆解", "一次搞懂底層物理"] },
  ][scene.sceneId - 1];
  const activeIdx = frame < scene.durationInFrames * 0.5 ? 0 : 1;

  return (
    <AbsoluteFill style={{ background: `radial-gradient(circle at 28% 18%, ${accent}26 0%, #070E20 55%, #040710 100%)` }}>
      <div style={{ position: "absolute", top: 0, left: 0, right: 0, height: 10, backgroundColor: "rgba(255,255,255,0.16)" }}>
        <div style={{ height: "100%", width: `${Math.min(100, ((scene.startFrame + frame) / WIFI_FULLBARS_SHORT_TOTAL_FRAMES) * 100)}%`, backgroundColor: accent }} />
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

export const WifiFullbarsShortVideo: React.FC = () => {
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
