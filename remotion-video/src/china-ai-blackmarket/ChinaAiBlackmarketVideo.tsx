import React from "react";
import {
  AbsoluteFill,
  Audio,
  OffthreadVideo,
  Sequence,
  interpolate,
  spring,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import timelineData from "./timeline.json";
import { SubtitleBar, SubtitleItem, TopProgressRail } from "./components/SharedHud";
import { Scene1Hook } from "./scenes/Scene1Hook";
import { Scene2Intro } from "./scenes/Scene2Intro";
import { Scene3Act1 } from "./scenes/Scene3Act1";
import { Scene4Act2 } from "./scenes/Scene4Act2";
import { Scene5Climax } from "./scenes/Scene5Climax";
import { Scene6Conclusion } from "./scenes/Scene6Conclusion";
import { LAYOUT, THEME } from "./theme";

export const CHINA_BLACKMARKET_TOTAL_FRAMES = timelineData.totalFrames;

interface BeatWindow {
  startFrame: number;
  endFrame: number;
  localStart: number;
  localEnd: number;
  [key: string]: number;
}

interface SceneEntry {
  scene: string;
  section: string;
  chapterLabel: string;
  eyebrow: string;
  startFrame: number;
  endFrame: number;
  durationInFrames: number;
  beats: Record<string, BeatWindow>;
}

const SCENES = timelineData.scenes as unknown as SceneEntry[];
const SUBTITLES = timelineData.subtitles as SubtitleItem[];

function getScene(name: string): SceneEntry {
  const found = SCENES.find((s) => s.scene === name);
  if (!found) {
    throw new Error(`Missing scene in timeline.json: ${name}`);
  }
  return found;
}

export const ChinaAiBlackmarketVideo: React.FC<{ hasPresenterVideo?: boolean }> = ({
  hasPresenterVideo = true,
}) => {
  const frame = useCurrentFrame();
  const { durationInFrames, fps } = useVideoConfig();

  const sHook = getScene("hook");
  const sIntro = getScene("intro");
  const sAct1 = getScene("act1");
  const sAct2 = getScene("act2");
  const sClimax = getScene("climax");
  const sConcl = getScene("conclusion");

  const masterOpacity = interpolate(
    frame,
    [0, 8, Math.max(20, durationInFrames - 24), durationInFrames],
    [0, 1, 1, 0],
    { extrapolateLeft: "clamp", extrapolateRight: "clamp" }
  );

  // Presenter Intro (colllege_girl) synced strictly to hook_1, fullscreen 0..145f then morphing to PiP
  const hook1Start = sHook.beats.hook_1?.startFrame ?? 8;
  const hook1End = sHook.beats.hook_1?.endFrame ?? 562;
  const presenterWindowEnd = hook1End + 10;
  const shrinkStart = 145;

  const showPresenter = hasPresenterVideo && frame < presenterWindowEnd;
  const shrinkProgress = spring({
    frame: Math.max(0, frame - shrinkStart),
    fps,
    config: { damping: 20, stiffness: 110, mass: 0.9 },
  });

  const pipW = 430;
  const pipH = 242;
  const pipLeft = LAYOUT.width - pipW - LAYOUT.padX;
  const pipTop = LAYOUT.height - pipH - 148;

  const avW = interpolate(shrinkProgress, [0, 1], [LAYOUT.width, pipW]);
  const avH = interpolate(shrinkProgress, [0, 1], [LAYOUT.height, pipH]);
  const avLeft = interpolate(shrinkProgress, [0, 1], [0, pipLeft]);
  const avTop = interpolate(shrinkProgress, [0, 1], [0, pipTop]);
  const avRadius = interpolate(shrinkProgress, [0, 1], [0, 18]);
  const avBorder = interpolate(shrinkProgress, [0, 1], [0, 4]);
  const avOpacity = interpolate(
    frame,
    [0, 6, Math.max(12, presenterWindowEnd - 12), presenterWindowEnd],
    [0, 1, 1, 0],
    { extrapolateLeft: "clamp", extrapolateRight: "clamp" }
  );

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

      <AbsoluteFill style={{ opacity: masterOpacity }}>
        <Sequence from={sHook.startFrame} durationInFrames={sHook.durationInFrames}>
          <Scene1Hook beats={sHook.beats} />
        </Sequence>
        <Sequence from={sIntro.startFrame} durationInFrames={sIntro.durationInFrames}>
          <Scene2Intro beats={sIntro.beats} />
        </Sequence>
        <Sequence from={sAct1.startFrame} durationInFrames={sAct1.durationInFrames}>
          <Scene3Act1 beats={sAct1.beats} />
        </Sequence>
        <Sequence from={sAct2.startFrame} durationInFrames={sAct2.durationInFrames}>
          <Scene4Act2 beats={sAct2.beats} />
        </Sequence>
        <Sequence from={sClimax.startFrame} durationInFrames={sClimax.durationInFrames}>
          <Scene5Climax beats={sClimax.beats} />
        </Sequence>
        <Sequence from={sConcl.startFrame} durationInFrames={sConcl.durationInFrames}>
          <Scene6Conclusion beats={sConcl.beats} />
        </Sequence>

        {/* Presenter Intro Overlay (colllege_girl, fullscreen -> PiP) */}
        {showPresenter && (
          <div
            style={{
              position: "absolute",
              left: avLeft,
              top: avTop,
              width: avW,
              height: avH,
              borderRadius: avRadius,
              overflow: "hidden",
              border: avBorder > 0.2 ? `${avBorder}px solid ${THEME.amber}` : "none",
              boxShadow: avBorder > 0.2 ? "0 20px 48px rgba(0,0,0,0.88)" : "none",
              opacity: avOpacity,
              zIndex: 42,
              backgroundColor: "#06090F",
            }}
          >
            <Sequence from={hook1Start} durationInFrames={Math.max(30, presenterWindowEnd - hook1Start + 10)} layout="none">
              <OffthreadVideo
                src={staticFile("china-ai-blackmarket/avatar/presenter_intro.mp4")}
                muted
                style={{ width: "100%", height: "100%", objectFit: "cover" }}
              />
            </Sequence>
          </div>
        )}

        <TopProgressRail progress={frame / Math.max(1, durationInFrames)} />
        <SubtitleBar subtitles={SUBTITLES} globalFrame={frame} />
      </AbsoluteFill>
    </AbsoluteFill>
  );
};
