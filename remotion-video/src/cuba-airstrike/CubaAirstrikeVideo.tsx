import React from "react";
import {
  AbsoluteFill,
  Audio,
  Sequence,
  interpolate,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import timelineData from "./timeline.json";
import { SceneWindow, SubtitleBar, SubtitleItem, TopProgressRail } from "./components/SharedHud";
import { Scene1Hook, Scene2Intro } from "./scenes/Scene1HookIntro";
import { Scene2Act1TimingEstate } from "./scenes/Scene2Act1TimingEstate";
import { Scene3Act2DeterrenceOptics } from "./scenes/Scene3Act2DeterrenceOptics";
import { Scene4ClimaxGaesa } from "./scenes/Scene4ClimaxGaesa";
import { Scene5Conclusion } from "./scenes/Scene5Conclusion";
import { THEME } from "./theme";

export const CUBA_AIRSTRIKE_TOTAL_FRAMES = timelineData.totalFrames;

interface ActEntry {
  act: string;
  section: string;
  chapterLabel: string;
  eyebrow: string;
  startFrame: number;
  endFrame: number;
  durationInFrames: number;
  scenes: Record<string, SceneWindow>;
}

const ACTS = timelineData.acts as unknown as ActEntry[];
const SUBTITLES = timelineData.subtitles as SubtitleItem[];

function getAct(name: string): ActEntry {
  const found = ACTS.find((a) => a.act === name);
  if (!found) {
    throw new Error(`Missing act in timeline.json: ${name}`);
  }
  return found;
}

const ACT_ACCENTS: Record<string, string> = {
  hook: THEME.radar,
  intro: THEME.cyan,
  act1: THEME.amber,
  act2: THEME.radar,
  climax: THEME.red,
  conclusion: THEME.amberSoft,
};

export const CubaAirstrikeVideo: React.FC = () => {
  const frame = useCurrentFrame();
  const { durationInFrames } = useVideoConfig();

  const aHook = getAct("hook");
  const aIntro = getAct("intro");
  const aAct1 = getAct("act1");
  const aAct2 = getAct("act2");
  const aClimax = getAct("climax");
  const aConcl = getAct("conclusion");

  const activeAct =
    ACTS.find((a) => frame >= a.startFrame && frame < a.endFrame) ??
    ACTS[ACTS.length - 1];

  const masterOpacity = interpolate(
    frame,
    [0, 6, Math.max(12, durationInFrames - 18), durationInFrames],
    [0, 1, 1, 0],
    { extrapolateLeft: "clamp", extrapolateRight: "clamp" }
  );

  const fontCss = `
    @font-face {
      font-family: 'OpenHuninn';
      src: url('${staticFile("cuba-airstrike/fonts/jf-openhuninn-2.1.ttf")}') format('truetype');
    }
    @font-face {
      font-family: 'GenYoMin';
      src: url('${staticFile("cuba-airstrike/fonts/GenYoMin2TW-B.otf")}') format('opentype');
      font-weight: bold;
    }
    @font-face {
      font-family: 'NotoSerifTC';
      src: url('${staticFile("cuba-airstrike/fonts/NotoSerifTC-Regular.ttf")}') format('truetype');
    }
  `;

  return (
    <AbsoluteFill style={{ backgroundColor: THEME.bg }}>
      <style>{fontCss}</style>

      {/* Single pre-mixed stereo master audio track (Windows Remotion safe) */}
      <Audio src={staticFile(timelineData.masterAudioSrc)} volume={1.0} />

      <AbsoluteFill style={{ opacity: masterOpacity }}>
        <Sequence from={aHook.startFrame} durationInFrames={aHook.durationInFrames}>
          <Scene1Hook scenes={aHook.scenes} />
        </Sequence>
        <Sequence from={aIntro.startFrame} durationInFrames={aIntro.durationInFrames}>
          <Scene2Intro scenes={aIntro.scenes} />
        </Sequence>
        <Sequence from={aAct1.startFrame} durationInFrames={aAct1.durationInFrames}>
          <Scene2Act1TimingEstate scenes={aAct1.scenes} />
        </Sequence>
        <Sequence from={aAct2.startFrame} durationInFrames={aAct2.durationInFrames}>
          <Scene3Act2DeterrenceOptics scenes={aAct2.scenes} />
        </Sequence>
        <Sequence from={aClimax.startFrame} durationInFrames={aClimax.durationInFrames}>
          <Scene4ClimaxGaesa scenes={aClimax.scenes} />
        </Sequence>
        <Sequence from={aConcl.startFrame} durationInFrames={aConcl.durationInFrames}>
          <Scene5Conclusion scenes={aConcl.scenes} />
        </Sequence>

        <TopProgressRail
          chapterLabel={activeAct.chapterLabel}
          accent={ACT_ACCENTS[activeAct.act] ?? THEME.radar}
          progress={frame / Math.max(1, durationInFrames)}
        />

        <SubtitleBar subtitles={SUBTITLES} />
      </AbsoluteFill>
    </AbsoluteFill>
  );
};
