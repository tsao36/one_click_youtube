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
  FullBleedKenBurns,
  KineticFocusCard,
  ShortsSubtitleBar,
  SubtitleItem,
  TopBadgeAndProgress,
} from "./components/ShortsHud";
import { FONT_DISPLAY, FONT_SANS, SAFE, THEME } from "./theme";

export const BUNUN_IKULUN_SHORT1_TOTAL_FRAMES = timelineData.totalFrames;

interface SceneTiming {
  scene: string;
  section: string;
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

const Scene1Hook: React.FC<{ duration: number; split: number }> = ({ duration, split }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const splitF = Math.round(duration * split);
  const slam = spring({ frame, fps, config: { damping: 14, stiffness: 220 } });
  const isReveal = frame >= splitF;

  return (
    <AbsoluteFill>
      <FullBleedKenBurns
        src="bunun-ikulun-short1/images/img_01_cavern_hook.png"
        startScale={isReveal ? 1.12 : 1.04}
        endScale={isReveal ? 1.24 : 1.12}
        panY={isReveal ? -26 : -8}
        brightness={isReveal ? 0.72 : 0.88}
        durationFrames={duration}
        tintOverlay={
          isReveal
            ? "radial-gradient(ellipse 70% 50% at 50% 45%, rgba(16,185,129,0.22) 0%, rgba(6,10,14,0.58) 100%)"
            : "radial-gradient(ellipse 65% 55% at 50% 42%, rgba(245,158,11,0.18) 0%, transparent 72%)"
        }
      />

      {!isReveal ? (
        <div
          style={{
            position: "absolute",
            top: 330,
            left: SAFE.left,
            width: SAFE.contentWidth,
            display: "flex",
            flexDirection: "column",
            gap: 16,
            transform: `scale(${interpolate(slam, [0, 1], [1.22, 1])})`,
            opacity: interpolate(slam, [0, 0.5], [0, 1], { extrapolateRight: "clamp" }),
            zIndex: 25,
          }}
        >
          <div
            style={{
              fontFamily: FONT_DISPLAY,
              fontSize: 100,
              fontWeight: 900,
              color: "#FFFFFF",
              lineHeight: 1.08,
              textShadow: "0 8px 0 #060A0E, 0 20px 44px rgba(0,0,0,0.95)",
            }}
          >
            台灣地底
          </div>
          <div
            style={{
              fontFamily: FONT_DISPLAY,
              fontSize: 104,
              fontWeight: 900,
              color: THEME.gold,
              lineHeight: 1.08,
              textShadow: "0 8px 0 #060A0E, 0 22px 46px rgba(0,0,0,0.95)",
            }}
          >
            神秘種族?!
          </div>
          <div
            style={{
              alignSelf: "flex-start",
              marginTop: 14,
              padding: "12px 26px",
              borderRadius: 14,
              backgroundColor: "rgba(239,68,68,0.92)",
              fontFamily: FONT_SANS,
              fontSize: 40,
              fontWeight: 900,
              color: "#FFFFFF",
              boxShadow: "0 10px 28px rgba(239,68,68,0.55)",
            }}
          >
            布農族 × 邵族 古老傳說
          </div>
        </div>
      ) : (
        <div
          style={{
            position: "absolute",
            top: 410,
            left: SAFE.left,
            width: SAFE.contentWidth,
            zIndex: 25,
          }}
        >
          <KineticFocusCard accent={THEME.jadeGlow} delayFrames={splitF}>
            <div
              style={{
                fontFamily: FONT_SANS,
                fontSize: 38,
                fontWeight: 900,
                color: THEME.jadeGlow,
                marginBottom: 12,
                letterSpacing: "0.04em",
              }}
            >
              布農族 × 邵族 共有的地底人
            </div>
            <div
              style={{
                fontFamily: FONT_DISPLAY,
                fontSize: 94,
                fontWeight: 900,
                color: THEME.gold,
                lineHeight: 1.1,
                textShadow: "0 6px 24px rgba(0,0,0,0.9)",
              }}
            >
              伊庫倫人
            </div>
          </KineticFocusCard>
        </div>
      )}
    </AbsoluteFill>
  );
};

const Scene2Biology: React.FC<{ duration: number; split: number }> = ({ duration, split }) => {
  const frame = useCurrentFrame();
  const splitF = Math.round(duration * split);
  const isSteam = frame >= splitF;

  return (
    <AbsoluteFill>
      {!isSteam ? (
        <>
          <FullBleedKenBurns
            src="bunun-ikulun-short1/images/img_02_ikulun_figure.png"
            startScale={1.03}
            endScale={1.13}
            panY={-16}
            brightness={0.92}
            durationFrames={splitF}
          />
          <div
            style={{
              position: "absolute",
              top: 300,
              left: SAFE.left,
              width: SAFE.contentWidth,
              display: "flex",
              flexDirection: "column",
              gap: 26,
              zIndex: 25,
            }}
          >
            <KineticFocusCard
              accent={THEME.jadeGlow}
              delayFrames={2}
              style={{ alignSelf: "flex-start", padding: "20px 36px" }}
            >
              <div
                style={{
                  fontFamily: FONT_DISPLAY,
                  fontSize: 66,
                  fontWeight: 900,
                  color: "#FFFFFF",
                  lineHeight: 1.12,
                }}
              >
                ✦ 皮膚白皙
              </div>
            </KineticFocusCard>
            <KineticFocusCard
              accent={THEME.gold}
              delayFrames={18}
              style={{ alignSelf: "flex-start", padding: "20px 36px" }}
            >
              <div
                style={{
                  fontFamily: FONT_DISPLAY,
                  fontSize: 66,
                  fontWeight: 900,
                  color: THEME.gold,
                  lineHeight: 1.12,
                }}
              >
                ✦ 長著尾巴
              </div>
            </KineticFocusCard>
          </div>
        </>
      ) : (
        <Sequence from={splitF} durationInFrames={duration - splitF} layout="none">
          <FullBleedKenBurns
            src="bunun-ikulun-short1/images/img_03_steam_aroma.png"
            startScale={1.02}
            endScale={1.14}
            panY={-22}
            brightness={0.90}
            durationFrames={duration - splitF}
          />
          <div
            style={{
              position: "absolute",
              top: 310,
              left: SAFE.left,
              width: SAFE.contentWidth,
              zIndex: 25,
            }}
          >
            <KineticFocusCard accent={THEME.amber}>
              <div
                style={{
                  fontFamily: FONT_DISPLAY,
                  fontSize: 74,
                  fontWeight: 900,
                  color: THEME.gold,
                  lineHeight: 1.14,
                  marginBottom: 14,
                }}
              >
                不吃實體食物
              </div>
              <div
                style={{
                  fontFamily: FONT_SANS,
                  fontSize: 46,
                  fontWeight: 900,
                  color: "#FFFFFF",
                  lineHeight: 1.25,
                }}
              >
                只吸飯菜蒸氣與香氣就能飽
              </div>
            </KineticFocusCard>
          </div>
        </Sequence>
      )}
    </AbsoluteFill>
  );
};

const Scene3Bond: React.FC<{ duration: number }> = ({ duration }) => (
  <AbsoluteFill>
    <FullBleedKenBurns
      src="bunun-ikulun-short1/images/img_04_sacred_seeds.png"
      startScale={1.02}
      endScale={1.11}
      panY={-14}
      brightness={0.92}
      saturation={1.14}
      durationFrames={duration}
      tintOverlay="radial-gradient(ellipse 75% 55% at 50% 50%, rgba(250,204,21,0.14) 0%, transparent 72%)"
    />
    <div
      style={{
        position: "absolute",
        top: 300,
        left: SAFE.left,
        width: SAFE.contentWidth,
        display: "flex",
        flexDirection: "column",
        gap: 20,
        zIndex: 25,
      }}
    >
      <KineticFocusCard accent={THEME.gold} delayFrames={4}>
        <div
          style={{
            fontFamily: FONT_DISPLAY,
            fontSize: 64,
            fontWeight: 900,
            color: "#FFFFFF",
            lineHeight: 1.15,
            marginBottom: 14,
          }}
        >
          人與地底族的互信
        </div>
        <div
          style={{
            display: "inline-flex",
            padding: "12px 26px",
            borderRadius: 14,
            backgroundColor: "rgba(250,204,21,0.22)",
            border: `3px solid ${THEME.gold}`,
            fontFamily: FONT_SANS,
            fontSize: 46,
            fontWeight: 900,
            color: THEME.gold,
          }}
        >
          贈送珍貴種子
        </div>
      </KineticFocusCard>
    </div>
  </AbsoluteFill>
);

const Scene4MysteryTurn: React.FC<{ duration: number; split: number }> = ({ duration, split }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const splitF = Math.round(duration * split);
  const isBreak = frame >= splitF;
  const pulse = 1 + 0.03 * Math.sin(frame * 0.25);
  const shockPop = spring({ frame, fps, config: { damping: 14, stiffness: 210 } });

  return (
    <AbsoluteFill>
      {!isBreak ? (
        <>
          <FullBleedKenBurns
            src="bunun-ikulun-short1/images/img_01_cavern_hook.png"
            startScale={1.15}
            endScale={1.25}
            brightness={0.34}
            contrast={1.25}
            durationFrames={splitF}
            tintOverlay="radial-gradient(ellipse 80% 60% at 50% 45%, rgba(239,68,68,0.28) 0%, rgba(6,10,14,0.82) 100%)"
          />
          <div
            style={{
              position: "absolute",
              top: 420,
              left: SAFE.left,
              width: SAFE.contentWidth,
              transform: `scale(${interpolate(shockPop, [0, 1], [1.18, 1]) * pulse})`,
              zIndex: 25,
            }}
          >
            <div
              style={{
                fontFamily: FONT_DISPLAY,
                fontSize: 100,
                fontWeight: 900,
                color: "#FFFFFF",
                lineHeight: 1.12,
                textShadow: "0 8px 0 #060A0E, 0 20px 44px rgba(0,0,0,0.95)",
              }}
            >
              為什麼
            </div>
            <div
              style={{
                fontFamily: FONT_DISPLAY,
                fontSize: 104,
                fontWeight: 900,
                color: THEME.crimson,
                lineHeight: 1.12,
                marginTop: 8,
                textShadow: "0 8px 0 #060A0E, 0 0 38px rgba(239,68,68,0.65)",
              }}
            >
              突然消失？
            </div>
          </div>
        </>
      ) : (
        <Sequence from={splitF} durationInFrames={duration - splitF} layout="none">
          <FullBleedKenBurns
            src="bunun-ikulun-short1/images/img_05_broken_trust.png"
            startScale={1.03}
            endScale={1.13}
            panX={-10}
            panY={-12}
            brightness={0.82}
            contrast={1.16}
            durationFrames={duration - splitF}
            tintOverlay="linear-gradient(180deg, rgba(239,68,68,0.16) 0%, rgba(6,10,14,0.35) 100%)"
          />
          <div
            style={{
              position: "absolute",
              top: 295,
              left: SAFE.left,
              width: SAFE.contentWidth,
              display: "flex",
              flexDirection: "column",
              gap: 20,
              zIndex: 25,
            }}
          >
            <KineticFocusCard
              accent={THEME.crimson}
              bg="rgba(18, 8, 10, 0.90)"
              delayFrames={6}
              style={{ padding: "20px 30px" }}
            >
              <div
                style={{
                  fontFamily: FONT_SANS,
                  fontSize: 50,
                  fontWeight: 900,
                  color: "#FFFFFF",
                  lineHeight: 1.2,
                }}
              >
                ① 魯莽闖入地底
              </div>
            </KineticFocusCard>
            <KineticFocusCard
              accent={THEME.crimson}
              bg="rgba(18, 8, 10, 0.90)"
              delayFrames={44}
              style={{ padding: "20px 30px" }}
            >
              <div
                style={{
                  fontFamily: FONT_SANS,
                  fontSize: 50,
                  fontWeight: 900,
                  color: THEME.crimsonSoft,
                  lineHeight: 1.2,
                }}
              >
                ② 錯誤方式餵食
              </div>
            </KineticFocusCard>
            <KineticFocusCard
              accent={THEME.gold}
              bg="rgba(127, 29, 29, 0.92)"
              delayFrames={84}
              style={{ alignSelf: "flex-start", padding: "16px 32px", marginTop: 6 }}
            >
              <div
                style={{
                  fontFamily: FONT_DISPLAY,
                  fontSize: 58,
                  fontWeight: 900,
                  color: THEME.gold,
                  lineHeight: 1.12,
                }}
              >
                信任徹底破裂
              </div>
            </KineticFocusCard>
          </div>
        </Sequence>
      )}
    </AbsoluteFill>
  );
};

const Scene5Sealed: React.FC<{ duration: number }> = ({ duration }) => {
  const frame = useCurrentFrame();
  const slamY = interpolate(frame, [0, 14], [-34, 0], { extrapolateRight: "clamp" });

  return (
    <AbsoluteFill>
      <FullBleedKenBurns
        src="bunun-ikulun-short1/images/img_06_sealed_entrance.png"
        startScale={1.08}
        endScale={1.02}
        panY={18}
        brightness={0.82}
        contrast={1.18}
        durationFrames={duration}
        tintOverlay="linear-gradient(180deg, rgba(6,10,14,0.45) 0%, rgba(6,10,14,0.20) 50%, rgba(6,10,14,0.82) 100%)"
      />
      <div
        style={{
          position: "absolute",
          top: 370,
          left: SAFE.left,
          width: SAFE.contentWidth,
          transform: `translateY(${slamY}px)`,
          zIndex: 25,
        }}
      >
        <KineticFocusCard accent={THEME.crimson} bg="rgba(10, 12, 16, 0.92)">
          <div
            style={{
              fontFamily: FONT_DISPLAY,
              fontSize: 88,
              fontWeight: 900,
              color: "#FFFFFF",
              lineHeight: 1.12,
              textShadow: "0 6px 24px rgba(0,0,0,0.95)",
              marginBottom: 14,
            }}
          >
            入口永遠封死
          </div>
          <div
            style={{
              fontFamily: FONT_SANS,
              fontSize: 48,
              fontWeight: 900,
              color: THEME.crimsonSoft,
              lineHeight: 1.2,
            }}
          >
            從此人間蒸發
          </div>
        </KineticFocusCard>
      </div>
    </AbsoluteFill>
  );
};

const Scene6CtaTeaser: React.FC<{ duration: number; splits: number[] }> = ({
  duration,
  splits,
}) => {
  const frame = useCurrentFrame();
  const s1 = Math.round(duration * (splits[0] ?? 0.36));
  const s2 = Math.round(duration * (splits[1] ?? 0.70));
  const bounce = Math.sin(frame * 0.22) * 10;

  if (frame < s1) {
    return (
      <AbsoluteFill>
        <FullBleedKenBurns
          src="bunun-ikulun-short1/images/img_07_marching_firewood.png"
          startScale={1.03}
          endScale={1.12}
          panY={-16}
          brightness={0.92}
          durationFrames={s1}
        />
        <div style={{ position: "absolute", top: 310, left: SAFE.left, width: SAFE.contentWidth, zIndex: 25 }}>
          <KineticFocusCard accent={THEME.gold}>
            <div style={{ fontFamily: FONT_SANS, fontSize: 38, fontWeight: 900, color: THEME.gold, marginBottom: 10 }}>
              布農族超狂傳說 ①
            </div>
            <div style={{ fontFamily: FONT_DISPLAY, fontSize: 60, fontWeight: 900, color: "#FFFFFF", lineHeight: 1.2 }}>
              會自己排隊回家的薪柴
            </div>
          </KineticFocusCard>
        </div>
      </AbsoluteFill>
    );
  }

  if (frame < s2) {
    return (
      <Sequence from={s1} durationInFrames={s2 - s1} layout="none">
        <FullBleedKenBurns
          src="bunun-ikulun-short1/images/img_08_red_beak_bird.png"
          startScale={1.02}
          endScale={1.12}
          panX={12}
          panY={-14}
          brightness={0.92}
          durationFrames={s2 - s1}
        />
        <div style={{ position: "absolute", top: 310, left: SAFE.left, width: SAFE.contentWidth, zIndex: 25 }}>
          <KineticFocusCard accent={THEME.crimson}>
            <div style={{ fontFamily: FONT_SANS, fontSize: 38, fontWeight: 900, color: THEME.crimsonSoft, marginBottom: 10 }}>
              布農族超狂傳說 ②
            </div>
            <div style={{ fontFamily: FONT_DISPLAY, fontSize: 60, fontWeight: 900, color: "#FFFFFF", lineHeight: 1.2 }}>
              取火燙紅嘴腳的靈鳥
            </div>
          </KineticFocusCard>
        </div>
      </Sequence>
    );
  }

  return (
    <Sequence from={s2} durationInFrames={duration - s2} layout="none">
      <FullBleedKenBurns
        src="bunun-ikulun-short1/images/img_01_cavern_hook.png"
        startScale={1.08}
        endScale={1.14}
        brightness={0.42}
        durationFrames={duration - s2}
        tintOverlay="radial-gradient(ellipse 75% 55% at 50% 45%, rgba(250,204,21,0.18) 0%, rgba(6,10,14,0.78) 100%)"
      />
      <div
        style={{
          position: "absolute",
          top: 380,
          left: SAFE.left,
          width: SAFE.contentWidth,
          display: "flex",
          flexDirection: "column",
          alignItems: "center",
          gap: 28,
          zIndex: 25,
        }}
      >
        <div
          style={{
            fontFamily: FONT_DISPLAY,
            fontSize: 78,
            fontWeight: 900,
            color: "#FFFFFF",
            textAlign: "center",
            lineHeight: 1.16,
            textShadow: "0 8px 0 #060A0E, 0 20px 44px rgba(0,0,0,0.95)",
          }}
        >
          完整布農族
          <br />
          <span style={{ color: THEME.gold }}>神秘傳說解析</span>
        </div>

        <div
          style={{
            transform: `translateY(${bounce}px)`,
            padding: "24px 40px",
            borderRadius: 999,
            background: `linear-gradient(135deg, ${THEME.gold} 0%, ${THEME.amber} 100%)`,
            boxShadow: "0 16px 40px rgba(245,158,11,0.55)",
            fontFamily: FONT_SANS,
            fontSize: 48,
            fontWeight: 900,
            color: "#060A0E",
            whiteSpace: "nowrap",
          }}
        >
          👇 點擊下方連結觀看
        </div>
      </div>
    </Sequence>
  );
};

export const BununIkulunShort1Video: React.FC = () => {
  const frame = useCurrentFrame();
  const { durationInFrames } = useVideoConfig();

  const s1 = getScene("s1_hook");
  const s2 = getScene("s2_biology");
  const s3 = getScene("s3_bond");
  const s4 = getScene("s4_mystery_turn");
  const s5 = getScene("s5_sealed");
  const s6 = getScene("s6_cta_teaser");

  const activeScene =
    SCENES.find((s) => frame >= s.startFrame && frame < s.endFrame) ?? SCENES[0];

  const accentForScene =
    activeScene.scene === "s4_mystery_turn" || activeScene.scene === "s5_sealed"
      ? THEME.crimson
      : activeScene.scene === "s1_hook" || activeScene.scene === "s2_biology"
      ? THEME.jadeGlow
      : THEME.gold;

  const fontCss = `
    @font-face {
      font-family: 'OpenHuninn';
      src: url('${staticFile("bunun-ikulun-short1/fonts/jf-openhuninn-2.1.ttf")}') format('truetype');
    }
    @font-face {
      font-family: 'GenYoMin';
      src: url('${staticFile("bunun-ikulun-short1/fonts/GenYoMin2TW-B.otf")}') format('opentype');
      font-weight: bold;
    }
    @font-face {
      font-family: 'NotoSerifTC';
      src: url('${staticFile("bunun-ikulun-short1/fonts/NotoSerifTC-Regular.ttf")}') format('truetype');
    }
  `;

  return (
    <AbsoluteFill style={{ backgroundColor: THEME.bg }}>
      <style>{fontCss}</style>

      {/* Single pre-mixed stereo master audio track (Windows Remotion safe) */}
      <Audio src={staticFile(timelineData.masterAudioSrc)} volume={1.0} />

      <Sequence from={s1.startFrame} durationInFrames={s1.durationInFrames}>
        <Scene1Hook duration={s1.durationInFrames} split={s1.beatSplits[0] ?? 0.42} />
      </Sequence>
      <Sequence from={s2.startFrame} durationInFrames={s2.durationInFrames}>
        <Scene2Biology duration={s2.durationInFrames} split={s2.beatSplits[0] ?? 0.44} />
      </Sequence>
      <Sequence from={s3.startFrame} durationInFrames={s3.durationInFrames}>
        <Scene3Bond duration={s3.durationInFrames} />
      </Sequence>
      <Sequence from={s4.startFrame} durationInFrames={s4.durationInFrames}>
        <Scene4MysteryTurn duration={s4.durationInFrames} split={s4.beatSplits[0] ?? 0.28} />
      </Sequence>
      <Sequence from={s5.startFrame} durationInFrames={s5.durationInFrames}>
        <Scene5Sealed duration={s5.durationInFrames} />
      </Sequence>
      <Sequence from={s6.startFrame} durationInFrames={s6.durationInFrames}>
        <Scene6CtaTeaser duration={s6.durationInFrames} splits={s6.beatSplits} />
      </Sequence>

      <TopBadgeAndProgress
        progress={frame / Math.max(1, durationInFrames)}
        eyebrow={activeScene.section}
        accent={accentForScene}
      />

      <ShortsSubtitleBar subtitles={SUBTITLES} globalFrame={frame} />
    </AbsoluteFill>
  );
};
