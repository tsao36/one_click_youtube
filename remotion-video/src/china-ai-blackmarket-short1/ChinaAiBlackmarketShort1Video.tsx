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
  EditorialVideoMonitor,
  FullBleedKenBurns,
  KineticFocusCard,
  ShortsSubtitleBar,
  SubtitleItem,
  TopBadgeAndProgress,
} from "./components/ShortsHud";
import { FONT_DISPLAY, FONT_SANS, SAFE, THEME } from "./theme";

export const CHINA_AI_SHORT1_TOTAL_FRAMES = timelineData.totalFrames;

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
  const isPartB = frame >= splitF;

  return (
    <AbsoluteFill>
      {!isPartB ? (
        <>
          <FullBleedKenBurns
            src="china-ai-blackmarket/broll/broll_02_sea_datacenter.png"
            startScale={1.04}
            endScale={1.15}
            panY={-16}
            brightness={0.62}
            contrast={1.22}
            durationFrames={splitF}
            tintOverlay="radial-gradient(ellipse 75% 58% at 50% 42%, rgba(239,68,68,0.24) 0%, rgba(7,11,18,0.72) 100%)"
          />
          <div
            style={{
              position: "absolute",
              top: 340,
              left: SAFE.left,
              width: SAFE.contentWidth,
              display: "flex",
              flexDirection: "column",
              gap: 20,
              transform: `scale(${interpolate(slam, [0, 1], [1.18, 1])})`,
              opacity: interpolate(slam, [0, 0.45], [0, 1], { extrapolateRight: "clamp" }),
              zIndex: 25,
            }}
          >
            <div
              style={{
                alignSelf: "flex-start",
                padding: "12px 26px",
                borderRadius: 14,
                backgroundColor: THEME.crimson,
                fontFamily: FONT_SANS,
                fontSize: 40,
                fontWeight: 900,
                color: "#FFFFFF",
                boxShadow: "0 12px 30px rgba(239,68,68,0.58)",
              }}
            >
              輝達 B300 黑市飆漲 6 倍
            </div>
            <div
              style={{
                fontFamily: FONT_DISPLAY,
                fontSize: 82,
                fontWeight: 900,
                color: "#FFFFFF",
                lineHeight: 1.08,
                textShadow: "0 8px 0 #070B12, 0 20px 44px rgba(0,0,0,0.96)",
              }}
            >
              50萬美元
            </div>
            <div
              style={{
                fontFamily: FONT_DISPLAY,
                fontSize: 100,
                fontWeight: 900,
                color: THEME.gold,
                lineHeight: 1.08,
                textShadow: "0 8px 0 #070B12, 0 22px 46px rgba(0,0,0,0.96)",
              }}
            >
              → 320萬美元
            </div>
          </div>
        </>
      ) : (
        <Sequence from={splitF} durationInFrames={duration - splitF} layout="none">
          <FullBleedKenBurns
            src="china-ai-blackmarket/broll/broll_01_singapore_chijmes.png"
            startScale={1.04}
            endScale={1.14}
            panY={-18}
            brightness={0.68}
            contrast={1.18}
            durationFrames={duration - splitF}
            tintOverlay="radial-gradient(ellipse 70% 55% at 50% 44%, rgba(250,204,21,0.18) 0%, rgba(7,11,18,0.68) 100%)"
          />
          <div
            style={{
              position: "absolute",
              top: 410,
              left: SAFE.left,
              width: SAFE.contentWidth,
              zIndex: 25,
            }}
          >
            <KineticFocusCard accent={THEME.crimson} bg="rgba(14, 10, 14, 0.92)">
              <div
                style={{
                  fontFamily: FONT_DISPLAY,
                  fontSize: 88,
                  fontWeight: 900,
                  color: THEME.gold,
                  lineHeight: 1.12,
                  marginBottom: 16,
                  textShadow: "0 6px 24px rgba(0,0,0,0.92)",
                }}
              >
                利潤堪比販毒
              </div>
              <div
                style={{
                  fontFamily: FONT_SANS,
                  fontSize: 44,
                  fontWeight: 900,
                  color: "#FFFFFF",
                  lineHeight: 1.25,
                }}
              >
                新加坡 AI 創辦人私下自嘲
              </div>
            </KineticFocusCard>
          </div>
        </Sequence>
      )}
    </AbsoluteFill>
  );
};

const Scene2Blockade: React.FC<{ duration: number; split: number }> = ({ duration, split }) => {
  const frame = useCurrentFrame();
  const splitF = Math.round(duration * split);
  const isPartB = frame >= splitF;

  return (
    <AbsoluteFill>
      <FullBleedKenBurns
        src="china-ai-blackmarket/broll/broll_02_sea_datacenter.png"
        startScale={1.06}
        endScale={1.14}
        brightness={0.34}
        contrast={1.15}
        durationFrames={duration}
        tintOverlay="radial-gradient(ellipse 75% 60% at 50% 42%, rgba(34,211,238,0.14) 0%, rgba(7,11,18,0.82) 100%)"
      />

      {!isPartB ? (
        <div
          style={{
            position: "absolute",
            top: 290,
            left: SAFE.left,
            width: SAFE.contentWidth,
            display: "flex",
            flexDirection: "column",
            gap: 30,
            zIndex: 25,
          }}
        >
          <EditorialVideoMonitor
            src="china-ai-blackmarket-short1/clips/news_seasia_clampdown.mp4"
            badgeText="東森新聞 CH51"
            accent={THEME.crimson}
            height={480}
          />
          <KineticFocusCard accent={THEME.crimson} delayFrames={4}>
            <div
              style={{
                fontFamily: FONT_DISPLAY,
                fontSize: 56,
                fontWeight: 900,
                color: THEME.gold,
                lineHeight: 1.18,
                marginBottom: 10,
              }}
            >
              美國封鎖升級
            </div>
            <div
              style={{
                fontFamily: FONT_SANS,
                fontSize: 44,
                fontWeight: 900,
                color: "#FFFFFF",
                lineHeight: 1.25,
              }}
            >
              東南亞租賃漏洞徹底封死
            </div>
          </KineticFocusCard>
        </div>
      ) : (
        <Sequence from={splitF} durationInFrames={duration - splitF} layout="none">
          <div
            style={{
              position: "absolute",
              top: 290,
              left: SAFE.left,
              width: SAFE.contentWidth,
              display: "flex",
              flexDirection: "column",
              gap: 30,
              zIndex: 25,
            }}
          >
            <EditorialVideoMonitor
              src="china-ai-blackmarket-short1/clips/news_tencent_overseas.mp4"
              badgeText="TVBS 新聞"
              accent={THEME.cyan}
              height={480}
            />
            <KineticFocusCard accent={THEME.cyan} delayFrames={4}>
              <div
                style={{
                  fontFamily: FONT_DISPLAY,
                  fontSize: 60,
                  fontWeight: 900,
                  color: "#FFFFFF",
                  lineHeight: 1.18,
                  marginBottom: 10,
                }}
              >
                全中國先進算力
              </div>
              <div
                style={{
                  fontFamily: FONT_DISPLAY,
                  fontSize: 72,
                  fontWeight: 900,
                  color: THEME.crimsonSoft,
                  lineHeight: 1.12,
                }}
              >
                瞬間大幅縮水
              </div>
            </KineticFocusCard>
          </div>
        </Sequence>
      )}
    </AbsoluteFill>
  );
};

const Scene3FourFlaws: React.FC<{ duration: number; splits: number[] }> = ({
  duration,
  splits,
}) => {
  const frame = useCurrentFrame();
  const s1 = Math.round(duration * (splits[0] ?? 0.35));
  const s2 = Math.round(duration * (splits[1] ?? 0.72));
  const isPartB = frame >= s2;

  return (
    <AbsoluteFill>
      {!isPartB ? (
        <>
          <FullBleedKenBurns
            src="china-ai-blackmarket/broll/broll_05_silicon_bottleneck.png"
            startScale={1.03}
            endScale={1.14}
            panY={-16}
            brightness={0.60}
            contrast={1.2}
            durationFrames={s2}
            tintOverlay="linear-gradient(180deg, rgba(7,11,18,0.52) 0%, rgba(7,11,18,0.34) 48%, rgba(7,11,18,0.84) 100%)"
          />
          <div
            style={{
              position: "absolute",
              top: 295,
              left: SAFE.left,
              width: SAFE.contentWidth,
              display: "flex",
              flexDirection: "column",
              gap: 24,
              zIndex: 25,
            }}
          >
            <div
              style={{
                fontFamily: FONT_DISPLAY,
                fontSize: 64,
                fontWeight: 900,
                color: THEME.gold,
                lineHeight: 1.12,
                textShadow: "0 6px 0 #070B12, 0 16px 34px rgba(0,0,0,0.95)",
                marginBottom: 8,
              }}
            >
              國產晶片四大硬傷
            </div>
            <KineticFocusCard accent={THEME.crimson} delayFrames={Math.max(0, s1 - 14)} style={{ padding: "20px 30px" }}>
              <div style={{ fontFamily: FONT_SANS, fontSize: 52, fontWeight: 900, color: "#FFFFFF" }}>
                ① 常出故障
              </div>
            </KineticFocusCard>
            <KineticFocusCard accent={THEME.orange} delayFrames={Math.max(0, s1 + 18)} style={{ padding: "20px 30px" }}>
              <div style={{ fontFamily: FONT_SANS, fontSize: 52, fontWeight: 900, color: THEME.orangeSoft }}>
                ② 軟體生態像惡夢
              </div>
            </KineticFocusCard>
            <KineticFocusCard accent={THEME.gold} delayFrames={Math.max(0, s1 + 48)} style={{ padding: "20px 30px" }}>
              <div style={{ fontFamily: FONT_SANS, fontSize: 52, fontWeight: 900, color: THEME.gold }}>
                ③ 好晶片產能不足
              </div>
            </KineticFocusCard>
          </div>
        </>
      ) : (
        <Sequence from={s2} durationInFrames={duration - s2} layout="none">
          <FullBleedKenBurns
            src="china-ai-blackmarket/broll/broll_03_cluster_engineer.png"
            startScale={1.04}
            endScale={1.14}
            panX={-12}
            brightness={0.62}
            contrast={1.18}
            durationFrames={duration - s2}
            tintOverlay="radial-gradient(ellipse 75% 58% at 50% 42%, rgba(239,68,68,0.24) 0%, rgba(7,11,18,0.74) 100%)"
          />
          <div
            style={{
              position: "absolute",
              top: 390,
              left: SAFE.left,
              width: SAFE.contentWidth,
              zIndex: 25,
            }}
          >
            <KineticFocusCard accent={THEME.crimson} bg="rgba(20, 10, 12, 0.94)">
              <div
                style={{
                  fontFamily: FONT_SANS,
                  fontSize: 40,
                  fontWeight: 900,
                  color: THEME.crimsonSoft,
                  marginBottom: 14,
                }}
              >
                最致命物理瓶頸
              </div>
              <div
                style={{
                  fontFamily: FONT_DISPLAY,
                  fontSize: 74,
                  fontWeight: 900,
                  color: THEME.gold,
                  lineHeight: 1.14,
                  marginBottom: 18,
                }}
              >
                ④ 10萬卡通訊鴻溝
              </div>
              <div
                style={{
                  fontFamily: FONT_SANS,
                  fontSize: 44,
                  fontWeight: 900,
                  color: "#FFFFFF",
                  lineHeight: 1.28,
                }}
              >
                10卡 ≠ 10萬卡・大規模叢集跑不動
              </div>
            </KineticFocusCard>
          </div>
        </Sequence>
      )}
    </AbsoluteFill>
  );
};

const Scene4Distillation: React.FC<{ duration: number }> = ({ duration }) => (
  <AbsoluteFill>
    <FullBleedKenBurns
      src="china-ai-blackmarket/broll/broll_04_washington_silicon_valley.png"
      startScale={1.04}
      endScale={1.12}
      brightness={0.34}
      contrast={1.18}
      durationFrames={duration}
      tintOverlay="radial-gradient(ellipse 75% 60% at 50% 44%, rgba(239,68,68,0.16) 0%, rgba(7,11,18,0.82) 100%)"
    />
    <div
      style={{
        position: "absolute",
        top: 290,
        left: SAFE.left,
        width: SAFE.contentWidth,
        display: "flex",
        flexDirection: "column",
        gap: 30,
        zIndex: 25,
      }}
    >
      <EditorialVideoMonitor
        src="china-ai-blackmarket-short1/clips/news_cnbc_distillation.mp4"
        badgeText="CNBC"
        accent={THEME.cyan}
        height={480}
      />
      <KineticFocusCard accent={THEME.crimson} delayFrames={6}>
        <div
          style={{
            fontFamily: FONT_DISPLAY,
            fontSize: 58,
            fontWeight: 900,
            color: THEME.gold,
            lineHeight: 1.18,
            marginBottom: 14,
          }}
        >
          硬體封鎖 × 模型蒸餾斷鏈
        </div>
        <div
          style={{
            display: "inline-flex",
            alignItems: "center",
            gap: 14,
            padding: "10px 22px",
            borderRadius: 12,
            backgroundColor: "rgba(34,211,238,0.16)",
            border: `2.5px solid ${THEME.cyan}`,
            fontFamily: FONT_SANS,
            fontSize: 40,
            fontWeight: 900,
            color: THEME.cyanSoft,
          }}
        >
          OpenAI・Anthropic 全面收緊
        </div>
      </KineticFocusCard>
    </div>
  </AbsoluteFill>
);

const Scene5CannonFodder: React.FC<{ duration: number }> = ({ duration }) => (
  <AbsoluteFill>
    <FullBleedKenBurns
      src="china-ai-blackmarket/broll/broll_06_singapore_coffee_dusk.png"
      startScale={1.03}
      endScale={1.13}
      panY={-14}
      brightness={0.58}
      contrast={1.18}
      durationFrames={duration}
      tintOverlay="linear-gradient(180deg, rgba(7,11,18,0.52) 0%, rgba(7,11,18,0.28) 46%, rgba(7,11,18,0.86) 100%)"
    />
    <div
      style={{
        position: "absolute",
        top: 350,
        left: SAFE.left,
        width: SAFE.contentWidth,
        zIndex: 25,
      }}
    >
      <KineticFocusCard accent={THEME.gold} bg="rgba(7, 11, 18, 0.92)" style={{ padding: "34px 36px" }}>
        <div
          style={{
            fontFamily: FONT_SANS,
            fontSize: 38,
            fontWeight: 900,
            color: THEME.crimsonSoft,
            marginBottom: 18,
          }}
        >
          算力基建創業者坦言
        </div>
        <div
          style={{
            fontFamily: FONT_DISPLAY,
            fontSize: 70,
            fontWeight: 900,
            color: "#FFFFFF",
            lineHeight: 1.24,
            marginBottom: 24,
            textShadow: "0 6px 24px rgba(0,0,0,0.95)",
          }}
        >
          「沒必要為了國產進步，
          <br />
          <span style={{ color: THEME.gold }}>去當炮灰」</span>
        </div>
        <div
          style={{
            display: "inline-flex",
            padding: "12px 24px",
            borderRadius: 14,
            backgroundColor: "rgba(239,68,68,0.20)",
            border: `2.5px solid ${THEME.crimson}`,
            fontFamily: FONT_SANS,
            fontSize: 40,
            fontWeight: 900,
            color: "#FFFFFF",
          }}
        >
          無政府補貼絕不碰國產晶片
        </div>
      </KineticFocusCard>
    </div>
  </AbsoluteFill>
);

const Scene6CtaTeaser: React.FC<{ duration: number; split: number }> = ({ duration, split }) => {
  const frame = useCurrentFrame();
  const splitF = Math.round(duration * split);
  const bounce = Math.sin(frame * 0.22) * 10;

  if (frame < splitF) {
    return (
      <AbsoluteFill>
        <FullBleedKenBurns
          src="china-ai-blackmarket/broll/broll_04_washington_silicon_valley.png"
          startScale={1.06}
          endScale={1.12}
          brightness={0.34}
          contrast={1.18}
          durationFrames={splitF}
        />
        <div
          style={{
            position: "absolute",
            top: 290,
            left: SAFE.left,
            width: SAFE.contentWidth,
            display: "flex",
            flexDirection: "column",
            gap: 30,
            zIndex: 25,
          }}
        >
          <EditorialVideoMonitor
            src="china-ai-blackmarket-short1/clips/news_deepseek_crash.mp4"
            badgeText="Bloomberg"
            accent={THEME.orange}
            height={480}
          />
          <KineticFocusCard accent={THEME.orange} delayFrames={4}>
            <div
              style={{
                fontFamily: FONT_DISPLAY,
                fontSize: 56,
                fontWeight: 900,
                color: THEME.gold,
                lineHeight: 1.2,
              }}
            >
              DeepSeek 困境 ×
              <br />
              <span style={{ color: "#FFFFFF" }}>中國 AI 夾縫求生</span>
            </div>
          </KineticFocusCard>
        </div>
      </AbsoluteFill>
    );
  }

  return (
    <Sequence from={splitF} durationInFrames={duration - splitF} layout="none">
      <FullBleedKenBurns
        src="china-ai-blackmarket/broll/broll_02_sea_datacenter.png"
        startScale={1.08}
        endScale={1.16}
        brightness={0.40}
        durationFrames={duration - splitF}
        tintOverlay="radial-gradient(ellipse 75% 58% at 50% 45%, rgba(250,204,21,0.18) 0%, rgba(7,11,18,0.82) 100%)"
      />
      <div
        style={{
          position: "absolute",
          top: 390,
          left: SAFE.left,
          width: SAFE.contentWidth,
          display: "flex",
          flexDirection: "column",
          alignItems: "center",
          gap: 30,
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
            lineHeight: 1.18,
            textShadow: "0 8px 0 #070B12, 0 20px 44px rgba(0,0,0,0.96)",
          }}
        >
          320萬美元算力黑市
          <br />
          <span style={{ color: THEME.gold }}>完整深度解析</span>
        </div>

        <div
          style={{
            transform: `translateY(${bounce}px)`,
            padding: "24px 40px",
            borderRadius: 999,
            background: `linear-gradient(135deg, ${THEME.gold} 0%, ${THEME.orange} 100%)`,
            boxShadow: "0 16px 40px rgba(249,115,22,0.58)",
            fontFamily: FONT_SANS,
            fontSize: 48,
            fontWeight: 900,
            color: "#070B12",
            whiteSpace: "nowrap",
          }}
        >
          👇 點擊下方連結觀看
        </div>
      </div>
    </Sequence>
  );
};

export const ChinaAiBlackmarketShort1Video: React.FC = () => {
  const frame = useCurrentFrame();
  const { durationInFrames } = useVideoConfig();

  const s1 = getScene("s1_hook");
  const s2 = getScene("s2_blockade");
  const s3 = getScene("s3_four_flaws");
  const s4 = getScene("s4_distillation");
  const s5 = getScene("s5_cannon_fodder");
  const s6 = getScene("s6_cta_teaser");

  const activeScene =
    SCENES.find((s) => frame >= s.startFrame && frame < s.endFrame) ?? SCENES[0];

  const accentForScene =
    activeScene.scene === "s1_hook" || activeScene.scene === "s3_four_flaws"
      ? THEME.crimson
      : activeScene.scene === "s2_blockade" || activeScene.scene === "s4_distillation"
      ? THEME.cyan
      : THEME.gold;

  const fontCss = `
    @font-face {
      font-family: 'OpenHuninn';
      src: url('${staticFile("china-ai-blackmarket/fonts/jf-openhuninn-2.1.ttf")}') format('truetype');
    }
    @font-face {
      font-family: 'GenYoMin';
      src: url('${staticFile("china-ai-blackmarket/fonts/GenYoMin2TW-B.otf")}') format('opentype');
      font-weight: bold;
    }
    @font-face {
      font-family: 'NotoSerifTC';
      src: url('${staticFile("china-ai-blackmarket/fonts/NotoSerifTC-Regular.ttf")}') format('truetype');
    }
  `;

  return (
    <AbsoluteFill style={{ backgroundColor: THEME.bg }}>
      <style>{fontCss}</style>

      {/* Single pre-mixed stereo master audio track (Windows Remotion safe) */}
      <Audio src={staticFile(timelineData.masterAudioSrc)} volume={1.0} />

      <Sequence from={s1.startFrame} durationInFrames={s1.durationInFrames}>
        <Scene1Hook duration={s1.durationInFrames} split={s1.beatSplits[0] ?? 0.5} />
      </Sequence>
      <Sequence from={s2.startFrame} durationInFrames={s2.durationInFrames}>
        <Scene2Blockade duration={s2.durationInFrames} split={s2.beatSplits[0] ?? 0.5} />
      </Sequence>
      <Sequence from={s3.startFrame} durationInFrames={s3.durationInFrames}>
        <Scene3FourFlaws duration={s3.durationInFrames} splits={s3.beatSplits} />
      </Sequence>
      <Sequence from={s4.startFrame} durationInFrames={s4.durationInFrames}>
        <Scene4Distillation duration={s4.durationInFrames} />
      </Sequence>
      <Sequence from={s5.startFrame} durationInFrames={s5.durationInFrames}>
        <Scene5CannonFodder duration={s5.durationInFrames} />
      </Sequence>
      <Sequence from={s6.startFrame} durationInFrames={s6.durationInFrames}>
        <Scene6CtaTeaser duration={s6.durationInFrames} split={s6.beatSplits[0] ?? 0.48} />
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
