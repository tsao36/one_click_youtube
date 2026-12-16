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

export const TAIWAN_GNSS_TOTAL_FRAMES = timelineData.totalFrames;

interface BeatWindow {
  startFrame: number;
  endFrame: number;
  localStart: number;
  localEnd: number;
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

export const TaiwanGnssVideo: React.FC<{ hasPresenterVideo?: boolean }> = ({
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

  const activeScene =
    SCENES.find((s) => frame >= s.startFrame && frame < s.endFrame) ??
    SCENES[SCENES.length - 1];

  const masterOpacity = interpolate(
    frame,
    [0, 10, Math.max(20, durationInFrames - 24), durationInFrames],
    [0, 1, 1, 0],
    { extrapolateLeft: "clamp", extrapolateRight: "clamp" }
  );

  // Presenter Intro (college_gril_big) synced strictly to hook_1 (frames 10..529)
  const hook1Start = sHook.beats.hook_1?.startFrame ?? 10;
  const hook1End = sHook.beats.hook_1?.endFrame ?? 529;
  const presenterWindowEnd = hook1End + 12;
  const shrinkStart = 155; // ~5.17s fullscreen -> PiP morph

  const showPresenter = frame < presenterWindowEnd;
  const shrinkProgress = spring({
    frame: Math.max(0, frame - shrinkStart),
    fps,
    config: { damping: 20, stiffness: 110, mass: 0.9 },
  });

  const pipW = 410;
  const pipH = 232;
  const pipLeft = LAYOUT.width - pipW - LAYOUT.padX;
  const pipTop = LAYOUT.height - pipH - 148; // sits cleanly above subtitle strip

  const avW = interpolate(shrinkProgress, [0, 1], [LAYOUT.width, pipW]);
  const avH = interpolate(shrinkProgress, [0, 1], [LAYOUT.height, pipH]);
  const avLeft = interpolate(shrinkProgress, [0, 1], [0, pipLeft]);
  const avTop = interpolate(shrinkProgress, [0, 1], [0, pipTop]);
  const avRadius = interpolate(shrinkProgress, [0, 1], [0, 16]);
  const avBorder = interpolate(shrinkProgress, [0, 1], [0, 2.5]);
  const avOpacity = interpolate(
    frame,
    [0, 8, Math.max(12, presenterWindowEnd - 14), presenterWindowEnd],
    [0, 1, 1, 0],
    { extrapolateLeft: "clamp", extrapolateRight: "clamp" }
  );

  const fontCss = `
    @font-face {
      font-family: 'OpenHuninn';
      src: url('${staticFile("taiwan-gnss/fonts/jf-openhuninn-2.1.ttf")}') format('truetype');
    }
    @font-face {
      font-family: 'GenYoMin';
      src: url('${staticFile("taiwan-gnss/fonts/GenYoMin2TW-B.otf")}') format('opentype');
      font-weight: bold;
    }
    @font-face {
      font-family: 'NotoSerifTC';
      src: url('${staticFile("taiwan-gnss/fonts/NotoSerifTC-Regular.ttf")}') format('truetype');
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

        {/* Presenter Intro Overlay (college_gril_big, fullscreen -> PiP) */}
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
              border: `${avBorder}px solid ${THEME.crimson}`,
              boxShadow: shrinkProgress > 0.1 ? "0 18px 48px rgba(0,0,0,0.8)" : "none",
              backgroundColor: "#0A0E17",
              opacity: avOpacity,
              zIndex: 45,
            }}
          >
            {hasPresenterVideo ? (
              <>
                {frame < hook1Start && (
                  <Img
                    src={staticFile("taiwan-gnss/avatar/portrait.png")}
                    style={{ width: "100%", height: "100%", objectFit: "cover", objectPosition: "center 20%" }}
                  />
                )}
                <Sequence from={hook1Start} durationInFrames={Math.max(30, presenterWindowEnd - hook1Start)} layout="none">
                  <OffthreadVideo
                    src={staticFile("taiwan-gnss/avatar/presenter_intro.mp4")}
                    muted
                    style={{ width: "100%", height: "100%", objectFit: "cover", objectPosition: "center 20%" }}
                  />
                </Sequence>
              </>
            ) : (
              <Img
                src={staticFile("taiwan-gnss/avatar/portrait.png")}
                style={{ width: "100%", height: "100%", objectFit: "cover", objectPosition: "center 20%" }}
              />
            )}

            {/* Broadcast lower-third scrim during fullscreen phase */}
            {shrinkProgress < 0.6 && (
              <div
                style={{
                  position: "absolute",
                  left: 0,
                  right: 0,
                  bottom: 0,
                  height: 240,
                  background: "linear-gradient(to top, rgba(7,10,15,0.88) 0%, transparent 100%)",
                  opacity: 1 - shrinkProgress * 1.6,
                  pointerEvents: "none",
                }}
              />
            )}

            <div
              style={{
                position: "absolute",
                bottom: shrinkProgress < 0.5 ? 124 : 10,
                left: shrinkProgress < 0.5 ? LAYOUT.padX : 12,
                padding: shrinkProgress < 0.5 ? "10px 20px" : "4px 10px",
                borderRadius: 8,
                backgroundColor: "rgba(7, 10, 15, 0.86)",
                borderLeft: `4px solid ${THEME.crimson}`,
                display: "flex",
                alignItems: "center",
                gap: 10,
              }}
            >
              <span
                style={{
                  fontFamily: FONT_SANS,
                  fontSize: shrinkProgress < 0.5 ? 21 : 13,
                  fontWeight: 800,
                  color: THEME.textPrimary,
                }}
              >
                筱西
              </span>
              {shrinkProgress < 0.5 && (
                <span style={{ fontFamily: FONT_MONO, fontSize: 15, color: THEME.orange, fontWeight: 700 }}>
                  SPECIAL INVESTIGATION // 國安專題導覽
                </span>
              )}
            </div>
          </div>
        )}

        <TopProgressRail
          progress={frame / Math.max(1, durationInFrames)}
          chapterLabel={activeScene.chapterLabel}
        />
        <SubtitleBar subtitles={SUBTITLES} globalFrame={frame} />
      </AbsoluteFill>
    </AbsoluteFill>
  );
};
