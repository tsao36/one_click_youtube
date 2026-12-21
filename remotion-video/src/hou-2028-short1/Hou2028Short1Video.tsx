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

export const HOU_2028_SHORT1_TOTAL_FRAMES = timelineData.totalFrames;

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
            src="hou-2028/broll/broll_01_political_chessboard.png"
            startScale={1.04}
            endScale={1.15}
            panY={-16}
            brightness={0.60}
            contrast={1.22}
            durationFrames={splitF}
            tintOverlay="radial-gradient(ellipse 75% 58% at 50% 42%, rgba(239,68,68,0.22) 0%, rgba(7,11,18,0.72) 100%)"
          />
          <div
            style={{
              position: "absolute",
              top: 340,
              left: SAFE.left,
              width: SAFE.contentWidth,
              display: "flex",
              flexDirection: "column",
              gap: 22,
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
              鄭麗文 × 盧秀燕 × 蔣萬安
            </div>
            <div
              style={{
                fontFamily: FONT_DISPLAY,
                fontSize: 98,
                fontWeight: 900,
                color: THEME.gold,
                lineHeight: 1.08,
                textShadow: "0 8px 0 #070B12, 0 22px 46px rgba(0,0,0,0.96)",
              }}
            >
              名嘴全看錯了?!
            </div>
            <div
              style={{
                fontFamily: FONT_SANS,
                fontSize: 46,
                fontWeight: 900,
                color: "#FFFFFF",
                lineHeight: 1.24,
                textShadow: "0 4px 18px rgba(0,0,0,0.94)",
              }}
            >
              2028 藍營真正出線的人是誰？
            </div>
          </div>
        </>
      ) : (
        <Sequence from={splitF} durationInFrames={duration - splitF} layout="none">
          <FullBleedKenBurns
            src="hou-2028/broll/broll_03_new_taipei_corridor.png"
            startScale={1.04}
            endScale={1.14}
            panY={-16}
            brightness={0.64}
            contrast={1.18}
            durationFrames={duration - splitF}
            tintOverlay="radial-gradient(ellipse 72% 55% at 50% 44%, rgba(250,204,21,0.18) 0%, rgba(7,11,18,0.68) 100%)"
          />
          <div
            style={{
              position: "absolute",
              top: 400,
              left: SAFE.left,
              width: SAFE.contentWidth,
              zIndex: 25,
            }}
          >
            <KineticFocusCard accent={THEME.gold} bg="rgba(10, 14, 24, 0.92)">
              <div
                style={{
                  fontFamily: FONT_DISPLAY,
                  fontSize: 82,
                  fontWeight: 900,
                  color: THEME.gold,
                  lineHeight: 1.12,
                  marginBottom: 16,
                  textShadow: "0 6px 24px rgba(0,0,0,0.92)",
                }}
              >
                2028 真正黑馬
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
                低調到幾乎消失的侯友宜
              </div>
            </KineticFocusCard>
          </div>
        </Sequence>
      )}
    </AbsoluteFill>
  );
};

const Scene2ZhengDeadend: React.FC<{ duration: number }> = ({ duration }) => (
  <AbsoluteFill>
    <FullBleedKenBurns
      src="hou-2028/broll/broll_02_party_hq_tension.png"
      startScale={1.06}
      endScale={1.14}
      brightness={0.34}
      contrast={1.18}
      durationFrames={duration}
      tintOverlay="radial-gradient(ellipse 75% 60% at 50% 42%, rgba(239,68,68,0.18) 0%, rgba(7,11,18,0.82) 100%)"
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
        src="hou-2028-short1/clips/news_cts_zheng_lu.mp4"
        badgeText="華視新聞 CH52"
        accent={THEME.crimson}
        height={480}
      />
      <KineticFocusCard accent={THEME.crimson} delayFrames={4}>
        <div
          style={{
            fontFamily: FONT_DISPLAY,
            fontSize: 64,
            fontWeight: 900,
            color: THEME.gold,
            lineHeight: 1.15,
            marginBottom: 12,
          }}
        >
          鄭麗文必敗死局
        </div>
        <div
          style={{
            fontFamily: FONT_SANS,
            fontSize: 42,
            fontWeight: 900,
            color: "#FFFFFF",
            lineHeight: 1.26,
          }}
        >
          極端妥協路線・候選人紛紛切割
        </div>
      </KineticFocusCard>
    </div>
  </AbsoluteFill>
);

const Scene3LuChiang: React.FC<{ duration: number; split: number }> = ({ duration, split }) => {
  const frame = useCurrentFrame();
  const splitF = Math.round(duration * split);
  const isPartB = frame >= splitF;

  return (
    <AbsoluteFill>
      <FullBleedKenBurns
        src="hou-2028/broll/broll_04_taipei_campaign_aftermath.png"
        startScale={1.06}
        endScale={1.14}
        brightness={0.34}
        contrast={1.18}
        durationFrames={duration}
        tintOverlay="radial-gradient(ellipse 75% 60% at 50% 42%, rgba(249,115,22,0.16) 0%, rgba(7,11,18,0.82) 100%)"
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
            src="hou-2028-short1/clips/news_cna_taichung_flip.mp4"
            badgeText="中央社 CNA"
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
                lineHeight: 1.18,
                marginBottom: 10,
              }}
            >
              盧秀燕：失去台中本命區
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
              不敢跟黨機器硬碰硬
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
              src="hou-2028-short1/clips/news_tvbs_chiang_win.mp4"
              badgeText="TVBS 新聞"
              accent={THEME.cyan}
              height={480}
            />
            <KineticFocusCard accent={THEME.cyan} delayFrames={4}>
              <div
                style={{
                  fontFamily: FONT_DISPLAY,
                  fontSize: 56,
                  fontWeight: 900,
                  color: "#FFFFFF",
                  lineHeight: 1.18,
                  marginBottom: 10,
                }}
              >
                蔣萬安：承諾做好做滿
              </div>
              <div
                style={{
                  fontFamily: FONT_SANS,
                  fontSize: 44,
                  fontWeight: 900,
                  color: THEME.crimsonSoft,
                  lineHeight: 1.25,
                }}
              >
                2028 衝出去只是當砲灰
              </div>
            </KineticFocusCard>
          </div>
        </Sequence>
      )}
    </AbsoluteFill>
  );
};

const Scene4HouStrategy: React.FC<{ duration: number; split: number }> = ({ duration, split }) => {
  const frame = useCurrentFrame();
  const splitF = Math.round(duration * split);
  const isPartB = frame >= splitF;

  return (
    <AbsoluteFill>
      <FullBleedKenBurns
        src="hou-2028/broll/broll_03_new_taipei_corridor.png"
        startScale={1.06}
        endScale={1.14}
        brightness={0.34}
        contrast={1.18}
        durationFrames={duration}
        tintOverlay="radial-gradient(ellipse 75% 60% at 50% 42%, rgba(250,204,21,0.16) 0%, rgba(7,11,18,0.82) 100%)"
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
            src="hou-2028-short1/clips/news_ftv_hou_li.mp4"
            badgeText="民視新聞 FTV"
            accent={THEME.gold}
            height={480}
          />
          <KineticFocusCard accent={THEME.gold} delayFrames={4}>
            <div
              style={{
                fontFamily: FONT_DISPLAY,
                fontSize: 58,
                fontWeight: 900,
                color: THEME.gold,
                lineHeight: 1.18,
                marginBottom: 10,
              }}
            >
              新北順利交棒李四川
            </div>
            <div
              style={{
                fontFamily: FONT_SANS,
                fontSize: 40,
                fontWeight: 900,
                color: "#FFFFFF",
                lineHeight: 1.25,
              }}
            >
              無官職包袱・手握400萬最大票倉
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
              src="hou-2028-short1/clips/news_ftv_hou_speech.mp4"
              badgeText="民視新聞 FTV"
              accent={THEME.gold}
              height={480}
            />
            <KineticFocusCard accent={THEME.gold} delayFrames={4}>
              <div
                style={{
                  fontFamily: FONT_DISPLAY,
                  fontSize: 64,
                  fontWeight: 900,
                  color: "#FFFFFF",
                  lineHeight: 1.16,
                  marginBottom: 10,
                }}
              >
                徹底韜光養晦
              </div>
              <div
                style={{
                  fontFamily: FONT_SANS,
                  fontSize: 44,
                  fontWeight: 900,
                  color: THEME.gold,
                  lineHeight: 1.25,
                }}
              >
                靜待 2027 戰場清理完畢
              </div>
            </KineticFocusCard>
          </div>
        </Sequence>
      )}
    </AbsoluteFill>
  );
};

const Scene5Survivor: React.FC<{ duration: number }> = ({ duration }) => (
  <AbsoluteFill>
    <FullBleedKenBurns
      src="hou-2028/broll/broll_05_strait_deterrence.png"
      startScale={1.03}
      endScale={1.13}
      panY={-14}
      brightness={0.56}
      contrast={1.20}
      durationFrames={duration}
      tintOverlay="linear-gradient(180deg, rgba(7,11,18,0.50) 0%, rgba(7,11,18,0.28) 46%, rgba(7,11,18,0.88) 100%)"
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
            color: THEME.cyanSoft,
            marginBottom: 18,
          }}
        >
          2028 藍營共主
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
          屬於
          <span style={{ color: THEME.gold }}>「最後還沒倒下」</span>
          <br />
          的那個人
        </div>
        <div
          style={{
            display: "inline-flex",
            padding: "12px 24px",
            borderRadius: 14,
            backgroundColor: "rgba(34,211,238,0.18)",
            border: `2.5px solid ${THEME.cyan}`,
            fontFamily: FONT_SANS,
            fontSize: 40,
            fontWeight: 900,
            color: THEME.cyanSoft,
          }}
        >
          務實安全 × 親美路線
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
          src="hou-2028/broll/broll_06_taiwan_us_semiconductor.png"
          startScale={1.04}
          endScale={1.13}
          brightness={0.60}
          contrast={1.18}
          durationFrames={splitF}
          tintOverlay="radial-gradient(ellipse 72% 56% at 50% 42%, rgba(34,211,238,0.18) 0%, rgba(7,11,18,0.72) 100%)"
        />
        <div
          style={{
            position: "absolute",
            top: 370,
            left: SAFE.left,
            width: SAFE.contentWidth,
            zIndex: 25,
          }}
        >
          <KineticFocusCard accent={THEME.cyan} bg="rgba(7, 11, 18, 0.92)" style={{ padding: "30px 34px" }}>
            <div
              style={{
                fontFamily: FONT_DISPLAY,
                fontSize: 64,
                fontWeight: 900,
                color: THEME.gold,
                lineHeight: 1.16,
                marginBottom: 20,
              }}
            >
              牽動台灣三大命脈
            </div>
            <div
              style={{
                display: "flex",
                flexDirection: "column",
                gap: 14,
                fontFamily: FONT_SANS,
                fontSize: 44,
                fontWeight: 900,
                color: "#FFFFFF",
              }}
            >
              <div>▸ 台灣防衛與安全閥</div>
              <div>▸ 半導體供應鏈</div>
              <div>▸ 你的台股荷包</div>
            </div>
          </KineticFocusCard>
        </div>
      </AbsoluteFill>
    );
  }

  return (
    <Sequence from={splitF} durationInFrames={duration - splitF} layout="none">
      <FullBleedKenBurns
        src="hou-2028/broll/broll_01_political_chessboard.png"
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
          2028 總統大選
          <br />
          <span style={{ color: THEME.gold }}>完整政局深度推演</span>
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

export const Hou2028Short1Video: React.FC = () => {
  const frame = useCurrentFrame();
  const { durationInFrames } = useVideoConfig();

  const s1 = getScene("s1_hook");
  const s2 = getScene("s2_zheng_deadend");
  const s3 = getScene("s3_lu_chiang");
  const s4 = getScene("s4_hou_strategy");
  const s5 = getScene("s5_survivor");
  const s6 = getScene("s6_cta_teaser");

  const activeScene =
    SCENES.find((s) => frame >= s.startFrame && frame < s.endFrame) ?? SCENES[0];

  const accentForScene =
    activeScene.scene === "s2_zheng_deadend"
      ? THEME.crimson
      : activeScene.scene === "s3_lu_chiang"
      ? THEME.orange
      : activeScene.scene === "s5_survivor"
      ? THEME.cyan
      : THEME.gold;

  const fontCss = `
    @font-face {
      font-family: 'OpenHuninn';
      src: url('${staticFile("hou-2028/fonts/jf-openhuninn-2.1.ttf")}') format('truetype');
    }
    @font-face {
      font-family: 'GenYoMin';
      src: url('${staticFile("hou-2028/fonts/GenYoMin2TW-B.otf")}') format('opentype');
      font-weight: bold;
    }
    @font-face {
      font-family: 'NotoSerifTC';
      src: url('${staticFile("hou-2028/fonts/NotoSerifTC-Regular.ttf")}') format('truetype');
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
        <Scene2ZhengDeadend duration={s2.durationInFrames} />
      </Sequence>
      <Sequence from={s3.startFrame} durationInFrames={s3.durationInFrames}>
        <Scene3LuChiang duration={s3.durationInFrames} split={s3.beatSplits[0] ?? 0.5} />
      </Sequence>
      <Sequence from={s4.startFrame} durationInFrames={s4.durationInFrames}>
        <Scene4HouStrategy duration={s4.durationInFrames} split={s4.beatSplits[0] ?? 0.5} />
      </Sequence>
      <Sequence from={s5.startFrame} durationInFrames={s5.durationInFrames}>
        <Scene5Survivor duration={s5.durationInFrames} />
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
