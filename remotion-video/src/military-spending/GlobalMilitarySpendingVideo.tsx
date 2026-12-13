import React from "react";
import { AbsoluteFill, Audio, Sequence, interpolate, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import timelineData from "./timeline.json";
import { SubtitleBar, SubtitleItem, TopProgressRail } from "./components/SharedUI";
import { Scene1Hook } from "./scenes/Scene1Hook";
import { Scene2Intro } from "./scenes/Scene2Intro";
import { Scene3Act1Total } from "./scenes/Scene3Act1Total";
import { Scene4Act1Ledger } from "./scenes/Scene4Act1Ledger";
import { Scene5Act2Gdp } from "./scenes/Scene5Act2Gdp";
import { Scene6Act2PerCapita } from "./scenes/Scene6Act2PerCapita";
import { Scene7Climax } from "./scenes/Scene7Climax";
import { Scene8Conclusion } from "./scenes/Scene8Conclusion";
import { THEME } from "./theme";

interface SceneEntry {
  scene: string;
  startSec: number;
  startFrame: number;
  endSec: number;
  endFrame: number;
}

const SCENES = timelineData.scenes as SceneEntry[];
const SUBTITLES = timelineData.subtitles as SubtitleItem[];

export const MILITARY_VIDEO_TOTAL_FRAMES = timelineData.totalFrames;

function getScene(name: string): SceneEntry {
  const found = SCENES.find((s) => s.scene === name);
  if (!found) {
    throw new Error(`Missing scene in timeline.json: ${name}`);
  }
  return found;
}

function localBeat(beatName: string, sceneStartFrame: number): number {
  const item = SUBTITLES.find((s) => s.beat === beatName);
  if (!item) return 0;
  return Math.max(0, item.startFrame - sceneStartFrame);
}

const CHAPTER_LABELS: Record<string, string> = {
  hook: "PROLOGUE // 三個世界第一",
  intro: "01 // 2.887 兆全球總覽",
  act1_total: "02 // 第一把尺：總金額規模",
  act1_ledger: "03 // 廣義國防帳本真相",
  act2_gdp: "04 // 第二把尺：GDP 佔比斷崖",
  act2_percapita: "05 // 第三把尺：人均軍費洗牌",
  climax: "06 // 光譜另一端：21 個無軍隊國家",
  conclusion: "07 // 三把尺觀察框架",
};

export const GlobalMilitarySpendingVideo: React.FC = () => {
  const frame = useCurrentFrame();
  const { durationInFrames } = useVideoConfig();

  const sHook = getScene("hook");
  const sIntro = getScene("intro");
  const sAct1Total = getScene("act1_total");
  const sAct1Ledger = getScene("act1_ledger");
  const sAct2Gdp = getScene("act2_gdp");
  const sAct2Pc = getScene("act2_percapita");
  const sClimax = getScene("climax");
  const sConcl = getScene("conclusion");

  const activeScene =
    SCENES.find((s) => frame >= s.startFrame && frame < s.endFrame) ?? SCENES[SCENES.length - 1];

  // Subtle fade-in at start & fade-out at end
  const masterOpacity = interpolate(
    frame,
    [0, 12, durationInFrames - 24, durationInFrames],
    [0, 1, 1, 0],
    { extrapolateLeft: "clamp", extrapolateRight: "clamp" }
  );

  return (
    <AbsoluteFill style={{ backgroundColor: THEME.bg }}>
      <AbsoluteFill style={{ opacity: masterOpacity }}>
        {/* Master Narration Audio */}
        <Audio src={staticFile("military-spending/narration.mp3")} volume={1.0} />

        {/* Subtle Dark Investigative Ambient BGM (ducked under narration) */}
        <Audio
          src={staticFile("military-spending/bgm.mp3")}
          volume={(f) =>
            interpolate(
              f,
              [0, 45, durationInFrames - 60, durationInFrames],
              [0, 0.16, 0.16, 0],
              { extrapolateLeft: "clamp", extrapolateRight: "clamp" }
            )
          }
        />

        {/* Subtle Whoosh SFX on major scene transitions */}
        {SCENES.slice(1).map((sc) => (
          <Sequence key={`sfx-${sc.scene}`} from={Math.max(0, sc.startFrame - 3)} durationInFrames={15}>
            <Audio src={staticFile("military-spending/whoosh.mp3")} volume={0.35} />
          </Sequence>
        ))}

        {/* SCENE 1: HOOK */}
        <Sequence from={sHook.startFrame} durationInFrames={sHook.endFrame - sHook.startFrame}>
          <Scene1Hook
            beatFrames={{
              hook_1: localBeat("hook_1", sHook.startFrame),
              hook_2: localBeat("hook_2", sHook.startFrame),
              hook_3: localBeat("hook_3", sHook.startFrame),
              hook_4: localBeat("hook_4", sHook.startFrame),
              hook_5: localBeat("hook_5", sHook.startFrame),
            }}
          />
        </Sequence>

        {/* SCENE 2: INTRODUCTION */}
        <Sequence from={sIntro.startFrame} durationInFrames={sIntro.endFrame - sIntro.startFrame}>
          <Scene2Intro
            beatFrames={{
              intro_1: localBeat("intro_1", sIntro.startFrame),
              intro_2: localBeat("intro_2", sIntro.startFrame),
              intro_3: localBeat("intro_3", sIntro.startFrame),
              intro_4: localBeat("intro_4", sIntro.startFrame),
              intro_5: localBeat("intro_5", sIntro.startFrame),
              intro_6: localBeat("intro_6", sIntro.startFrame),
            }}
          />
        </Sequence>

        {/* SCENE 3: ACT 1 TOTAL */}
        <Sequence from={sAct1Total.startFrame} durationInFrames={sAct1Total.endFrame - sAct1Total.startFrame}>
          <Scene3Act1Total
            beatFrames={{
              act1_1: localBeat("act1_1", sAct1Total.startFrame),
              act1_2: localBeat("act1_2", sAct1Total.startFrame),
              act1_3: localBeat("act1_3", sAct1Total.startFrame),
              act1_4: localBeat("act1_4", sAct1Total.startFrame),
              act1_5: localBeat("act1_5", sAct1Total.startFrame),
            }}
          />
        </Sequence>

        {/* SCENE 4: ACT 1 BROADER LEDGER (POGO) */}
        <Sequence from={sAct1Ledger.startFrame} durationInFrames={sAct1Ledger.endFrame - sAct1Ledger.startFrame}>
          <Scene4Act1Ledger
            beatFrames={{
              act1_6: localBeat("act1_6", sAct1Ledger.startFrame),
              act1_7: localBeat("act1_7", sAct1Ledger.startFrame),
              act1_8: localBeat("act1_8", sAct1Ledger.startFrame),
              act1_9: localBeat("act1_9", sAct1Ledger.startFrame),
              act1_10: localBeat("act1_10", sAct1Ledger.startFrame),
            }}
          />
        </Sequence>

        {/* SCENE 5: ACT 2A GDP BURDEN */}
        <Sequence from={sAct2Gdp.startFrame} durationInFrames={sAct2Gdp.endFrame - sAct2Gdp.startFrame}>
          <Scene5Act2Gdp
            beatFrames={{
              act2_gdp_1: localBeat("act2_gdp_1", sAct2Gdp.startFrame),
              act2_gdp_2: localBeat("act2_gdp_2", sAct2Gdp.startFrame),
              act2_gdp_3: localBeat("act2_gdp_3", sAct2Gdp.startFrame),
              act2_gdp_4: localBeat("act2_gdp_4", sAct2Gdp.startFrame),
              act2_gdp_5: localBeat("act2_gdp_5", sAct2Gdp.startFrame),
              act2_gdp_6: localBeat("act2_gdp_6", sAct2Gdp.startFrame),
              act2_gdp_7: localBeat("act2_gdp_7", sAct2Gdp.startFrame),
              act2_gdp_8: localBeat("act2_gdp_8", sAct2Gdp.startFrame),
              act2_gdp_9: localBeat("act2_gdp_9", sAct2Gdp.startFrame),
            }}
          />
        </Sequence>

        {/* SCENE 6: ACT 2B PER CAPITA */}
        <Sequence from={sAct2Pc.startFrame} durationInFrames={sAct2Pc.endFrame - sAct2Pc.startFrame}>
          <Scene6Act2PerCapita
            beatFrames={{
              act2_pc_1: localBeat("act2_pc_1", sAct2Pc.startFrame),
              act2_pc_2: localBeat("act2_pc_2", sAct2Pc.startFrame),
              act2_pc_3: localBeat("act2_pc_3", sAct2Pc.startFrame),
              act2_pc_4: localBeat("act2_pc_4", sAct2Pc.startFrame),
              act2_pc_5: localBeat("act2_pc_5", sAct2Pc.startFrame),
              act2_pc_6: localBeat("act2_pc_6", sAct2Pc.startFrame),
            }}
          />
        </Sequence>

        {/* SCENE 7: CLIMAX — 21 COUNTRIES WITHOUT STANDING ARMIES */}
        <Sequence from={sClimax.startFrame} durationInFrames={sClimax.endFrame - sClimax.startFrame}>
          <Scene7Climax
            beatFrames={{
              climax_1: localBeat("climax_1", sClimax.startFrame),
              climax_2: localBeat("climax_2", sClimax.startFrame),
              climax_3: localBeat("climax_3", sClimax.startFrame),
              climax_4: localBeat("climax_4", sClimax.startFrame),
              climax_5: localBeat("climax_5", sClimax.startFrame),
              climax_6: localBeat("climax_6", sClimax.startFrame),
              climax_7: localBeat("climax_7", sClimax.startFrame),
            }}
          />
        </Sequence>

        {/* SCENE 8: CONCLUSION */}
        <Sequence from={sConcl.startFrame} durationInFrames={sConcl.endFrame - sConcl.startFrame}>
          <Scene8Conclusion
            beatFrames={{
              concl_1: localBeat("concl_1", sConcl.startFrame),
              concl_2: localBeat("concl_2", sConcl.startFrame),
              concl_3: localBeat("concl_3", sConcl.startFrame),
              concl_4: localBeat("concl_4", sConcl.startFrame),
              concl_5: localBeat("concl_5", sConcl.startFrame),
              concl_6: localBeat("concl_6", sConcl.startFrame),
              concl_7: localBeat("concl_7", sConcl.startFrame),
            }}
          />
        </Sequence>

        {/* Persistent Top Progress Rail */}
        <TopProgressRail
          progress={frame / durationInFrames}
          chapterLabel={CHAPTER_LABELS[activeScene.scene] ?? ""}
        />

        {/* Persistent Frame-Accurate Bottom Subtitles */}
        <SubtitleBar subtitles={SUBTITLES} globalFrame={frame} />
      </AbsoluteFill>
    </AbsoluteFill>
  );
};
