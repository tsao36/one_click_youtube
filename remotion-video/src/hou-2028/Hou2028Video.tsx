import React from "react";
import {
  AbsoluteFill,
  Audio,
  Img,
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
import { FONT_MONO, FONT_SANS, LAYOUT, THEME } from "./theme";

export const HOU_2028_TOTAL_FRAMES = timelineData.totalFrames;

interface BeatWindow {
  startFrame: number;
  endFrame: number;
  localStart: number;
  localEnd: number;
  houSplit?: number;
  collideSplit?: number;
  usSplit?: number;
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

export const Hou2028Video: React.FC<{ hasPresenterVideo?: boolean }> = ({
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
    [0, 8, Math.max(20, durationInFrames - 20), durationInFrames],
    [0, 1, 1, 0],
    { extrapolateLeft: "clamp", extrapolateRight: "clamp" }
  );

  // Presenter Intro (long_hair_wife / 思婕) synced strictly to hook_1
  const hook1Start = sHook.beats.hook_1?.startFrame ?? 8;
  const hook1End = sHook.beats.hook_1?.endFrame ?? 326;
  const presenterWindowEnd = hook1End + 10;
  const shrinkStart = 128; // ~4.27s fullscreen -> PiP morph

  const showPresenter = frame < presenterWindowEnd;
  const shrinkProgress = spring({
    frame: Math.max(0, frame - shrinkStart),
    fps,
    config: { damping: 20, stiffness: 115, mass: 0.9 },
  });

  const pipW = 432;
  const pipH = 244;
  const pipLeft = LAYOUT.width - pipW - LAYOUT.padX;
  const pipTop = LAYOUT.height - pipH - 160; // clears 60px subtitle bar cleanly

  const avW = interpolate(shrinkProgress, [0, 1], [LAYOUT.width, pipW]);
  const avH = interpolate(shrinkProgress, [0, 1], [LAYOUT.height, pipH]);
  const avLeft = interpolate(shrinkProgress, [0, 1], [0, pipLeft]);
  const avTop = interpolate(shrinkProgress, [0, 1], [0, pipTop]);
  const avRadius = interpolate(shrinkProgress, [0, 1], [0, 18]);
  const avBorder = interpolate(shrinkProgress, [0, 1], [0, 4]);
  const avOpacity = interpolate(
    frame,
    [0, 6, Math.max(10, presenterWindowEnd - 12), presenterWindowEnd],
    [0, 1, 1, 0],
    { extrapolateLeft: "clamp", extrapolateRight: "clamp" }
  );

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

        {/* Presenter Intro Overlay (long_hair_wife, fullscreen -> PiP) */}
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
              border: `${avBorder}px solid ${THEME.cyan}`,
              boxShadow: shrinkProgress > 0.1 ? "0 20px 52px rgba(0,0,0,0.85)" : "none",
              backgroundColor: "#0A0E17",
              opacity: avOpacity,
              zIndex: 45,
            }}
          >
            {hasPresenterVideo ? (
              <>
                {frame < hook1Start && (
                  <Img
                    src={staticFile("hou-2028/avatar/portrait.png")}
                    style={{ width: "100%", height: "100%", objectFit: "cover", objectPosition: "center 18%" }}
                  />
                )}
                <Sequence
                  from={hook1Start}
                  durationInFrames={Math.max(30, presenterWindowEnd - hook1Start)}
                  layout="none"
                >
                  <OffthreadVideo
                    src={staticFile("hou-2028/avatar/presenter_intro.mp4")}
                    muted
                    style={{ width: "100%", height: "100%", objectFit: "cover", objectPosition: "center 18%" }}
                  />
                </Sequence>
              </>
            ) : (
              <Img
                src={staticFile("hou-2028/avatar/portrait.png")}
                style={{ width: "100%", height: "100%", objectFit: "cover", objectPosition: "center 18%" }}
              />
            )}

            {shrinkProgress < 0.6 && (
              <div
                style={{
                  position: "absolute",
                  left: 0,
                  right: 0,
                  bottom: 0,
                  height: 260,
                  background: "linear-gradient(to top, rgba(7,11,18,0.92) 0%, transparent 100%)",
                  opacity: 1 - shrinkProgress * 1.6,
                  pointerEvents: "none",
                }}
              />
            )}

            {/* Mobile-First Presenter Nameplate (>= 34px during fullscreen) */}
            {shrinkProgress < 0.5 && (
              <div
                style={{
                  position: "absolute",
                  bottom: 156,
                  left: LAYOUT.padX,
                  padding: "12px 24px",
                  borderRadius: 12,
                  backgroundColor: "rgba(7, 11, 18, 0.90)",
                  borderLeft: `6px solid ${THEME.cyan}`,
                  display: "flex",
                  alignItems: "center",
                  gap: 16,
                }}
              >
                <span style={{ fontFamily: FONT_SANS, fontSize: 36, fontWeight: 900, color: THEME.textPrimary }}>
                  思婕
                </span>
                <span style={{ fontFamily: FONT_MONO, fontSize: 34, color: THEME.cyan, fontWeight: 800 }}>
                  2028 政局戰略推演
                </span>
              </div>
            )}
          </div>
        )}

        <TopProgressRail progress={frame / Math.max(1, durationInFrames)} />
        <SubtitleBar subtitles={SUBTITLES} globalFrame={frame} />
      </AbsoluteFill>
    </AbsoluteFill>
  );
};
