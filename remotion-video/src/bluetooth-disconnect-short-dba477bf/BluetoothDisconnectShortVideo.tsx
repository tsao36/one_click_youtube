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
  Source3DFrame,
  SubtitleItem,
  TopHeaderAndProgress,
} from "./components/ShortsHud";
import { ASSET_PREFIX, FONT_DISPLAY, FONT_SANS, SAFE, THEME } from "./theme";

export const BT_DISCONNECT_SHORT_TOTAL_FRAMES = timelineData.totalFrames;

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

/* ── Scene 1: Pain Hook (錯怪耳機十年) ─────────────────────────────────────── */
const Scene1Hook: React.FC<{ duration: number; split: number }> = ({ duration, split }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const splitF = Math.round(duration * split);
  const slam = spring({ frame, fps, config: { damping: 12, stiffness: 230 } });
  const isPartB = frame >= splitF;
  const shake = !isPartB ? Math.sin(frame * 0.95) * Math.max(0, 1 - frame / 16) * 10 : 0;

  return (
    <AbsoluteFill>
      <LabGridBackground accent={isPartB ? THEME.gold : THEME.crimson} />
      {!isPartB ? (
        <div
          style={{
            position: "absolute",
            top: 225,
            left: SAFE.left,
            width: SAFE.contentWidth,
            display: "flex",
            flexDirection: "column",
            gap: 30,
            transform: `translateX(${shake}px) scale(${interpolate(slam, [0, 1], [1.14, 1])})`,
            opacity: interpolate(slam, [0, 0.3], [0, 1], { extrapolateRight: "clamp" }),
          }}
        >
          <div
            style={{
              alignSelf: "flex-start",
              padding: "12px 26px",
              borderRadius: 16,
              backgroundColor: THEME.crimson,
              fontFamily: FONT_SANS,
              fontSize: 40,
              fontWeight: 900,
              color: "#FFFFFF",
              boxShadow: "0 12px 32px rgba(239,68,68,0.65)",
            }}
          >
            8 千塊旗艦耳機照樣炸？
          </div>

          <div
            style={{
              fontFamily: FONT_DISPLAY,
              fontSize: 88,
              fontWeight: 900,
              color: THEME.gold,
              lineHeight: 1.12,
              textShadow: "0 8px 0 #030711, 0 20px 44px rgba(0,0,0,0.95)",
            }}
          >
            開會音質
            <br />
            秒變對講機！
          </div>

          <Source3DFrame
            src={`${ASSET_PREFIX}/stills/still_hook_clean.jpg`}
            accent={THEME.crimson}
            height={500}
            zoomFrom={1.0}
            zoomTo={1.07}
            duration={splitF}
            objectFit="cover"
            objectPosition="18% center"
          />
        </div>
      ) : (
        <Sequence from={splitF} durationInFrames={duration - splitF} layout="none">
          <div
            style={{
              position: "absolute",
              top: 270,
              left: SAFE.left,
              width: SAFE.contentWidth,
              display: "flex",
              flexDirection: "column",
              gap: 36,
            }}
          >
            <div
              style={{
                fontFamily: FONT_DISPLAY,
                fontSize: 90,
                fontWeight: 900,
                color: "#FFFFFF",
                lineHeight: 1.14,
                textShadow: "0 8px 0 #030711, 0 18px 40px rgba(0,0,0,0.95)",
              }}
            >
              錯怪耳機 <span style={{ color: THEME.gold }}>10 年</span>！
            </div>

            <KineticCard accent={THEME.emerald}>
              <div style={{ fontFamily: FONT_SANS, fontSize: 52, fontWeight: 900, color: THEME.emerald }}>
                ✓ 旗艦耳機多半沒壞
              </div>
            </KineticCard>

            <KineticCard accent={THEME.crimson}>
              <div style={{ fontFamily: FONT_SANS, fontSize: 52, fontWeight: 900, color: THEME.coral }}>
                ✕ 真兇藏在電腦跟手機
              </div>
            </KineticCard>
          </div>
        </Sequence>
      )}
    </AbsoluteFill>
  );
};

/* ── Scene 2: One Deep Proof (Windows A2DP -> HFP Forced Downgrade) ─────── */
const Scene2WindowsProof: React.FC<{ duration: number; split: number }> = ({ duration, split }) => {
  const frame = useCurrentFrame();
  const splitF = Math.round(duration * split);
  const isPartB = frame >= splitF;

  return (
    <AbsoluteFill>
      <LabGridBackground accent={isPartB ? THEME.orange : THEME.cyan} />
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
            display: "inline-flex",
            alignSelf: "flex-start",
            padding: "10px 24px",
            borderRadius: 14,
            backgroundColor: isPartB ? THEME.crimson : "rgba(56,189,248,0.22)",
            border: `3px solid ${isPartB ? THEME.crimson : THEME.cyan}`,
            fontFamily: FONT_SANS,
            fontSize: 38,
            fontWeight: 900,
            color: "#FFFFFF",
          }}
        >
          {isPartB ? "強制降級！直接踢下線" : "Windows 偷切換協定"}
        </div>

        <div
          style={{
            fontFamily: FONT_DISPLAY,
            fontSize: 78,
            fontWeight: 900,
            color: isPartB ? THEME.gold : "#FFFFFF",
            lineHeight: 1.12,
            textShadow: "0 6px 24px rgba(0,0,0,0.95)",
          }}
        >
          {isPartB ? "A2DP 砍成 HFP 對講機" : "一開 Teams 音質炸裂"}
        </div>

        <Source3DFrame
          src={`${ASSET_PREFIX}/stills/${isPartB ? "still_windows_hfp.jpg" : "still_windows_clean.jpg"}`}
          accent={isPartB ? THEME.orange : THEME.cyan}
          height={450}
          zoomFrom={1.0}
          zoomTo={1.03}
          duration={duration}
          objectFit="contain"
        />

        <div style={{ display: "flex", gap: 20 }}>
          <KineticCard
            accent={isPartB ? "rgba(148,163,184,0.35)" : THEME.emerald}
            style={{ flex: 1, opacity: isPartB ? 0.40 : 1, padding: "24px 26px" }}
          >
            <div style={{ fontFamily: FONT_SANS, fontSize: 44, fontWeight: 900, color: THEME.emerald }}>
              A2DP
            </div>
            <div style={{ fontFamily: FONT_SANS, fontSize: 36, fontWeight: 700, color: THEME.text, marginTop: 6 }}>
              高音質立體聲
            </div>
          </KineticCard>

          <KineticCard
            accent={isPartB ? THEME.crimson : "rgba(148,163,184,0.35)"}
            style={{ flex: 1, opacity: isPartB ? 1 : 0.40, padding: "24px 26px" }}
          >
            <div style={{ fontFamily: FONT_SANS, fontSize: 44, fontWeight: 900, color: THEME.coral }}>
              HFP
            </div>
            <div style={{ fontFamily: FONT_SANS, fontSize: 36, fontWeight: 700, color: THEME.text, marginTop: 6 }}>
              頻寬腰斬・易斷
            </div>
          </KineticCard>
        </div>
      </div>
    </AbsoluteFill>
  );
};

/* ── Scene 3: Unanswered Stakes (ZERO Spoiled Fixes!) ───────────────────── */
const Scene3HiddenTraps: React.FC<{ duration: number; split: number }> = ({ duration, split }) => {
  const frame = useCurrentFrame();
  const splitF = Math.round(duration * split);
  const isPartB = frame >= splitF;

  return (
    <AbsoluteFill>
      <LabGridBackground accent={isPartB ? THEME.gold : THEME.crimson} />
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
            fontFamily: FONT_DISPLAY,
            fontSize: 78,
            fontWeight: 900,
            color: isPartB ? THEME.gold : "#FFFFFF",
            lineHeight: 1.12,
            textShadow: "0 6px 24px rgba(0,0,0,0.95)",
          }}
        >
          {isPartB ? "系統預設偷開 3 個開關" : "筆電側邊暗藏訊號殺手！"}
        </div>

        {!isPartB ? (
          <>
            <Source3DFrame
              src={`${ASSET_PREFIX}/stills/still_chip_clean.jpg`}
              accent={THEME.crimson}
              height={470}
              zoomFrom={1.0}
              zoomTo={1.03}
              duration={splitF}
              objectFit="contain"
            />
            <div
              style={{
                padding: "22px 26px",
                borderRadius: 22,
                backgroundColor: "rgba(239,68,68,0.24)",
                border: `4px solid ${THEME.crimson}`,
                fontFamily: FONT_SANS,
                fontSize: 42,
                fontWeight: 900,
                color: THEME.gold,
                textAlign: "center",
                boxShadow: "0 14px 36px rgba(239,68,68,0.32)",
              }}
            >
              ❓ 每天都在插的某樣東西，竟直接蓋台！
            </div>
          </>
        ) : (
          <div style={{ display: "flex", flexDirection: "column", gap: 24, marginTop: 8 }}>
            {[
              { accent: THEME.crimson, color: THEME.coral, label: "🔒 隱藏開關 #1 · 99% 人預設都開著" },
              { accent: THEME.orange, color: THEME.gold, label: "🔒 隱藏開關 #2 · 電腦偷砍藍牙連線" },
              { accent: THEME.gold, color: "#FFFFFF", label: "🔒 隱藏開關 #3 · 手機一關螢幕就斷" },
            ].map((item) => (
              <KineticCard key={item.label} accent={item.accent} style={{ padding: "28px 30px" }}>
                <div style={{ fontFamily: FONT_SANS, fontSize: 44, fontWeight: 900, color: item.color }}>
                  {item.label}
                </div>
              </KineticCard>
            ))}
            <div
              style={{
                padding: "18px 26px",
                borderRadius: 20,
                backgroundColor: "rgba(52,211,153,0.16)",
                border: `3px solid ${THEME.emerald}`,
                fontFamily: FONT_SANS,
                fontSize: 42,
                fontWeight: 900,
                color: THEME.emeraldSoft,
                textAlign: "center",
              }}
            >
              不用換耳機，關掉立刻救回！
            </div>
          </div>
        )}
      </div>
    </AbsoluteFill>
  );
};

/* ── Scene 4: Tight ~3.5s Spoken Bridge CTA (Pointer Near Bottom-Left!) ─── */
const Scene4BridgeCta: React.FC<{ duration: number; split: number }> = ({ duration, split }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const splitF = Math.round(duration * split);
  const isPartB = frame >= splitF;
  const enter = spring({ frame, fps, config: { damping: 12, stiffness: 240 } });
  const ctaPulse = 1 + Math.sin(frame * 0.34) * 0.04;
  const arrowDiag = Math.sin(frame * 0.38) * 10;

  return (
    <AbsoluteFill>
      <LabGridBackground accent={THEME.gold} />

      {/* Upper high-contrast mystery prompt */}
      <div
        style={{
          position: "absolute",
          top: 230,
          left: SAFE.left,
          width: SAFE.contentWidth,
          display: "flex",
          flexDirection: "column",
          gap: 28,
          opacity: interpolate(enter, [0, 0.25], [0, 1], { extrapolateRight: "clamp" }),
        }}
      >
        <div
          style={{
            fontFamily: FONT_DISPLAY,
            fontSize: 88,
            fontWeight: 900,
            color: "#FFFFFF",
            lineHeight: 1.15,
            textShadow: "0 8px 0 #030711, 0 18px 40px rgba(0,0,0,0.95)",
          }}
        >
          {isPartB ? (
            <>
              <span style={{ color: THEME.gold }}>完整實測</span>
              <br />
              就在左下角！
            </>
          ) : (
            <>
              哪樣東西在蓋台？
              <br />
              <span style={{ color: THEME.gold }}>3 個開關</span> 藏在哪？
            </>
          )}
        </div>

        <KineticCard accent={THEME.gold} style={{ padding: "26px 30px" }}>
          <div style={{ fontFamily: FONT_SANS, fontSize: 44, fontWeight: 900, color: THEME.goldSoft, textAlign: "center" }}>
            不用換耳機・實測前後差超多
          </div>
        </KineticCard>
      </div>

      {/* Bottom-left Related Video pointer placed right above YouTube's overlay pill */}
      <div
        style={{
          position: "absolute",
          bottom: 315,
          left: SAFE.left,
          width: SAFE.contentWidth,
          display: "flex",
          flexDirection: "column",
          gap: 12,
          zIndex: 65,
        }}
      >
        <div
          style={{
            width: "100%",
            padding: "24px 26px",
            borderRadius: 26,
            background: "linear-gradient(90deg, #FFD000 0%, #FF7A00 100%)",
            border: "5px solid #FFFFFF",
            boxShadow: "0 18px 46px rgba(255, 208, 0, 0.62)",
            textAlign: "center",
            transform: `scale(${ctaPulse})`,
          }}
        >
          <div
            style={{
              fontFamily: FONT_SANS,
              fontSize: 44,
              fontWeight: 900,
              color: "#050A14",
              letterSpacing: "0.01em",
            }}
          >
            ↙ 點左下角「相關影片」看完整實測
          </div>
        </div>

        <div
          style={{
            alignSelf: "flex-start",
            paddingLeft: 8,
            fontFamily: FONT_SANS,
            fontSize: 54,
            fontWeight: 900,
            color: THEME.gold,
            transform: `translate(${-arrowDiag}px, ${arrowDiag}px)`,
            textShadow: "0 6px 18px rgba(0,0,0,0.95)",
          }}
        >
          ↙↙ 相關影片在這
        </div>
      </div>
    </AbsoluteFill>
  );
};

export const BluetoothDisconnectShortVideo: React.FC = () => {
  const frame = useCurrentFrame();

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

  const s1 = getScene("s01_hook");
  const s2 = getScene("s02_windows_proof");
  const s3 = getScene("s03_hidden_traps");
  const s4 = getScene("s04_bridge_cta");

  const activeScene = SCENES.find((s) => frame >= s.startFrame && frame < s.endFrame) ?? s4;
  const accentMap: Record<string, string> = {
    s01_hook: THEME.crimson,
    s02_windows_proof: THEME.orange,
    s03_hidden_traps: THEME.crimson,
    s04_bridge_cta: THEME.gold,
  };

  return (
    <AbsoluteFill style={{ backgroundColor: THEME.bg }}>
      <style>{fontCss}</style>

      {/* Pre-mixed -14 LUFS stereo master audio (single Audio track for Windows Remotion) */}
      <Audio src={staticFile(timelineData.masterAudio)} />

      <Sequence from={s1.startFrame} durationInFrames={s1.durationInFrames}>
        <Scene1Hook duration={s1.durationInFrames} split={s1.beatSplits[0]} />
      </Sequence>
      <Sequence from={s2.startFrame} durationInFrames={s2.durationInFrames}>
        <Scene2WindowsProof duration={s2.durationInFrames} split={s2.beatSplits[0]} />
      </Sequence>
      <Sequence from={s3.startFrame} durationInFrames={s3.durationInFrames}>
        <Scene3HiddenTraps duration={s3.durationInFrames} split={s3.beatSplits[0]} />
      </Sequence>
      <Sequence from={s4.startFrame} durationInFrames={s4.durationInFrames}>
        <Scene4BridgeCta duration={s4.durationInFrames} split={s4.beatSplits[0]} />
      </Sequence>

      <TopHeaderAndProgress
        sectionLabel={activeScene.section}
        accent={accentMap[activeScene.scene] ?? THEME.cyan}
        totalFrames={BT_DISCONNECT_SHORT_TOTAL_FRAMES}
      />

      <ShortsSubtitleBar
        subtitles={SUBTITLES}
        bottomOverride={activeScene.scene === "s04_bridge_cta" ? 560 : undefined}
      />
    </AbsoluteFill>
  );
};
