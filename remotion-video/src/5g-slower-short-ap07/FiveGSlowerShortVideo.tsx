import React from "react";
import { AbsoluteFill, Audio, Sequence, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import timelineData from "./timeline.json";
import { ASSET_PREFIX, FONT_DISPLAY, FONT_SANS, SAFE, THEME } from "./theme";

export const FIVEG_SLOWER_SHORT_TOTAL_FRAMES = timelineData.totalFrames;

interface SceneTiming { scene: string; sceneId: number; section: string; startFrame: number; durationInFrames: number; }
interface SubtitleCue { index: number; text: string; startFrame: number; endFrame: number; }
const SCENES = timelineData.scenes as unknown as SceneTiming[];
const SUBTITLES = timelineData.subtitles as unknown as SubtitleCue[];

const FiveGDiagram: React.FC<{ sceneId: number; p: number; accent: string }> = ({ sceneId, p, accent }) => {
  const boxStyle: React.CSSProperties = {
    width: "100%", height: 560, borderRadius: 30, border: `5px solid ${accent}88`,
    background: "linear-gradient(160deg, #0B152A 0%, #050A16 100%)", padding: 34,
    display: "flex", flexDirection: "column", justifyContent: "space-between",
    boxShadow: "0 20px 52px rgba(0,0,0,0.65)", boxSizing: "border-box",
  };
  const spin = Math.round(p * 360);

  if (sceneId === 1) {
    return (
      <div style={boxStyle}>
        <div style={{ fontFamily: FONT_SANS, fontSize: 38, fontWeight: 900, color: "#FCA5A5", textAlign: "center" }}>右上角顯示 5G 滿格，卻輸給 4G？</div>
        <div style={{ display: "flex", gap: 24, height: 320, alignItems: "center" }}>
          <div style={{ flex: 1, height: "100%", borderRadius: 24, border: `4px solid ${THEME.crimson}`, backgroundColor: "rgba(239,68,68,0.14)", display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center", gap: 22 }}>
            <div style={{ fontFamily: FONT_DISPLAY, fontSize: 64, fontWeight: 900, color: THEME.crimson }}>5G 滿格</div>
            <div style={{ width: 74, height: 74, borderRadius: 999, border: "8px solid rgba(255,255,255,0.2)", borderTopColor: THEME.crimson, transform: `rotate(${spin * 2}deg)` }} />
            <div style={{ fontFamily: FONT_SANS, fontSize: 34, fontWeight: 900, color: "#FCA5A5" }}>網頁一直轉圈</div>
          </div>
          <div style={{ flex: 1, height: "100%", borderRadius: 24, border: `4px solid ${THEME.emerald}`, backgroundColor: "rgba(52,211,153,0.14)", display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center", gap: 22 }}>
            <div style={{ fontFamily: FONT_DISPLAY, fontSize: 64, fontWeight: 900, color: THEME.emerald }}>4G 切換</div>
            <div style={{ fontFamily: FONT_SANS, fontSize: 66, fontWeight: 900, color: THEME.emerald }}>✓</div>
            <div style={{ fontFamily: FONT_SANS, fontSize: 34, fontWeight: 900, color: THEME.emerald }}>反而瞬間秒開</div>
          </div>
        </div>
        <div style={{ fontFamily: FONT_SANS, fontSize: 32, fontWeight: 900, color: THEME.amberBright, textAlign: "center" }}>問題根本不是你的手機老化！</div>
      </div>
    );
  }
  if (sceneId === 2) {
    return (
      <div style={boxStyle}>
        <div style={{ fontFamily: FONT_SANS, fontSize: 38, fontWeight: 900, color: THEME.amberBright, textAlign: "center" }}>螢幕上的「5G 圖示」陷阱</div>
        <div style={{ display: "flex", flexDirection: "column", gap: 24 }}>
          <div style={{ padding: "28px", borderRadius: 22, border: `4px solid ${THEME.amberBright}`, backgroundColor: "rgba(255,210,63,0.12)", display: "flex", alignItems: "center", justifyContent: "space-between" }}>
            <div style={{ fontFamily: FONT_SANS, fontSize: 36, fontWeight: 900, color: "#FFFFFF" }}>連上 4G 錨點基地台</div>
            <div style={{ display: "inline-flex", width: "fit-content", padding: "8px 22px", borderRadius: 999, backgroundColor: THEME.amberBright, color: THEME.ink, fontFamily: FONT_SANS, fontSize: 32, fontWeight: 900 }}>就亮 5G！</div>
          </div>
          <div style={{ padding: "28px", borderRadius: 22, border: `4px solid ${THEME.crimson}`, backgroundColor: "rgba(239,68,68,0.14)", display: "flex", alignItems: "center", justifyContent: "space-between" }}>
            <div style={{ fontFamily: FONT_SANS, fontSize: 36, fontWeight: 900, color: "#FFFFFF" }}>高速 5G 頻段實際流量</div>
            <div style={{ display: "inline-flex", width: "fit-content", padding: "8px 22px", borderRadius: 999, backgroundColor: THEME.crimson, color: "#FFFFFF", fontFamily: FONT_SANS, fontSize: 32, fontWeight: 900 }}>可能沒接通</div>
          </div>
        </div>
        <div style={{ fontFamily: FONT_SANS, fontSize: 32, fontWeight: 900, color: "#CBD5E1", textAlign: "center" }}>滿格不代表正在跑高速公路</div>
      </div>
    );
  }
  if (sceneId === 3) {
    return (
      <div style={boxStyle}>
        <div style={{ fontFamily: FONT_SANS, fontSize: 38, fontWeight: 900, color: THEME.cyan, textAlign: "center" }}>NSA 非獨立組網：雙開搶調度</div>
        <div style={{ display: "flex", flexDirection: "column", gap: 24 }}>
          <div style={{ display: "flex", alignItems: "center", gap: 20, padding: "26px", borderRadius: 22, border: `4px solid ${THEME.amber}`, backgroundColor: "rgba(245,158,11,0.12)" }}>
            <div style={{ width: 92, height: 64, borderRadius: 14, backgroundColor: THEME.amber, color: THEME.ink, display: "flex", alignItems: "center", justifyContent: "center", fontFamily: FONT_SANS, fontSize: 36, fontWeight: 900, flexShrink: 0 }}>4G</div>
            <div style={{ fontFamily: FONT_SANS, fontSize: 34, fontWeight: 900, color: "#FFFFFF" }}>當指揮官：管控制與電話</div>
          </div>
          <div style={{ textAlign: "center", fontFamily: FONT_SANS, fontSize: 38, fontWeight: 900, color: THEME.cyan }}>＋ 同時疊加</div>
          <div style={{ display: "flex", alignItems: "center", gap: 20, padding: "26px", borderRadius: 22, border: `4px solid ${THEME.cyan}`, backgroundColor: "rgba(56,189,248,0.12)" }}>
            <div style={{ width: 92, height: 64, borderRadius: 14, backgroundColor: THEME.cyan, color: THEME.ink, display: "flex", alignItems: "center", justifyContent: "center", fontFamily: FONT_SANS, fontSize: 36, fontWeight: 900, flexShrink: 0 }}>5G</div>
            <div style={{ fontFamily: FONT_SANS, fontSize: 34, fontWeight: 900, color: "#FFFFFF" }}>傳資料：尖峰一擠調度塞車</div>
          </div>
        </div>
        <div style={{ fontFamily: FONT_SANS, fontSize: 32, fontWeight: 900, color: "#FCA5A5", textAlign: "center" }}>手機被迫同時扛兩套系統跑</div>
      </div>
    );
  }
  if (sceneId === 4) {
    return (
      <div style={boxStyle}>
        <div style={{ fontFamily: FONT_SANS, fontSize: 38, fontWeight: 900, color: THEME.rose, textAlign: "center" }}>一進室內：高頻穿牆大幅衰減</div>
        <div style={{ display: "flex", flexDirection: "column", gap: 26 }}>
          <div>
            <div style={{ display: "flex", justifyContent: "space-between", fontFamily: FONT_SANS, fontSize: 34, fontWeight: 900, color: THEME.emerald, marginBottom: 10 }}>
              <span>4G 低頻長波 (700–2600MHz)</span><span>穿牆穩</span>
            </div>
            <div style={{ width: "100%", height: 62, borderRadius: 14, backgroundColor: "rgba(52,211,153,0.14)", border: `3px solid ${THEME.emerald}`, padding: 5, boxSizing: "border-box" }}>
              <div style={{ width: "84%", height: "100%", borderRadius: 10, backgroundColor: THEME.emerald }} />
            </div>
          </div>
          <div>
            <div style={{ display: "flex", justifyContent: "space-between", fontFamily: FONT_SANS, fontSize: 34, fontWeight: 900, color: THEME.crimson, marginBottom: 10 }}>
              <span>5G 高頻短波 (3.5GHz)</span><span>掉超快</span>
            </div>
            <div style={{ width: "100%", height: 62, borderRadius: 14, backgroundColor: "rgba(239,68,68,0.14)", border: `3px solid ${THEME.crimson}`, padding: 5, boxSizing: "border-box" }}>
              <div style={{ width: `${Math.max(22, Math.round(52 - p * 26))}%`, height: "100%", borderRadius: 10, backgroundColor: THEME.crimson }} />
            </div>
          </div>
        </div>
        <div style={{ fontFamily: FONT_SANS, fontSize: 32, fontWeight: 900, color: THEME.amberBright, textAlign: "center" }}>來回切換找訊號 → 速度掉・電量噴</div>
      </div>
    );
  }
  return (
    <div style={boxStyle}>
      <div style={{ fontFamily: FONT_SANS, fontSize: 40, fontWeight: 900, color: THEME.emerald, textAlign: "center" }}>明天 3D 完整版一次拆解：</div>
      <div style={{ display: "flex", flexDirection: "column", gap: 22 }}>
        {["✓ NSA 錨點與假 5G 圖示真相", "✓ 基地台搶頻與 3.5GHz 穿牆", "✓ 何時手動切回 4G 最省電"].map((line) => (
          <div key={line} style={{ padding: "24px 28px", borderRadius: 20, backgroundColor: "rgba(52,211,153,0.12)", border: `4px solid ${THEME.emerald}`, fontFamily: FONT_SANS, fontSize: 36, fontWeight: 900, color: "#FFFFFF" }}>{line}</div>
        ))}
      </div>
      <div style={{ fontFamily: FONT_SANS, fontSize: 33, fontWeight: 900, color: THEME.amberBright, textAlign: "center" }}>先訂閱曹曹瞭事・明天準時開箱</div>
    </div>
  );
};

const SceneView: React.FC<{ scene: SceneTiming }> = ({ scene }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const pop = spring({ frame, fps, config: { damping: 14, stiffness: 150 } });
  const accent = [THEME.crimson, THEME.amberBright, THEME.cyan, THEME.rose, THEME.emerald][scene.sceneId - 1] || THEME.cyan;
  const copy = [
    { big: "5G 滿格卻比 4G 慢？", sub: "切回 4G 反而秒開真相", cards: ["這不是你手機老化", "電信商很少解釋的架構"] },
    { big: "滿格只是錨點訊號！", sub: "不代表連上高速 5G", cards: ["可能只抓住 4G 錨點站", "圖示提前亮起讓你誤會"] },
    { big: "手機同時扛兩張網路", sub: "NSA 非獨立組網真相", cards: ["4G 管控制、5G 傳資料", "尖峰擠爆調度更塞車"] },
    { big: "進室內穿牆瞬間掉速", sub: "反覆切換狂燒手機電量", cards: ["3.5GHz 衰減遠比 4G 快", "來回搜尋讓背蓋發燙"] },
    { big: "何時該切回 4G 自救？", sub: "明天 3D 完整版揭曉", cards: ["先看下方相關 Wi-Fi 解析", "訂閱不錯過明天 5G 大片"] },
  ][scene.sceneId - 1];
  const activeIdx = frame < scene.durationInFrames * 0.5 ? 0 : 1;

  return (
    <AbsoluteFill style={{ background: `radial-gradient(circle at 28% 18%, ${accent}26 0%, #070E20 55%, #040710 100%)` }}>
      <div style={{ position: "absolute", top: 0, left: 0, right: 0, height: 10, backgroundColor: "rgba(255,255,255,0.16)" }}>
        <div style={{ height: "100%", width: `${Math.min(100, ((scene.startFrame + frame) / FIVEG_SLOWER_SHORT_TOTAL_FRAMES) * 100)}%`, backgroundColor: accent }} />
      </div>
      <div style={{ position: "absolute", top: SAFE.top, left: SAFE.left, display: "inline-flex", width: "fit-content", padding: "10px 26px", borderRadius: 999, backgroundColor: THEME.surfaceDark, border: `4px solid ${accent}`, color: accent, fontFamily: FONT_SANS, fontSize: 34, fontWeight: 900 }}>{scene.section}</div>
      <div style={{ position: "absolute", top: 140, left: SAFE.left, right: SAFE.right, display: "flex", flexDirection: "column", gap: 26, transform: `translateY(${interpolate(pop, [0, 1], [28, 0])}px)`, opacity: interpolate(pop, [0, 1], [0.25, 1]) }}>
        <div style={{ fontFamily: FONT_DISPLAY, fontSize: 72, fontWeight: 900, color: "#FFFFFF", lineHeight: 1.12 }}>{copy.big}</div>
        <div style={{ display: "inline-flex", width: "fit-content", padding: "10px 26px", borderRadius: 16, backgroundColor: accent, color: THEME.ink, fontFamily: FONT_SANS, fontSize: 36, fontWeight: 900 }}>{copy.sub}</div>
        <FiveGDiagram sceneId={scene.sceneId} p={frame / Math.max(1, scene.durationInFrames)} accent={accent} />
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
        <div style={{ position: "absolute", left: SAFE.left, bottom: 350, display: "inline-flex", width: "fit-content", padding: "14px 28px", borderRadius: 999, backgroundColor: THEME.amberBright, color: THEME.ink, fontFamily: FONT_SANS, fontSize: 38, fontWeight: 900 }}>↓ 訂閱搶先看明天完整版</div>
      )}
    </AbsoluteFill>
  );
};

export const FiveGSlowerShortVideo: React.FC = () => {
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
