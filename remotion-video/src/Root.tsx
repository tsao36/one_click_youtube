import { AgentSimulationScene } from "./simulation/AgentSimulationScene";
import { AgentSimulationScenePropsSchema } from "./simulation/simulationTypes";
import { createCiv50MinecraftPreset } from "./simulation/simulationPresets";
import { WirelessNetworkScene } from "./wireless/WirelessNetworkScene";
import { WirelessScenePropsSchema } from "./wireless/wirelessTypes";
import {
  createWifiAssociationPreset,
  createWifi7MloPreset,
  createBleLifecyclePreset,
  createWirelessCoexistenceMasterPreset,
} from "./wireless/wirelessPresets";
import React from "react";
import { Composition, Folder, Still } from "remotion";
import { BranchPathwayScene } from "./BranchPathwayScene";
import { LeaderCalloutScene } from "./LeaderCalloutScene";
import { ScaleCompareScene } from "./ScaleCompareScene";
import { EvidenceHighlightScene } from "./EvidenceHighlightScene";
import { EditorialExplainerScene } from "./EditorialExplainerScene";
import { FoxHeaderScene } from "./FoxHeaderScene";
import { FoxMetricScene } from "./FoxMetricScene";
import { FoxDataListScene } from "./FoxDataListScene";
import { FoxTimelineScene } from "./FoxTimelineScene";
import { OverlayGraphicScene } from "./OverlayGraphicScene";
import { CornerMetricOverlayScene } from "./CornerMetricOverlayScene";
import {
  BranchPathwaySceneSchema,
  LeaderCalloutSceneSchema,
  ScaleCompareSceneSchema,
  EvidenceHighlightSceneSchema,
  EditorialExplainerSceneSchema,
  FoxHeaderSceneSchema,
  FoxMetricSceneSchema,
  FoxDataListSceneSchema,
  FoxTimelineSceneSchema,
  OverlayGraphicSceneSchema,
} from "./types";

import { FrameworkMatrixScene } from "./FrameworkMatrixScene";
import { PromptComparisonScene } from "./PromptComparisonScene";
import { ChatSimulationScene } from "./ChatSimulationScene";
import { KineticQuoteScene } from "./KineticQuoteScene";
import { WorkflowStepScene } from "./WorkflowStepScene";
import { KineticTypographyScene } from "./KineticTypographyScene";
import { CoordinateZeroScaleScene } from "./CoordinateZeroScaleScene";
import { CoordinateZeroExperimentScene } from "./CoordinateZeroExperimentScene";
import { CoordinateZeroSplitScene } from "./CoordinateZeroSplitScene";
import {
  FrameworkMatrixSceneSchema,
  PromptComparisonSceneSchema,
  ChatSimulationSceneSchema,
  KineticQuoteSceneSchema,
  WorkflowStepSceneSchema,
  KineticTypographySceneSchema,
  CoordinateZeroScaleSceneSchema,
  CoordinateZeroExperimentSceneSchema,
  CoordinateZeroSplitSceneSchema,
} from "./types";
import { FinanceCandlestickScene } from "./FinanceCandlestickScene";
import { FinanceMetricCompareScene } from "./FinanceMetricCompareScene";
import { ArchivalDocumentScene } from "./ArchivalDocumentScene";
import { HistoryChronologyScene } from "./HistoryChronologyScene";
import { VoxSplitScreenScene } from "./VoxSplitScreenScene";
import { VoxKeyStatScene } from "./VoxKeyStatScene";
import {
  FinanceCandlestickSceneSchema,
  FinanceMetricCompareSceneSchema,
  ArchivalDocumentSceneSchema,
  HistoryChronologySceneSchema,
  VoxSplitScreenSceneSchema,
  VoxKeyStatSceneSchema,
  RveBarChartSceneSchema,
  RveTrendLineSceneSchema,
  RveDonutChartSceneSchema,
  RveComparisonBarSceneSchema,
  RveProgressStepsSceneSchema,
  RveCardFlipSceneSchema,
  RveImageComparisonSceneSchema,
  RveChapterTitleSceneSchema,
} from "./types";
import { RveBarChartScene } from "./RveBarChartScene";
import { RveTrendLineScene } from "./RveTrendLineScene";
import { RveDonutChartScene } from "./RveDonutChartScene";
import { RveComparisonBarScene } from "./RveComparisonBarScene";
import { RveProgressStepsScene } from "./RveProgressStepsScene";
import { RveCardFlipScene } from "./RveCardFlipScene";
import { RveImageComparisonScene } from "./RveImageComparisonScene";
import { RveChapterTitleScene } from "./RveChapterTitleScene";
import { MiniatureWifiVignette } from "./MiniatureWifiVignette";
import { RVE_TEMPLATE_REGISTRY } from "./rveTemplateRegistry";
import {
  GlobalMilitarySpendingVideo,
  MILITARY_VIDEO_TOTAL_FRAMES,
} from "./military-spending/GlobalMilitarySpendingVideo";
import {
  TaiwanGnssVideo,
  TAIWAN_GNSS_TOTAL_FRAMES,
} from "./taiwan-gnss/TaiwanGnssVideo";
import {
  HaircutSleepVideo,
  HAIRCUT_SLEEP_TOTAL_FRAMES,
} from "./haircut-sleep/HaircutSleepVideo";
import {
  CubaAirstrikeVideo,
  CUBA_AIRSTRIKE_TOTAL_FRAMES,
} from "./cuba-airstrike/CubaAirstrikeVideo";
import {
  HaircutSleepShortVideo,
  HAIRCUT_SLEEP_SHORT_TOTAL_FRAMES,
} from "./haircut-sleep-short-d1bc426a/HaircutSleepShortVideo";
import { HaircutSleepShortThumbnail } from "./haircut-sleep-short-d1bc426a/HaircutSleepShortThumbnail";
import {
  Wifi7MloShortVideo,
  WIFI7_MLO_SHORT_TOTAL_FRAMES,
} from "./wifi7-mlo-short-ap01/Wifi7MloShortVideo";
import { Wifi7MloShortThumbnail } from "./wifi7-mlo-short-ap01/Wifi7MloShortThumbnail";
import {
  CubaAirstrikeShortVideo,
  CUBA_AIRSTRIKE_SHORT_TOTAL_FRAMES,
} from "./cuba-airstrike-short-ap02/CubaAirstrikeShortVideo";
import { CubaAirstrikeShortThumbnail } from "./cuba-airstrike-short-ap02/CubaAirstrikeShortThumbnail";
import {
  WifiFullbarsShortVideo,
  WIFI_FULLBARS_SHORT_TOTAL_FRAMES,
} from "./wifi-fullbars-short-ap03/WifiFullbarsShortVideo";
import { WifiFullbarsShortThumbnail } from "./wifi-fullbars-short-ap03/WifiFullbarsShortThumbnail";
import {
  Bt7HdtShortVideo,
  BT7_HDT_SHORT_TOTAL_FRAMES,
} from "./bt7-hdt-short-ap04/Bt7HdtShortVideo";
import { Bt7HdtShortThumbnail } from "./bt7-hdt-short-ap04/Bt7HdtShortThumbnail";
import {
  RouterAntennaShortVideo,
  ROUTER_ANTENNA_SHORT_TOTAL_FRAMES,
} from "./router-antenna-short-ap05/RouterAntennaShortVideo";
import { RouterAntennaShortThumbnail } from "./router-antenna-short-ap05/RouterAntennaShortThumbnail";
import {
  FiveGSlowerShortVideo,
  FIVEG_SLOWER_SHORT_TOTAL_FRAMES,
} from "./5g-slower-short-ap07/FiveGSlowerShortVideo";
import { FiveGSlowerShortThumbnail } from "./5g-slower-short-ap07/FiveGSlowerShortThumbnail";
import { TaiwanGnssThumbnail } from "./taiwan-gnss/TaiwanGnssThumbnail";
import {
  Hou2028Video,
  HOU_2028_TOTAL_FRAMES,
} from "./hou-2028/Hou2028Video";
import { Hou2028Thumbnail } from "./hou-2028/Hou2028Thumbnail";
import {
  Hou2028Short1Video,
  HOU_2028_SHORT1_TOTAL_FRAMES,
} from "./hou-2028-short1/Hou2028Short1Video";
import { Hou2028Short1Thumbnail } from "./hou-2028-short1/Hou2028Short1Thumbnail";
import {
  ChinaAiBlackmarketVideo,
  CHINA_BLACKMARKET_TOTAL_FRAMES,
} from "./china-ai-blackmarket/ChinaAiBlackmarketVideo";
import { ChinaAiBlackmarketThumbnail } from "./china-ai-blackmarket/ChinaAiBlackmarketThumbnail";
import {
  ChinaAiBlackmarketShort1Video,
  CHINA_AI_SHORT1_TOTAL_FRAMES,
} from "./china-ai-blackmarket-short1/ChinaAiBlackmarketShort1Video";
import { ChinaAiBlackmarketShort1Thumbnail } from "./china-ai-blackmarket-short1/ChinaAiBlackmarketShort1Thumbnail";
import {
  BununIkulunShort1Video,
  BUNUN_IKULUN_SHORT1_TOTAL_FRAMES,
} from "./bunun-ikulun-short1/BununIkulunShort1Video";
import { BununIkulunShort1Thumbnail } from "./bunun-ikulun-short1/BununIkulunShort1Thumbnail";
import {
  BluetoothClassicVsBleShort1Video,
  BT_SHORT1_TOTAL_FRAMES,
} from "./bluetooth-classic-vs-ble-short1/BluetoothClassicVsBleShort1Video";
import { BluetoothClassicVsBleShort1Thumbnail } from "./bluetooth-classic-vs-ble-short1/BluetoothClassicVsBleShort1Thumbnail";
import {
  BluetoothDisconnectShortVideo,
  BT_DISCONNECT_SHORT_TOTAL_FRAMES,
} from "./bluetooth-disconnect-short-dba477bf/BluetoothDisconnectShortVideo";
import { BluetoothDisconnectShortThumbnail } from "./bluetooth-disconnect-short-dba477bf/BluetoothDisconnectShortThumbnail";
import {
  HintonTedShortVideo,
  HINTON_TED_SHORT_TOTAL_FRAMES,
} from "./hinton-ted-short-c9dd8720/HintonTedShortVideo";
import { HintonTedShortThumbnail } from "./hinton-ted-short-c9dd8720/HintonTedShortThumbnail";
import {
  DataJournalismVideo,
  DataJournalismVideoSchema,
} from "./data-journalism/DataJournalismVideo";
import { K21CypherVideo } from "./k21-cypher/K21CypherVideo";
import { K21CypherThumbnail } from "./k21-cypher/K21CypherThumbnail";
import { K21CypherVideoSchema } from "./k21-cypher/types";


const videoDimensions = { fps: 30, width: 1920, height: 1080 };

export const RemotionRoot: React.FC = () => {
  return (
    <>
      <Composition
        id="GlobalMilitarySpendingVideo"
        component={GlobalMilitarySpendingVideo}
        durationInFrames={MILITARY_VIDEO_TOTAL_FRAMES}
        {...videoDimensions}
      />
      <Composition
        id="HaircutSleepVideo"
        component={HaircutSleepVideo}
        durationInFrames={HAIRCUT_SLEEP_TOTAL_FRAMES}
        {...videoDimensions}
      />
      <Composition
        id="CubaAirstrikeVideo"
        component={CubaAirstrikeVideo}
        durationInFrames={CUBA_AIRSTRIKE_TOTAL_FRAMES}
        {...videoDimensions}
      />
      <Composition
        id="HaircutSleepShortD1bc426a"
        component={HaircutSleepShortVideo}
        durationInFrames={HAIRCUT_SLEEP_SHORT_TOTAL_FRAMES}
        fps={30}
        width={1080}
        height={1920}
      />
      <Still
        id="HaircutSleepShortD1bc426aThumb"
        component={HaircutSleepShortThumbnail}
        width={1080}
        height={1920}
      />
      <Composition
        id="RouterAntennaShortAp05"
        component={RouterAntennaShortVideo}
        durationInFrames={ROUTER_ANTENNA_SHORT_TOTAL_FRAMES}
        fps={30}
        width={1080}
        height={1920}
      />
      <Still
        id="RouterAntennaShortAp05Thumb"
        component={RouterAntennaShortThumbnail}
        width={1080}
        height={1920}
      />
      <Composition
        id="FiveGSlowerShortAp07"
        component={FiveGSlowerShortVideo}
        durationInFrames={FIVEG_SLOWER_SHORT_TOTAL_FRAMES}
        fps={30}
        width={1080}
        height={1920}
      />
      <Still
        id="FiveGSlowerShortAp07Thumb"
        component={FiveGSlowerShortThumbnail}
        width={1080}
        height={1920}
      />
      <Composition
        id="TaiwanGnssVideo"
        component={TaiwanGnssVideo}
        durationInFrames={TAIWAN_GNSS_TOTAL_FRAMES}
        defaultProps={{ hasPresenterVideo: true }}
        {...videoDimensions}
      />
      <Still
        id="TaiwanGnssThumbnail"
        component={TaiwanGnssThumbnail}
        width={1280}
        height={720}
      />
      <Composition
        id="Hou2028Video"
        component={Hou2028Video}
        durationInFrames={HOU_2028_TOTAL_FRAMES}
        defaultProps={{ hasPresenterVideo: true }}
        {...videoDimensions}
      />
      <Still
        id="Hou2028Thumbnail"
        component={Hou2028Thumbnail}
        width={1280}
        height={720}
      />
      <Composition
        id="Hou2028Short1Video"
        component={Hou2028Short1Video}
        durationInFrames={HOU_2028_SHORT1_TOTAL_FRAMES}
        fps={30}
        width={1080}
        height={1920}
      />
      <Composition
        id="BluetoothClassicVsBleShort1Video"
        component={BluetoothClassicVsBleShort1Video}
        durationInFrames={BT_SHORT1_TOTAL_FRAMES}
        fps={30}
        width={1080}
        height={1920}
      />
      <Still
        id="BluetoothClassicVsBleShort1Thumbnail"
        component={BluetoothClassicVsBleShort1Thumbnail}
        width={1280}
        height={720}
      />
      <Composition
        id="BluetoothDisconnectShortVideo"
        component={BluetoothDisconnectShortVideo}
        durationInFrames={BT_DISCONNECT_SHORT_TOTAL_FRAMES}
        fps={30}
        width={1080}
        height={1920}
      />
      <Still
        id="BluetoothDisconnectShortThumbnail"
        component={BluetoothDisconnectShortThumbnail}
        width={1280}
        height={720}
      />
      <Composition
        id="HintonTedShortC9dd8720"
        component={HintonTedShortVideo}
        durationInFrames={HINTON_TED_SHORT_TOTAL_FRAMES}
        fps={30}
        width={1080}
        height={1920}
      />
      <Still
        id="HintonTedShortC9dd8720Thumb"
        component={HintonTedShortThumbnail}
        width={1080}
        height={1920}
      />
      <Still
        id="Hou2028Short1Thumbnail"
        component={Hou2028Short1Thumbnail}
        width={1280}
        height={720}
      />
      <Composition
        id="ChinaAiBlackmarketVideo"
        component={ChinaAiBlackmarketVideo}
        durationInFrames={CHINA_BLACKMARKET_TOTAL_FRAMES}
        defaultProps={{ hasPresenterVideo: true }}
        {...videoDimensions}
      />
      <Still
        id="ChinaAiBlackmarketThumbnail"
        component={ChinaAiBlackmarketThumbnail}
        width={1280}
        height={720}
      />
      <Composition
        id="ChinaAiBlackmarketShort1Video"
        component={ChinaAiBlackmarketShort1Video}
        durationInFrames={CHINA_AI_SHORT1_TOTAL_FRAMES}
        fps={30}
        width={1080}
        height={1920}
      />
      <Still
        id="ChinaAiBlackmarketShort1Thumbnail"
        component={ChinaAiBlackmarketShort1Thumbnail}
        width={1280}
        height={720}
      />
      <Composition
        id="BununIkulunShort1Video"
        component={BununIkulunShort1Video}
        durationInFrames={BUNUN_IKULUN_SHORT1_TOTAL_FRAMES}
        fps={30}
        width={1080}
        height={1920}
      />
      <Still
        id="BununIkulunShort1Thumbnail"
        component={BununIkulunShort1Thumbnail}
        width={1280}
        height={720}
      />
      <Composition
        id="K21CypherVideo"
        component={K21CypherVideo}
        schema={K21CypherVideoSchema}
        durationInFrames={900}
        calculateMetadata={({ props }) => {
          const last = props.segments[props.segments.length - 1];
          const total = last ? last.startFrame + last.durationInFrames : props.totalFrames || 900;
          return { durationInFrames: Math.max(90, total) };
        }}
        defaultProps={{
          title: "顏社《K21 Cypher：饒舌歌》全陣容導覽",
          subtitle: "嘻哈小曹 × Kelly 帶你看懂 12 位饒舌歌手一鏡到底接力",
          fps: 30,
          totalFrames: 900,
          totalDurationSec: 30,
          bgmSrc: "k21/audio/bgm_bed.mp3",
          whooshSrc: "k21/audio/whoosh.wav",
          masterAudioSrc: "k21/audio/master_mix.mp3",
          mvCutMode: "razor_hard",
          mvStartFromFrames: 7,
          idleAvatarMode: "still_photo",
          avatars: {
            tsao: "k21/avatars/tsao.png",
            girl: "k21/avatars/girl.png",
          },
          roster: [],
          segments: [],
        }}
        {...videoDimensions}
      />
      <Still
        id="K21CypherThumbnail"
        component={K21CypherThumbnail}
        width={1280}
        height={720}
      />
      <Composition
        id="DataJournalismVideo"
        component={DataJournalismVideo}
        schema={DataJournalismVideoSchema}
        durationInFrames={900}
        calculateMetadata={({ props }) => {
          const last = props.scenes[props.scenes.length - 1];
          const total = last ? last.startFrame + last.durationInFrames : 900;
          return { durationInFrames: Math.max(90, total) };
        }}
        defaultProps={{
          title: "數據解析專題",
          style: {
            bg: "#080B10",
            surface: "#111722",
            primaryAccent: "#F97316",
            secondaryAccent: "#3B82F6",
            dangerAccent: "#EF4444",
            emeraldAccent: "#10B981",
            referenceLabel: "進壘點・暗黑數據戰情室",
          },
          audio: { bgmVolume: 0.16 },
          avatar: {
            enabled: false,
            isVideo: false,
            lipSynced: false,
            placement: "fullscreen_to_pip",
            sizePct: 22,
            shape: "circle",
            fullscreenSec: 6,
            pipSec: 8,
          },
          scenes: [
            {
              id: "scene_1",
              chapterLabel: "01 // HOOK",
              eyebrow: "DATA BRIEFING",
              title: "用數據尺規重新看世界",
              badgeText: "總覽",
              archetype: "kpi_dashboard",
              narration: "示範分鏡",
              startFrame: 0,
              durationInFrames: 300,
            },
          ],
          subtitles: [{ text: "示範分鏡字幕", startFrame: 10, endFrame: 280 }],
        }}
        {...videoDimensions}
      />

      {/* 1. Production Documentary Archetypes */}
      <Folder name="Editorial-Explainer-Template">
        <Composition
          id="EditorialExplainerScene"
          component={EditorialExplainerScene}
          schema={EditorialExplainerSceneSchema}
          durationInFrames={180}
          {...videoDimensions}
          defaultProps={{
            sceneRole: "constraint",
            kicker: "SYSTEM BOTTLENECK",
            title: "需求可以快速成長，供應鏈卻只能逐節擴張",
            statement: "真正的上限通常不在資金，而在最慢、最稀缺、交期最長的依賴節點。",
            items: [
              { label: "核心產能", value: "2×", note: "中心系統的理論擴張上限", status: "active" },
              { label: "設備", note: "交期與全球供給受限", status: "negative" },
              { label: "材料", note: "每一步都需要合格投入", status: "neutral" },
              { label: "人才", note: "經驗無法即時複製", status: "neutral" },
              { label: "良率", note: "擴產初期仍需爬坡", status: "positive" },
            ],
            source: "Template preview · replace every field with verified subject data",
          }}
        />
      </Folder>
      <Folder name="Documentary-Archetypes">
        <Composition
          id="BranchPathwayScene"
          component={BranchPathwayScene}
          schema={BranchPathwaySceneSchema}
          durationInFrames={150}
          {...videoDimensions}
          defaultProps={{
            title: "大腦訊號讀取的四條技術路線",
            subtitle: "從非侵入式到深層皮層植入的極限抉擇",
            paths: [
              {
                id: "p1",
                name: "路線 1: EEG 頭皮電極",
                category: "非侵入式",
                detail: "貼在頭皮表面，訊號受頭骨強烈濾波與衰減，只能讀取百萬神經元的模糊總和。",
                status: "eliminated",
                eliminationReason: "嚴重衰減，無法精確控制滑鼠游標",
              },
              {
                id: "p2",
                name: "路線 2: ECoG 硬腦膜下電極",
                category: "半侵入式",
                detail: "需開顱手術放置於大腦硬腦膜下方，解析度提升但仍無法捕捉單一動作電位。",
                status: "eliminated",
                eliminationReason: "無法貼近深層錐體細胞",
              },
              {
                id: "p3",
                name: "路線 3: 血管支架 Stentrode",
                category: "微創血管穿刺",
                detail: "經頸靜脈導入大腦皮質血管，免開顱但電極位置完全受限於大腦天然血管走向。",
                status: "eliminated",
                eliminationReason: "電極密度過低，位置無法自主選擇",
              },
              {
                id: "p4",
                name: "路線 4: 穿透式微電極 (Neuralink)",
                category: "深層皮質侵入",
                detail: "微米級柔性電極絲直接穿入大腦皮層第 4/5 層，以單一神經元解析度捕捉電訊號。",
                status: "selected",
                highlightTag: "NEURALINK 最終選擇",
              },
            ],
            selectedId: "p4",
            accentColor: "#00F5FF",
          }}
        />

        <Composition
          id="LeaderCalloutScene"
          component={LeaderCalloutScene}
          schema={LeaderCalloutSceneSchema}
          durationInFrames={150}
          {...videoDimensions}
          defaultProps={{
            title: "大腦皮層穿透深度與解剖層次",
            subtitle: "手術機器人如何避開微血管，將電極送入皮質錐體神經元",
            callouts: [
              {
                id: "c1",
                label: "頭皮與顱骨 (Scalp & Skull)",
                sublabel: "開出直徑約 23mm 微孔以容納 N1 植入晶片",
                anchorX: 0.35,
                anchorY: 0.22,
                boxX: 0.68,
                boxY: 0.18,
                metric: "孔徑 23mm",
                status: "normal",
              },
              {
                id: "c2",
                label: "硬腦膜微孔 (Dura Mater)",
                sublabel: "高強韌保護膜，需微米雷射或極細導針輕微切開",
                anchorX: 0.38,
                anchorY: 0.45,
                boxX: 0.68,
                boxY: 0.45,
                metric: "厚度 ~1.0mm",
                status: "normal",
              },
              {
                id: "c3",
                label: "運動皮質第 IV/V 層 (Motor Cortex)",
                sublabel: "電極絲最終著陸點，近距離監聽控制肢體運動的錐體神經元",
                anchorX: 0.42,
                anchorY: 0.72,
                boxX: 0.68,
                boxY: 0.74,
                metric: "植入深度 1.5mm",
                status: "active",
              },
            ],
            accentColor: "#00F5FF",
          }}
        />

        <Composition
          id="ScaleCompareScene"
          component={ScaleCompareScene}
          schema={ScaleCompareSceneSchema}
          durationInFrames={150}
          {...videoDimensions}
          defaultProps={{
            title: "極致尺度對比：柔性電極絲 vs 人類頭髮",
            subtitle: "直徑相差近 20 倍的微米級聚合物工藝",
            macroLabel: "人類頭髮直徑 (Human Hair)",
            macroValue: "100 μm",
            macroDesc: "肉眼可見的剛性毛髮，若強行插入大腦會引起劇烈免疫排異反應",
            microLabel: "Neuralink 柔性電極絲 (Thread)",
            microValue: "5 μm",
            microDesc: "比紅血球 (7μm) 還細，質地極為柔軟，能隨大腦在顱內自然搏動而漂移",
            ratioMultiplier: "20×",
            ratioLabel: "粗細極限差距",
            magnificationFactor: "20X OPTICAL",
            accentColor: "#00F5FF",
          }}
        />

        <Composition
          id="EvidenceHighlightScene"
          component={EvidenceHighlightScene}
          schema={EvidenceHighlightSceneSchema}
          durationInFrames={150}
          {...videoDimensions}
          defaultProps={{
            title: "手術機器人縫紉機臨床數據",
            docHeader: "NEURALINK R-1 SURGICAL ROBOT PROTOCOL",
            docDate: "REV 2024.1",
            documentExcerpt:
              "專用 R-1 手術機器人配備微米光學相機，每隔 1.5 秒插入一根比頭髮還細的柔性線，並即時自動避開腦表面微血管，全過程將神經組織創傷降至最低。",
            highlightPhrase:
              "每隔 1.5 秒插入一根比頭髮還細的柔性線，並即時自動避開腦表面微血管",
            telemetryStats: [
              { label: "穿刺週期", value: "1.5 秒 / 根", badge: "超高速" },
              { label: "單次總絲數", value: "64 根 (1024 頻道)", badge: "高頻寬" },
              { label: "血管避障精度", value: "&lt; 5 微米", badge: "自動光學追蹤" },
            ],
            accentColor: "#00F5FF",
          }}
        />
      </Folder>

      {/* 2. Neuralink Reference Audition Folder (Instant Visual Verification) */}
      <Folder name="Neuralink-Previews">
        <Composition
          id="Preview-BranchPathway"
          component={BranchPathwayScene}
          schema={BranchPathwaySceneSchema}
          durationInFrames={180}
          {...videoDimensions}
          defaultProps={{
            title: "從大腦讀訊號的四條路：為什麼選最深的那條？",
            subtitle: "Neuralink 權衡訊號解析度與手術代價的關鍵抉擇",
            paths: [
              {
                id: "p1",
                name: "路線 1: EEG 頭皮電極",
                category: "非侵入式",
                detail: "放置在頭皮外側，受阻於頭骨濾波，信噪比極低，無法單獨控制游標。",
                status: "eliminated",
                eliminationReason: "信噪比過低",
              },
              {
                id: "p2",
                name: "路線 2: ECoG 腦膜電極",
                category: "半侵入式",
                detail: "需開顱手術放置於硬腦膜下，解析度較高但仍無法識別單一動作電位。",
                status: "eliminated",
                eliminationReason: "電極無法深入皮層",
              },
              {
                id: "p3",
                name: "路線 3: 血管支架 Stentrode",
                category: "血管介入",
                detail: "微創導入頸靜脈進入運動皮質血管，免開顱但電極位置受限於天然血管分佈。",
                status: "eliminated",
                eliminationReason: "通道數與位置受限",
              },
              {
                id: "p4",
                name: "路線 4: 穿透式柔性皮層探針",
                category: "深層皮質侵入",
                detail: "微米級柔性電極絲直達大腦第 4/5 層，近距離精準監聽單一神經元放電。",
                status: "selected",
                highlightTag: "NEURALINK 選擇",
              },
            ],
            selectedId: "p4",
            accentColor: "#00F5FF",
          }}
        />

        <Composition
          id="Preview-LeaderCallout"
          component={LeaderCalloutScene}
          schema={LeaderCalloutSceneSchema}
          durationInFrames={180}
          {...videoDimensions}
          defaultProps={{
            title: "運動皮質第 IV/V 層穿透標註",
            subtitle: "手術縫紉機避開血管穿透各層大腦組織的動態引線",
            callouts: [
              {
                id: "c1",
                label: "硬腦膜 (Dura Mater)",
                sublabel: "強韌外膜，切開微米小孔以供電極穿入",
                anchorX: 0.35,
                anchorY: 0.25,
                boxX: 0.65,
                boxY: 0.22,
                metric: "微孔穿透",
                status: "normal",
              },
              {
                id: "c2",
                label: "軟腦膜血管網 (Pia Mater Vessels)",
                sublabel: "光學感測器即時偵測血管反光，導針自動計算安全路徑避開",
                anchorX: 0.38,
                anchorY: 0.5,
                boxX: 0.65,
                boxY: 0.48,
                metric: "避障安全距 20μm",
                status: "warning",
              },
              {
                id: "c3",
                label: "大腦運動皮質 (Motor Cortex)",
                sublabel: "目標深層錐體神經元放電熱區",
                anchorX: 0.42,
                anchorY: 0.75,
                boxX: 0.65,
                boxY: 0.74,
                metric: "植入深度 1.5mm",
                status: "active",
              },
            ],
            accentColor: "#00F5FF",
          }}
        />

        <Composition
          id="Preview-ScaleCompare"
          component={ScaleCompareScene}
          schema={ScaleCompareSceneSchema}
          durationInFrames={180}
          {...videoDimensions}
          defaultProps={{
            title: "極致尺度對比：5 微米柔性絲 vs 100 微米頭髮",
            subtitle: "為什麼電極絲必須比頭髮還細 20 倍？",
            macroLabel: "人類頭髮直徑 (Human Hair)",
            macroValue: "100 μm",
            macroDesc: "剛性結構，插入活體腦組織會引發嚴重發炎與膠質瘢痕包裹",
            microLabel: "Neuralink 聚合物電極絲 (Thread)",
            microValue: "5 μm",
            microDesc: "細於紅血球，柔軟如絲，隨大腦搏動漂移，大幅降低免疫反應",
            ratioMultiplier: "20×",
            ratioLabel: "直徑極限縮小",
            magnificationFactor: "20X OPTICAL",
            accentColor: "#00F5FF",
          }}
        />

        <Composition
          id="Preview-EvidenceHighlight"
          component={EvidenceHighlightScene}
          schema={EvidenceHighlightSceneSchema}
          durationInFrames={180}
          {...videoDimensions}
          defaultProps={{
            title: "手術機器人縫紉機：一秒半插一根線",
            docHeader: "SURGICAL TELEMETRY SPECIFICATION",
            docDate: "NEURALINK WHITEPAPER",
            documentExcerpt:
              "神經外科機器人以高精密度機械臂夾持鎢針，每隔 1.5 秒插入一根比頭髮還細的線，自動避開腦表面微血管，全過程將組織創傷降至最低。",
            highlightPhrase:
              "每隔 1.5 秒插入一根比頭髮還細的線，自動避開腦表面微血管",
            telemetryStats: [
              { label: "植入速度", value: "1.5 秒 / 根", badge: "自動循環" },
              { label: "總通道數", value: "1,024 Channels", badge: "64 條絲" },
              { label: "避障安全率", value: "99.8%", badge: "光學感應" },
            ],
            accentColor: "#00F5FF",
          }}
        />
        {/* 2. fOx Hsiao Signature Archetypes */}
        <Folder name="Fox-Hsiao-Archetypes">
          <Composition
            id="FoxHeaderScene"
            component={FoxHeaderScene}
            schema={FoxHeaderSceneSchema}
            durationInFrames={150}
            {...videoDimensions}
            defaultProps={{
              category: "背景脈絡",
              title: "為什麼要買新戰車？",
              subtitle: "既有戰車服役已超過半世紀，裝甲與射控早已無法因應現代戰場威脅",
              source: "資料來源：國防部公開預算書",
              accentColor: "#F87171",
              dim: 0.35,
            }}
          />

          <Composition
            id="FoxMetricScene"
            component={FoxMetricScene}
            schema={FoxMetricSceneSchema}
            durationInFrames={150}
            {...videoDimensions}
            defaultProps={{
              badge: "美軍 M1A2 SEPv3 戰鬥重量",
              value: "73.6",
              unit: "美制短噸",
              conversion: "≈ 66.8 公噸",
              description: "實際重量遠超國軍現役戰車，已逼近台灣多數公路與橋樑設計極限",
              subtext: "美制短噸 (Short Ton) 約為 907 公斤，換算公噸後仍高達 66.8 噸",
              source: "資料：美國陸軍武器手冊 / 國防安全研究院",
              accentColor: "#38BDF8",
              dim: 0.4,
            }}
          />

          <Composition
            id="FoxDataListScene"
            component={FoxDataListScene}
            schema={FoxDataListSceneSchema}
            durationInFrames={150}
            {...videoDimensions}
            defaultProps={{
              chapter: "採購清單與預算",
              title: "台灣陸軍 M1A2T 採購案主要裝備",
              items: [
                { label: "M1A2T 艾布蘭主力戰車", value: "108 輛", note: "最新客製化防護與數位射控系統" },
                { label: "M88A2 重型裝甲救濟車", value: "14 輛", note: "70 噸級戰場拖救能力" },
                { label: "M1070A1 重型裝備運輸拖車", value: "16 輛", note: "公路高速機動運載" },
              ],
              totalLabel: "總採購預算",
              totalValue: "約 20 億美元（405 億台幣）",
              source: "資料來源：國防部公開採購決標公告",
              accentColor: "#38BDF8",
              dim: 0.5,
            }}
          />

          <Composition
            id="FoxTimelineScene"
            component={FoxTimelineScene}
            schema={FoxTimelineSceneSchema}
            durationInFrames={150}
            {...videoDimensions}
            defaultProps={{
              chapter: "採購歷程",
              title: "長達 20 年的換車長跑歷程",
              startYear: "2000",
              startLabel: "陸軍首度提出採購新戰車需求",
              middleYear: "2011",
              middleLabel: "評估採購美軍庫存 M1A1",
              endYear: "2019",
              endLabel: "正式簽署發價書 (LOA)",
              subtext: "橫跨近二十年漫長建案評估，最終拍板採購全新 M1A2T",
              source: "資料來源：立法院國防委員會專題報告",
              accentColor: "#38BDF8",
              dim: 0.45,
            }}
          />

          <Composition
            id="OverlayGraphicScene"
            component={OverlayGraphicScene}
            schema={OverlayGraphicSceneSchema}
            durationInFrames={120}
            {...videoDimensions}
            defaultProps={{
              overlay_tag: "整座都是垃圾",
              metric_callout: {
                value: "2",
                unit: "公分",
                label: "每年下沉速率",
              },
              headline: "結構體沉降觀測",
              subtext: "地質脆弱帶上的極限工程挑戰",
              accentColor: "#38BDF8",
              dim: 0.25,
            }}
          />
          <Composition
            id="CornerMetricOverlayScene"
            component={CornerMetricOverlayScene}
            schema={OverlayGraphicSceneSchema}
            durationInFrames={120}
            {...videoDimensions}
            defaultProps={{
              metric_callout: { value: "7800", unit: "", label: "起火後3天 又產生的垃圾" },
              accentColor: "#FF5A1F",
              dim: 0.2,
            }}
          />
        </Folder>
        {/* 3. Modern Tech Explainer Archetypes (Gary Chen Style) */}
        <Folder name="Modern-Tech-Explainer">
          <Composition
            id="FrameworkMatrixScene"
            component={FrameworkMatrixScene}
            schema={FrameworkMatrixSceneSchema}
            durationInFrames={150}
            {...videoDimensions}
          />
          <Composition
            id="PromptComparisonScene"
            component={PromptComparisonScene}
            schema={PromptComparisonSceneSchema}
            durationInFrames={150}
            {...videoDimensions}
          />
          <Composition
            id="ChatSimulationScene"
            component={ChatSimulationScene}
            schema={ChatSimulationSceneSchema}
            durationInFrames={150}
            {...videoDimensions}
          />
          <Composition
            id="KineticQuoteScene"
            component={KineticQuoteScene}
            schema={KineticQuoteSceneSchema}
            durationInFrames={150}
            {...videoDimensions}
          />
          <Composition
            id="WorkflowStepScene"
            component={WorkflowStepScene}
            schema={WorkflowStepSceneSchema}
            durationInFrames={150}
            {...videoDimensions}
          />
          <Composition
            id="KineticTypographyScene"
            component={KineticTypographyScene}
            schema={KineticTypographySceneSchema}
            durationInFrames={150}
            {...videoDimensions}
          />
                </Folder>

        {/* 4. Coordinate Zero Geographic Lab Archetypes */}
        <Folder name="Coordinate-Zero-Geographic-Lab">
          <Composition
            id="CoordinateZeroScaleScene"
            component={CoordinateZeroScaleScene}
            schema={CoordinateZeroScaleSceneSchema}
            durationInFrames={150}
            {...videoDimensions}
            defaultProps={{
              badge: "台灣，其實比你想像中還大",
              initialTitle: "常見的世界地圖上：畫出來的大小",
              calibratedTitle: "搬到台灣身邊（同一個緯度）：真實大小",
              anchorLabel: "和台灣比",
              items: [
                {
                  id: "tw",
                  name: "台灣",
                  initialMultiplier: 1.0,
                  actualMultiplier: 1.0,
                  initialLabel: "基準",
                  actualLabel: "基準",
                  isAnchor: true,
                  customShape: "taiwan",
                  color: "#F59E0B",
                },
                {
                  id: "nl",
                  name: "荷蘭",
                  initialMultiplier: 2.3,
                  actualMultiplier: 1.0,
                  initialLabel: "×2.3",
                  actualLabel: "≈ 1倍",
                  customShape: "netherlands",
                },
                {
                  id: "dk",
                  name: "丹麥",
                  initialMultiplier: 3.2,
                  actualMultiplier: 1.2,
                  initialLabel: "×3.2",
                  actualLabel: "1.2倍",
                  customShape: "denmark",
                },
                {
                  id: "ch",
                  name: "瑞士",
                  initialMultiplier: 2.0,
                  actualMultiplier: 1.1,
                  initialLabel: "×2.0",
                  actualLabel: "1.1倍",
                  customShape: "switzerland",
                },
                {
                  id: "be",
                  name: "比利時",
                  initialMultiplier: 1.8,
                  actualMultiplier: 0.85,
                  initialLabel: "×1.8",
                  actualLabel: "0.85倍",
                  isTargetFocus: true,
                  customShape: "belgium",
                },
              ],
              accentColor: "#0D9488",
              dim: 0.15,
            }}
          />
          <Composition
            id="CoordinateZeroExperimentScene"
            component={CoordinateZeroExperimentScene}
            schema={CoordinateZeroExperimentSceneSchema}
            durationInFrames={150}
            {...videoDimensions}
            defaultProps={{
              experimentNo: "03",
              experimentBadge: "實驗",
              title: "俄羅斯 vs 非洲",
              subtitle: "把俄羅斯搬到赤道做真實面積對比",
              gaugeLabel: "放大倍率",
              currentMagnification: "×4.9",
              gaugePointerPosition: 0.58,
              measurementHeader: "量測",
              measurementTag: "地圖上",
              measurementFormula: "俄羅斯 = 非洲 × 2.5",
              measurementSubtext: "高緯度嚴重拉伸，赤道處才是真實物理尺度",
              accentColor: "#EF4444",
              dim: 0.15,
            }}
          />
          <Composition
            id="CoordinateZeroSplitScene"
            component={CoordinateZeroSplitScene}
            schema={CoordinateZeroSplitSceneSchema}
            durationInFrames={150}
            {...videoDimensions}
            defaultProps={{
              verdictBadge: "各對一半",
              badgeColor: "#2563EB",
              leftCard: {
                tag: "彼得斯說對的",
                tagColor: "#EF4444",
                title: "高爾—彼得斯視角",
                caption: "赤道附近，看起來比較小",
                imgSrc: "",
              },
              rightCard: {
                tag: "製圖學家說對的",
                tagColor: "#0D9488",
                title: "麥卡托現代製圖視角",
                caption: "放大的規則：只看緯度",
                imgSrc: "",
              },
              summary: "地圖從來不只是幾何線條，而是不同時代航海與政治意圖的投影抉擇",
              accentColor: "#0D9488",
              dim: 0.15,
            }}
          />
        </Folder>
      </Folder>
      {/* 4. Finance & Market Explainer */}
      <Folder name="Finance-Market-Explainer">
        <Composition
          id="FinanceCandlestickScene"
          component={FinanceCandlestickScene}
          schema={FinanceCandlestickSceneSchema}
          durationInFrames={150}
          {...videoDimensions}
          defaultProps={{
            headline: "NVDA Q3 BREAKOUT STRUCTURE",
            ticker: "NVDA · NASDAQ",
            price: "$141.25",
            changePercent: "+4.82%",
            isBullish: true,
            candlesticks: [
              { date: "D1", open: 120, high: 126, low: 118, close: 124 },
              { date: "D2", open: 124, high: 128, low: 122, close: 121 },
              { date: "D3", open: 121, high: 130, low: 120, close: 129 },
              { date: "D4", open: 129, high: 135, low: 127, close: 134 },
              { date: "D5", open: 134, high: 138, low: 131, close: 132 },
              { date: "D6", open: 132, high: 144, low: 132, close: 141.25 },
            ],
            keyLevels: [
              { label: "Resistance $140", price: 140, color: "#EF4444" },
              { label: "Support $125", price: 125, color: "#10B981" },
            ],
            insightBadge: "KEY TRIGGER",
            insightText: "High-volume breakout confirmed above 50-day moving average",
            accentColor: "#10B981",
            dim: 0.2,
          }}
        />
        <Composition
          id="FinanceMetricCompareScene"
          component={FinanceMetricCompareScene}
          schema={FinanceMetricCompareSceneSchema}
          durationInFrames={150}
          {...videoDimensions}
          defaultProps={{
            headline: "COMPETITIVE FUNDAMENTALS",
            subtitle: "FY2024 Valuation & Operating Efficiency Comparison",
            metrics: [
              { label: "Revenue Growth (YoY)", valueA: "+122%", valueB: "+18%", diff: "+104% Spread", isAdvantageA: true },
              { label: "Gross Margin", valueA: "75.2%", valueB: "46.1%", diff: "+29.1% Spread", isAdvantageA: true },
              { label: "Operating Cash Flow", valueA: "$14.5B", valueB: "$11.2B", diff: "+$3.3B Spread", isAdvantageA: true },
              { label: "P/E (Forward)", valueA: "36.4x", valueB: "24.1x", diff: "Premium Multiple", isAdvantageA: false },
            ],
            legendA: "NVIDIA (NVDA)",
            legendB: "PEER AVERAGE",
            accentColor: "#38BDF8",
            dim: 0.2,
          }}
        />
      </Folder>

      {/* 5. Archival History & Chronicles */}
      <Folder name="Archival-History-Chronicles">
        <Composition
          id="ArchivalDocumentScene"
          component={ArchivalDocumentScene}
          schema={ArchivalDocumentSceneSchema}
          durationInFrames={150}
          {...videoDimensions}
          defaultProps={{
            documentTitle: "DECLARATION OF EMPIRE RESTRUCTURING",
            date: "14 OCTOBER 1806",
            archiveReference: "NATIONAL ARCHIVES · DOSSIER A-791",
            classification: "DECLASSIFIED DISPATCH",
            excerpt: "His Majesty commands that all diplomatic envoys cease negotiations forthwith, asserting full sovereign jurisdiction over maritime corridors.",
            highlightPhrase: "full sovereign jurisdiction over maritime corridors",
            stampText: "OFFICIALLY ARCHIVED",
            accentColor: "#C2410C",
            dim: 0.12,
          }}
        />
        <Composition
          id="HistoryChronologyScene"
          component={HistoryChronologyScene}
          schema={HistoryChronologySceneSchema}
          durationInFrames={150}
          {...videoDimensions}
          defaultProps={{
            headline: "CHRONICLE OF INDUSTRIAL EXPANSION",
            subtitle: "Key geopolitical inflection points from 1880 to 1914",
            events: [
              { year: "1882", title: "Triple Alliance Signed", description: "Secret agreement between Germany, Austria-Hungary, and Italy.", tag: "TREATY" },
              { year: "1898", title: "Naval Expansion Act", description: "Imperial fleet expansion triggers global naval arms race.", tag: "MILITARY" },
              { year: "1907", title: "Triple Entente Formed", description: "Britain, France, and Russia align against central European powers.", tag: "DIPLOMACY" },
              { year: "1914", title: "Sarajevo Crisis", description: "Assassination sparks chain reaction leading to World War I.", tag: "TURNING POINT" },
            ],
            activeYear: "1914",
            accentColor: "#B45309",
            dim: 0.12,
          }}
        />
      </Folder>

      {/* 6. Vox Investigative Journalism */}
      <Folder name="Vox-Investigative-Journalism">
        <Composition
          id="VoxSplitScreenScene"
          component={VoxSplitScreenScene}
          schema={VoxSplitScreenSceneSchema}
          durationInFrames={150}
          {...videoDimensions}
          defaultProps={{
            headline: "HOW WE GOT HERE: THE INFRASTRUCTURE GAP",
            subhead: "Investigating two decades of policy vs reality",
            leftTitle: "1990: PROMISED CAPEX",
            leftDetail: "Federal projections pledged $400B toward high-speed regional rail networks.",
            leftStat: "$400 BILLION",
            leftColor: "#38BDF8",
            rightTitle: "2024: ACTUAL BUILT",
            rightDetail: "Only 18% of projected corridor miles were completed due to environmental red tape.",
            rightStat: "18% COMPLETED",
            rightColor: "#EF4444",
            source: "DATA SOURCE: DEPT OF TRANSPORTATION & GAO REPORTS",
            accentColor: "#FACC15",
          }}
        />
        <Composition
          id="VoxKeyStatScene"
          component={VoxKeyStatScene}
          schema={VoxKeyStatSceneSchema}
          durationInFrames={150}
          {...videoDimensions}
          defaultProps={{
            headline: "GLOBAL ENERGY CRISIS",
            tag: "KEY FINDING",
            mainStat: "74%",
            statLabel: "of industrial supply chains disrupted by geopolitical embargoes",
            supportingPoints: [
              { label: "Estimated loss", value: "$1.4 Trillion", trend: "down" },
              { label: "Affected countries", value: "48 Nations", trend: "neutral" },
              { label: "Recovery timeframe", value: "24-36 Months", trend: "neutral" },
            ],
            source: "VOX INVESTIGATIVE DATABASE / WORLD BANK 2024 REPORT",
            accentColor: "#FACC15",
          }}
        />
      </Folder>
      {/* Wireless Network Visualization Archetypes */}
      
        <Composition
          id="AgentSimulationScene"
          component={AgentSimulationScene}
          schema={AgentSimulationScenePropsSchema}
          durationInFrames={180}
          {...videoDimensions}
          defaultProps={createCiv50MinecraftPreset()}
        />

<Folder name="Wireless-Traffic-Archetypes">
        <Composition
          id="WirelessNetworkScene"
          component={WirelessNetworkScene}
          schema={WirelessScenePropsSchema}
          durationInFrames={900}
          {...videoDimensions}
          defaultProps={createWirelessCoexistenceMasterPreset()}
        />
        <Composition
          id="WifiAssociationScene"
          component={WirelessNetworkScene}
          schema={WirelessScenePropsSchema}
          durationInFrames={300}
          {...videoDimensions}
          defaultProps={createWifiAssociationPreset()}
        />
        <Composition
          id="Wifi7MloStrScene"
          component={WirelessNetworkScene}
          schema={WirelessScenePropsSchema}
          durationInFrames={180}
          {...videoDimensions}
          defaultProps={createWifi7MloPreset("str")}
        />
        <Composition
          id="Wifi7MloeMlsrScene"
          component={WirelessNetworkScene}
          schema={WirelessScenePropsSchema}
          durationInFrames={180}
          {...videoDimensions}
          defaultProps={createWifi7MloPreset("emlsr")}
        />
        <Composition
          id="BleLifecycleScene"
          component={WirelessNetworkScene}
          schema={WirelessScenePropsSchema}
          durationInFrames={210}
          {...videoDimensions}
          defaultProps={createBleLifecyclePreset()}
        />
        <Composition
          id="WirelessCoexistenceScene"
          component={WirelessNetworkScene}
          schema={WirelessScenePropsSchema}
          durationInFrames={900}
          {...videoDimensions}
          defaultProps={createWirelessCoexistenceMasterPreset()}
        />
      </Folder>

      <Folder name="RVE-100-Percent-Remotion-Templates">
        <Composition
          id="RveBarChartScene"
          component={RveBarChartScene}
          schema={RveBarChartSceneSchema}
          durationInFrames={150}
          {...videoDimensions}
          defaultProps={{
            bgSrc: "",
            dim: 0.5,
            accentColor: "#38BDF8",
            bgVariant: "grid-pulse",
            badge: "DATA BREAKDOWN",
            title: "關鍵數據對比分佈",
            subtitle: "跨年度核心指標橫向對照",
            source: "SYSTEM TELEMETRY",
            bars: [
              { label: "項目 A", value: 45, displayValue: "45", color: "" },
              { label: "項目 B", value: 78, displayValue: "78", color: "" },
              { label: "項目 C", value: 62, displayValue: "62", color: "" },
              { label: "項目 D", value: 92, displayValue: "92", color: "" },
            ],
          }}
        />
        <Composition
          id="RveTrendLineScene"
          component={RveTrendLineScene}
          schema={RveTrendLineSceneSchema}
          durationInFrames={150}
          {...videoDimensions}
          defaultProps={{
            bgSrc: "",
            dim: 0.5,
            accentColor: "#14B8A6",
            bgVariant: "grid-pulse",
            badge: "GROWTH TRAJECTORY",
            title: "長期趨勢演進曲線",
            subtitle: "結構性增長軌跡與拐點",
            highlightStat: "+268%",
            highlightLabel: "區間累積成長",
            source: "LONGITUDINAL DATA",
            points: [
              { label: "2020", value: 25, note: "" },
              { label: "2021", value: 42, note: "" },
              { label: "2022", value: 58, note: "" },
              { label: "2023", value: 74, note: "" },
              { label: "2024", value: 92, note: "關鍵突破" },
            ],
          }}
        />
        <Composition
          id="RveDonutChartScene"
          component={RveDonutChartScene}
          schema={RveDonutChartSceneSchema}
          durationInFrames={150}
          {...videoDimensions}
          defaultProps={{
            bgSrc: "",
            dim: 0.5,
            accentColor: "#8B5CF6",
            bgVariant: "bokeh",
            badge: "COMPOSITION SHARE",
            title: "核心結構佔比解析",
            subtitle: "資源配置與關鍵權重分佈",
            centerValue: "78%",
            centerLabel: "核心佔比",
            source: "SHARE ANALYSIS",
            segments: [
              { label: "核心模組", value: 45, displayValue: "45%", color: "#38BDF8" },
              { label: "系統整合", value: 28, displayValue: "28%", color: "#8B5CF6" },
              { label: "基礎架構", value: 17, displayValue: "17%", color: "#14B8A6" },
              { label: "其他支出", value: 10, displayValue: "10%", color: "#F59E0B" },
            ],
          }}
        />
        <Composition
          id="RveComparisonBarScene"
          component={RveComparisonBarScene}
          schema={RveComparisonBarSceneSchema}
          durationInFrames={150}
          {...videoDimensions}
          defaultProps={{
            bgSrc: "",
            dim: 0.5,
            accentColor: "#F59E0B",
            bgVariant: "geometric",
            badge: "BEFORE VS AFTER",
            title: "關鍵效能前後對比",
            subtitle: "導入新機制前後的核心差距",
            beforeLabel: "改善前 (Before)",
            beforeValue: 34,
            beforeDisplay: "34%",
            beforeColor: "#EF4444",
            afterLabel: "改善後 (After)",
            afterValue: 89,
            afterDisplay: "89%",
            afterColor: "#38BDF8",
            takeaway: "核心效能指標獲得顯著躍升",
            source: "BENCHMARK REPORT",
          }}
        />
        <Composition
          id="RveProgressStepsScene"
          component={RveProgressStepsScene}
          schema={RveProgressStepsSceneSchema}
          durationInFrames={150}
          {...videoDimensions}
          defaultProps={{
            bgSrc: "",
            dim: 0.5,
            accentColor: "#06B6D4",
            bgVariant: "grid-pulse",
            badge: "EXECUTION ROADMAP",
            title: "多階段推進核心流程",
            subtitle: "四步驟循序落地的實戰路線",
            source: "PROCESS ARCHITECTURE",
            steps: [
              { label: "階段一：定義問題", detail: "釐清核心邊界條件與基準數據", tag: "STEP 01" },
              { label: "階段二：結構拆解", detail: "識別關鍵依賴與系統瓶頸", tag: "STEP 02" },
              { label: "階段三：方案驗證", detail: "小規模測試並量化實際效益", tag: "STEP 03" },
              { label: "階段四：全面落地", detail: "穩定擴展並持續監控指標", tag: "STEP 04" },
            ],
          }}
        />
        <Composition
          id="RveCardFlipScene"
          component={RveCardFlipScene}
          schema={RveCardFlipSceneSchema}
          durationInFrames={150}
          {...videoDimensions}
          defaultProps={{
            bgSrc: "",
            dim: 0.5,
            accentColor: "#A855F7",
            bgVariant: "gradient-shift",
            badge: "PERSPECTIVE SHIFT",
            title: "表象與底層真相翻轉",
            subtitle: "跳脫直覺誤區的關鍵視角",
            frontTag: "表面認知 · MYTH",
            frontTitle: "傳統直覺認知",
            frontBody: "只看單一表層指標，容易忽略結構性的系統瓶頸。",
            backTag: "底層真相 · REALITY",
            backTitle: "真實運作機制",
            backBody: "真正決定結果上限的，往往是最稀缺的關鍵依賴節點。",
            flipAtRatio: 0.42,
            source: "CRITICAL ANALYSIS",
          }}
        />
        <Composition
          id="RveImageComparisonScene"
          component={RveImageComparisonScene}
          schema={RveImageComparisonSceneSchema}
          durationInFrames={150}
          {...videoDimensions}
          defaultProps={{
            bgSrc: "",
            dim: 0.5,
            accentColor: "#22D3EE",
            bgVariant: "liquid",
            badge: "VISUAL COMPARISON",
            title: "前後視角對照驗證",
            subtitle: "實證影像與結構演化對照",
            beforeLabel: "BEFORE",
            beforeCaption: "既有狀態與基準對照",
            beforeImgSrc: "",
            afterLabel: "AFTER",
            afterCaption: "新階段架構與成果對照",
            afterImgSrc: "",
            source: "VISUAL AUDIT",
          }}
        />
        <Composition
          id="RveChapterTitleScene"
          component={RveChapterTitleScene}
          schema={RveChapterTitleSceneSchema}
          durationInFrames={150}
          {...videoDimensions}
          defaultProps={{
            bgSrc: "",
            dim: 0.55,
            accentColor: "#38BDF8",
            bgVariant: "bokeh",
            chapterLabel: "CHAPTER",
            chapterNumber: "01",
            title: "關鍵轉折起點",
            subtitle: "從歷史脈絡解析核心機制",
            source: "",
          }}
        />
      </Folder>

      <Folder name="Autopilot-Shorts">
        <Composition
          id="Wifi7MloShortAp01"
          component={Wifi7MloShortVideo}
          durationInFrames={WIFI7_MLO_SHORT_TOTAL_FRAMES}
          fps={30}
          width={1080}
          height={1920}
        />
        <Still
          id="Wifi7MloShortAp01Thumb"
          component={Wifi7MloShortThumbnail}
          width={1080}
          height={1920}
        />
        <Composition
          id="CubaAirstrikeShortAp02"
          component={CubaAirstrikeShortVideo}
          durationInFrames={CUBA_AIRSTRIKE_SHORT_TOTAL_FRAMES}
          fps={30}
          width={1080}
          height={1920}
        />
        <Still
          id="CubaAirstrikeShortAp02Thumb"
          component={CubaAirstrikeShortThumbnail}
          width={1080}
          height={1920}
        />
        <Composition
          id="WifiFullbarsShortAp03"
          component={WifiFullbarsShortVideo}
          durationInFrames={WIFI_FULLBARS_SHORT_TOTAL_FRAMES}
          fps={30}
          width={1080}
          height={1920}
        />
        <Still
          id="WifiFullbarsShortAp03Thumb"
          component={WifiFullbarsShortThumbnail}
          width={1080}
          height={1920}
        />
        <Composition
          id="Bt7HdtShortAp04"
          component={Bt7HdtShortVideo}
          durationInFrames={BT7_HDT_SHORT_TOTAL_FRAMES}
          fps={30}
          width={1080}
          height={1920}
        />
        <Still
          id="Bt7HdtShortAp04Thumb"
          component={Bt7HdtShortThumbnail}
          width={1080}
          height={1920}
        />
      </Folder>

      <Folder name="Miniature-Vignette">
        <Composition
          id="MiniatureWifiVignette"
          component={MiniatureWifiVignette}
          durationInFrames={300}
          {...videoDimensions}
        />
      </Folder>

      <Folder name="RVE-Community-Templates">
        {RVE_TEMPLATE_REGISTRY.map(({ id, component: Component }) => (
          <Composition
            key={id}
            id={id}
            component={Component}
            durationInFrames={150}
            {...videoDimensions}
            defaultProps={{}}
          />
        ))}
      </Folder>


    </>
  );
};
