import React from "react";
import {
  AbsoluteFill,
  Audio,
  Img,
  Loop,
  OffthreadVideo,
  Sequence,
  interpolate,
  spring,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import { z } from "zod";
import { WorldChoroplethMap, MapMode } from "../military-spending/components/WorldChoroplethMap";
import { FONT_MONO, FONT_SANS, LAYOUT } from "../military-spending/theme";

const DataItemSchema = z.object({
  label: z.string(),
  value: z.number(),
  displayValue: z.string(),
  note: z.string().optional(),
  highlight: z.boolean().optional(),
});

const KpiCardSchema = z.object({
  value: z.string(),
  label: z.string(),
  sub: z.string().optional(),
  color: z.string().optional(),
});

const StepCardSchema = z.object({
  step: z.string(),
  title: z.string(),
  desc: z.string(),
  color: z.string().optional(),
});

const SceneSpecSchema = z.object({
  id: z.string(),
  chapterLabel: z.string().optional(),
  eyebrow: z.string(),
  title: z.string(),
  badgeText: z.string().optional(),
  accentColor: z.string().optional(),
  archetype: z.enum([
    "world_map",
    "kpi_dashboard",
    "bar_ranking",
    "iceberg_ledger",
    "cliff_distribution",
    "step_architecture",
    "synthesis_matrix",
  ]),
  narration: z.string(),
  startFrame: z.number(),
  durationInFrames: z.number(),
  mapMode: z.enum(["neutral", "total", "gdp", "perCapita", "noArmy"]).optional(),
  focusIso: z.string().nullable().optional(),
  kpis: z.array(KpiCardSchema).optional(),
  bars: z.array(DataItemSchema).optional(),
  steps: z.array(StepCardSchema).optional(),
  calloutTitle: z.string().optional(),
  calloutBody: z.string().optional(),
  sourceFooter: z.string().optional(),
});

const SubtitleEntrySchema = z.object({
  text: z.string(),
  startFrame: z.number(),
  endFrame: z.number(),
});

export const DataJournalismVideoSchema = z.object({
  title: z.string(),
  style: z.object({
    bg: z.string().default("#080B10"),
    surface: z.string().default("#111722"),
    primaryAccent: z.string().default("#F97316"),
    secondaryAccent: z.string().default("#3B82F6"),
    dangerAccent: z.string().default("#EF4444"),
    emeraldAccent: z.string().default("#10B981"),
    referenceLabel: z.string().default("進壘點・暗黑數據戰情室"),
  }),
  audio: z.object({
    narrationSrc: z.string().optional(),
    bgmSrc: z.string().optional(),
    bgmVolume: z.number().default(0.16),
    whooshSrc: z.string().optional(),
  }),
  avatar: z.object({
    enabled: z.boolean().default(false),
    src: z.string().optional(),
    isVideo: z.boolean().default(false),
    lipSynced: z.boolean().default(false),
    name: z.string().optional(),
    placement: z.enum(["fullscreen_to_pip", "bottom_right", "bottom_left", "intro_outro", "full"]).default("fullscreen_to_pip"),
    sizePct: z.number().default(22),
    shape: z.enum(["circle", "rounded"]).default("circle"),
    fullscreenSec: z.number().default(6),
    pipSec: z.number().default(8),
    clipDurationFrames: z.number().optional(),
  }),
  scenes: z.array(SceneSpecSchema),
  subtitles: z.array(SubtitleEntrySchema),
});

export type DataJournalismVideoProps = z.infer<typeof DataJournalismVideoSchema>;
type SceneSpec = z.infer<typeof SceneSpecSchema>;

function resolveAsset(src?: string): string | undefined {
  if (!src) return undefined;
  if (src.startsWith("http://") || src.startsWith("https://") || src.startsWith("data:")) {
    return src;
  }
  return staticFile(src.replace(/^\/+/, ""));
}

const SceneRenderer: React.FC<{
  scene: SceneSpec;
  styleCfg: DataJournalismVideoProps["style"];
}> = ({ scene, styleCfg }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const accent = scene.accentColor || styleCfg.primaryAccent;
  const enter = spring({ frame, fps, config: { damping: 20, stiffness: 140 } });

  const bars = scene.bars && scene.bars.length > 0 ? scene.bars : [
    { label: "項目 A", value: 100, displayValue: "100", highlight: true, note: "核心指標" },
    { label: "項目 B", value: 64, displayValue: "64", note: "對照組" },
    { label: "項目 C", value: 38, displayValue: "38", note: "基準線" },
  ];
  const maxBar = Math.max(...bars.map((b) => Math.abs(b.value)), 1);

  const kpis = scene.kpis && scene.kpis.length > 0 ? scene.kpis : [
    { value: "01", label: scene.title.slice(0, 12), sub: scene.eyebrow, color: accent },
    { value: "02", label: "關鍵數據對比", sub: "多維度指標校準", color: styleCfg.secondaryAccent },
    { value: "03", label: "結構性結論", sub: "還原真實脈絡", color: styleCfg.emeraldAccent },
  ];

  const steps = scene.steps && scene.steps.length > 0 ? scene.steps : [
    { step: "STEP 01", title: "表層現象", desc: "單一指標容易造成的直覺誤判", color: styleCfg.primaryAccent },
    { step: "STEP 02", title: "結構拆解", desc: "引入分母與口徑對照還原全貌", color: styleCfg.secondaryAccent },
    { step: "STEP 03", title: "底層邏輯", desc: "建立跨維度的長期判斷框架", color: styleCfg.emeraldAccent },
  ];

  return (
    <AbsoluteFill style={{ backgroundColor: styleCfg.bg }}>
      {/* Tactical grid + vignette */}
      <div
        style={{
          position: "absolute",
          inset: 0,
          backgroundImage:
            "linear-gradient(to right, rgba(148,163,184,0.035) 1px, transparent 1px), linear-gradient(to bottom, rgba(148,163,184,0.035) 1px, transparent 1px)",
          backgroundSize: "64px 64px",
        }}
      />
      <div
        style={{
          position: "absolute",
          inset: 0,
          background: `radial-gradient(ellipse 70% 55% at 75% 18%, ${accent}14 0%, transparent 65%), radial-gradient(ellipse 85% 85% at 50% 50%, transparent 55%, rgba(0,0,0,0.62) 100%)`,
        }}
      />

      {/* Scene Header */}
      <div
        style={{
          position: "absolute",
          top: LAYOUT.headerTop,
          left: LAYOUT.padX,
          right: LAYOUT.padX,
          display: "flex",
          justifyContent: "space-between",
          alignItems: "flex-start",
          opacity: enter,
          transform: `translateY(${interpolate(enter, [0, 1], [14, 0])}px)`,
        }}
      >
        <div style={{ maxWidth: 1360 }}>
          <div style={{ fontFamily: FONT_MONO, fontSize: 17, color: "#64748B", marginBottom: 8 }}>
            {scene.eyebrow}
          </div>
          <div
            style={{
              fontFamily: FONT_SANS,
              fontSize: 42,
              fontWeight: 800,
              lineHeight: 1.18,
              color: "#F8FAFC",
            }}
          >
            {scene.title}
          </div>
        </div>
        {scene.badgeText && (
          <div
            style={{
              display: "flex",
              alignItems: "center",
              gap: 10,
              padding: "10px 20px",
              borderRadius: 8,
              backgroundColor: `${accent}18`,
              border: `1.5px solid ${accent}70`,
              marginTop: 10,
            }}
          >
            <div style={{ width: 9, height: 9, borderRadius: "50%", backgroundColor: accent }} />
            <span style={{ fontFamily: FONT_SANS, fontSize: 18, fontWeight: 700, color: "#F8FAFC" }}>
              {scene.badgeText}
            </span>
          </div>
        )}
      </div>

      {/* Main Content Stage */}
      <div
        style={{
          position: "absolute",
          top: 192,
          left: LAYOUT.padX,
          right: LAYOUT.padX,
          bottom: 150,
          display: "flex",
          flexDirection: "column",
          gap: 22,
        }}
      >
        {scene.archetype === "world_map" && (
          <>
            <div
              style={{
                flex: 1,
                backgroundColor: "rgba(13,18,26,0.8)",
                border: "1.5px solid #1E293B",
                borderRadius: 14,
                display: "flex",
                alignItems: "center",
                justifyContent: "center",
                overflow: "hidden",
              }}
            >
              <WorldChoroplethMap
                width={1140}
                height={475}
                mode={(scene.mapMode || "total") as MapMode}
                focusIso={scene.focusIso ?? null}
              />
            </div>
            <div style={{ display: "grid", gridTemplateColumns: `repeat(${Math.min(3, kpis.length)}, 1fr)`, gap: 22 }}>
              {kpis.slice(0, 3).map((k, idx) => (
                <div
                  key={idx}
                  style={{
                    backgroundColor: styleCfg.surface,
                    border: `1.5px solid ${(k.color || accent)}66`,
                    borderTop: `4px solid ${k.color || accent}`,
                    borderRadius: 12,
                    padding: "18px 24px",
                    display: "flex",
                    justifyContent: "space-between",
                    alignItems: "center",
                  }}
                >
                  <div>
                    <div style={{ fontFamily: FONT_SANS, fontSize: 22, fontWeight: 800, color: "#F8FAFC" }}>{k.label}</div>
                    {k.sub && <div style={{ fontFamily: FONT_SANS, fontSize: 15, color: "#94A3B8", marginTop: 4 }}>{k.sub}</div>}
                  </div>
                  <div style={{ fontFamily: FONT_MONO, fontSize: 34, fontWeight: 800, color: k.color || accent }}>{k.value}</div>
                </div>
              ))}
            </div>
          </>
        )}

        {scene.archetype === "kpi_dashboard" && (
          <>
            <div style={{ display: "grid", gridTemplateColumns: `repeat(${Math.min(3, kpis.length)}, 1fr)`, gap: 26 }}>
              {kpis.slice(0, 3).map((k, idx) => {
                const p = spring({ frame: Math.max(0, frame - idx * 10), fps, config: { damping: 18, stiffness: 135 } });
                const col = k.color || (idx === 0 ? accent : idx === 1 ? styleCfg.dangerAccent : styleCfg.secondaryAccent);
                return (
                  <div
                    key={idx}
                    style={{
                      backgroundColor: styleCfg.surface,
                      border: `1.5px solid ${col}66`,
                      borderRadius: 14,
                      padding: "32px 30px",
                      opacity: p,
                      transform: `translateY(${interpolate(p, [0, 1], [22, 0])}px)`,
                    }}
                  >
                    <div style={{ fontFamily: FONT_MONO, fontSize: 56, fontWeight: 800, color: col }}>{k.value}</div>
                    <div style={{ fontFamily: FONT_SANS, fontSize: 24, fontWeight: 700, color: "#F8FAFC", marginTop: 14 }}>{k.label}</div>
                    {k.sub && <div style={{ fontFamily: FONT_SANS, fontSize: 16, color: "#94A3B8", marginTop: 6 }}>{k.sub}</div>}
                  </div>
                );
              })}
            </div>
            {scene.calloutTitle && (
              <div
                style={{
                  backgroundColor: styleCfg.surface,
                  borderLeft: `5px solid ${accent}`,
                  borderRadius: 12,
                  padding: "26px 32px",
                  marginTop: 8,
                }}
              >
                <div style={{ fontFamily: FONT_SANS, fontSize: 26, fontWeight: 800, color: "#F8FAFC" }}>{scene.calloutTitle}</div>
                {scene.calloutBody && (
                  <div style={{ fontFamily: FONT_SANS, fontSize: 18, color: "#94A3B8", marginTop: 8, lineHeight: 1.5 }}>
                    {scene.calloutBody}
                  </div>
                )}
              </div>
            )}
          </>
        )}

        {(scene.archetype === "bar_ranking" || scene.archetype === "cliff_distribution") && (
          <div
            style={{
              flex: 1,
              backgroundColor: styleCfg.surface,
              border: "1.5px solid #1E293B",
              borderRadius: 14,
              padding: "30px 36px",
              display: "flex",
              flexDirection: "column",
              justifyContent: "space-between",
            }}
          >
            <div style={{ display: "flex", flexDirection: "column", gap: 20 }}>
              {bars.slice(0, 6).map((b, idx) => {
                const p = spring({ frame: Math.max(0, frame - idx * 7), fps, config: { damping: 20, stiffness: 125 } });
                const col = b.highlight ? accent : idx === 1 ? styleCfg.secondaryAccent : "#475569";
                return (
                  <div
                    key={idx}
                    style={{
                      display: "grid",
                      gridTemplateColumns: "180px 1fr 200px 260px",
                      alignItems: "center",
                      gap: 18,
                    }}
                  >
                    <div style={{ fontFamily: FONT_SANS, fontSize: 24, fontWeight: 800, color: b.highlight ? "#F8FAFC" : "#CBD5E1" }}>
                      {b.label}
                    </div>
                    <div style={{ height: 40, backgroundColor: "rgba(255,255,255,0.04)", borderRadius: 6, overflow: "hidden" }}>
                      <div
                        style={{
                          height: "100%",
                          width: `${(Math.abs(b.value) / maxBar) * 100 * p}%`,
                          backgroundColor: col,
                          borderRadius: 6,
                        }}
                      />
                    </div>
                    <div style={{ fontFamily: FONT_MONO, fontSize: 26, fontWeight: 800, color: col, textAlign: "right" }}>
                      {b.displayValue}
                    </div>
                    <div style={{ fontFamily: FONT_SANS, fontSize: 16, color: "#94A3B8", textAlign: "right" }}>
                      {b.note || ""}
                    </div>
                  </div>
                );
              })}
            </div>
            {scene.calloutTitle && (
              <div
                style={{
                  marginTop: 18,
                  padding: "18px 24px",
                  borderRadius: 10,
                  backgroundColor: `${accent}16`,
                  border: `1px solid ${accent}66`,
                  display: "flex",
                  justifyContent: "space-between",
                  alignItems: "center",
                }}
              >
                <div style={{ fontFamily: FONT_SANS, fontSize: 22, fontWeight: 800, color: "#F8FAFC" }}>{scene.calloutTitle}</div>
                <div style={{ fontFamily: FONT_SANS, fontSize: 16, color: "#CBD5E1" }}>{scene.calloutBody}</div>
              </div>
            )}
          </div>
        )}

        {(scene.archetype === "iceberg_ledger" || scene.archetype === "step_architecture" || scene.archetype === "synthesis_matrix") && (
          <div style={{ flex: 1, display: "flex", flexDirection: "column", gap: 24, justifyContent: "center" }}>
            <div style={{ display: "grid", gridTemplateColumns: `repeat(${Math.min(3, steps.length)}, 1fr)`, gap: 24 }}>
              {steps.slice(0, 3).map((s, idx) => {
                const p = spring({ frame: Math.max(0, frame - idx * 9), fps, config: { damping: 18, stiffness: 130 } });
                const col = s.color || (idx === 0 ? accent : idx === 1 ? styleCfg.secondaryAccent : styleCfg.emeraldAccent);
                return (
                  <div
                    key={idx}
                    style={{
                      backgroundColor: styleCfg.surface,
                      border: `1.5px solid ${col}66`,
                      borderTop: `4px solid ${col}`,
                      borderRadius: 14,
                      padding: "28px 28px",
                      opacity: p,
                      transform: `translateY(${interpolate(p, [0, 1], [20, 0])}px)`,
                    }}
                  >
                    <div style={{ fontFamily: FONT_MONO, fontSize: 15, fontWeight: 800, color: col }}>{s.step}</div>
                    <div style={{ fontFamily: FONT_SANS, fontSize: 28, fontWeight: 800, color: "#F8FAFC", marginTop: 10 }}>{s.title}</div>
                    <div style={{ fontFamily: FONT_SANS, fontSize: 17, color: "#94A3B8", marginTop: 10, lineHeight: 1.5 }}>{s.desc}</div>
                  </div>
                );
              })}
            </div>
            {scene.calloutTitle && (
              <div
                style={{
                  backgroundColor: styleCfg.surface,
                  border: `1.5px solid ${accent}55`,
                  borderRadius: 14,
                  padding: "24px 30px",
                }}
              >
                <div style={{ fontFamily: FONT_SANS, fontSize: 24, fontWeight: 800, color: "#F8FAFC" }}>{scene.calloutTitle}</div>
                {scene.calloutBody && (
                  <div style={{ fontFamily: FONT_SANS, fontSize: 17, color: "#94A3B8", marginTop: 8 }}>{scene.calloutBody}</div>
                )}
              </div>
            )}
          </div>
        )}
      </div>
    </AbsoluteFill>
  );
};

export const DataJournalismVideo: React.FC<DataJournalismVideoProps> = (props) => {
  const frame = useCurrentFrame();
  const { durationInFrames, fps } = useVideoConfig();

  const activeScene =
    props.scenes.find((s) => frame >= s.startFrame && frame < s.startFrame + s.durationInFrames) ??
    props.scenes[props.scenes.length - 1];

  const activeSub = props.subtitles.find((s) => frame >= s.startFrame && frame <= s.endFrame + 4);

  const narrationSrc = resolveAsset(props.audio.narrationSrc);
  const bgmSrc = resolveAsset(props.audio.bgmSrc);
  const whooshSrc = resolveAsset(props.audio.whooshSrc);
  const avatarSrc = resolveAsset(props.avatar.src);

  const placement = props.avatar.placement || "fullscreen_to_pip";
  const fullscreenFrames = Math.max(30, Math.round((props.avatar.fullscreenSec || 6) * fps));
  const pipDurationFrames = Math.max(45, Math.round((props.avatar.pipSec || 8) * fps));
  const introTotalFrames =
    props.avatar.clipDurationFrames && props.avatar.clipDurationFrames > 0
      ? props.avatar.clipDurationFrames
      : fullscreenFrames + pipDurationFrames;

  const showAvatarNow = (() => {
    if (!props.avatar.enabled || !avatarSrc) return false;
    if (placement === "fullscreen_to_pip") {
      return frame < introTotalFrames;
    }
    if (placement === "intro_outro") {
      const firstEnd = props.scenes[0]?.durationInFrames ?? introTotalFrames;
      const lastStart = props.scenes[props.scenes.length - 1]?.startFrame ?? durationInFrames - 300;
      return frame < firstEnd || frame >= lastStart;
    }
    return true;
  })();

  const avatarPx = Math.round((LAYOUT.width * (props.avatar.sizePct || 22)) / 100);
  const pipH = props.avatar.shape === "circle" ? avatarPx : Math.round(avatarPx * 1.12);
  const avatarOnLeft = placement === "bottom_left";
  const pipLeft = avatarOnLeft ? 48 : LAYOUT.width - avatarPx - 48;
  const pipTop = LAYOUT.height - pipH - 122;

  // Smooth spring morph from Fullscreen (1920x1080) -> PiP corner window with zero video cut
  const shrinkProgress =
    placement === "fullscreen_to_pip"
      ? spring({
          frame: Math.max(0, frame - fullscreenFrames),
          fps,
          config: { damping: 20, stiffness: 110, mass: 0.9 },
        })
      : 1;

  const avatarWidth = interpolate(shrinkProgress, [0, 1], [LAYOUT.width, avatarPx]);
  const avatarHeight = interpolate(shrinkProgress, [0, 1], [LAYOUT.height, pipH]);
  const avatarLeft = interpolate(shrinkProgress, [0, 1], [0, pipLeft]);
  const avatarTop = interpolate(shrinkProgress, [0, 1], [0, pipTop]);
  const targetRadius = props.avatar.shape === "circle" ? avatarPx / 2 : 16;
  const avatarRadius = interpolate(shrinkProgress, [0, 1], [0, targetRadius]);
  const avatarBorderWidth = interpolate(shrinkProgress, [0, 1], [0, 3]);

  // Smooth fade-out at the end of the fullscreen_to_pip window
  const avatarOpacity =
    placement === "fullscreen_to_pip"
      ? interpolate(
          frame,
          [0, 8, Math.max(12, introTotalFrames - 18), introTotalFrames],
          [0, 1, 1, 0],
          { extrapolateLeft: "clamp", extrapolateRight: "clamp" }
        )
      : 1;

  const useLoop = props.avatar.isVideo && !props.avatar.lipSynced;

  return (
    <AbsoluteFill style={{ backgroundColor: props.style.bg }}>
      {narrationSrc && <Audio src={narrationSrc} volume={1.0} />}
      {bgmSrc && (
        <Audio
          src={bgmSrc}
          volume={(f) =>
            interpolate(
              f,
              [0, 35, Math.max(40, durationInFrames - 45), durationInFrames],
              [0, props.audio.bgmVolume, props.audio.bgmVolume, 0],
              { extrapolateLeft: "clamp", extrapolateRight: "clamp" }
            )
          }
        />
      )}
      {whooshSrc &&
        props.scenes.slice(1).map((sc) => (
          <Sequence key={`sfx-${sc.id}`} from={Math.max(0, sc.startFrame - 3)} durationInFrames={15}>
            <Audio src={whooshSrc} volume={0.35} />
          </Sequence>
        ))}

      {props.scenes.map((sc) => (
        <Sequence key={sc.id} from={sc.startFrame} durationInFrames={sc.durationInFrames}>
          <SceneRenderer scene={sc} styleCfg={props.style} />
        </Sequence>
      ))}

      {/* Lip-Synced Avatar Presenter Overlay (Fullscreen Kickoff -> Smooth PiP Morph -> Exit) */}
      {showAvatarNow && avatarSrc && (
        <div
          style={{
            position: "absolute",
            left: avatarLeft,
            top: avatarTop,
            width: avatarWidth,
            height: avatarHeight,
            borderRadius: avatarRadius,
            overflow: "hidden",
            border: `${avatarBorderWidth}px solid ${props.style.primaryAccent}`,
            boxShadow: shrinkProgress > 0.1 ? "0 16px 44px rgba(0,0,0,0.72)" : "none",
            backgroundColor: "#0B1018",
            opacity: avatarOpacity,
            zIndex: 45,
          }}
        >
          {props.avatar.isVideo ? (
            useLoop ? (
              <Loop durationInFrames={290}>
                <OffthreadVideo src={avatarSrc} muted style={{ width: "100%", height: "100%", objectFit: "cover" }} />
              </Loop>
            ) : (
              <OffthreadVideo src={avatarSrc} muted style={{ width: "100%", height: "100%", objectFit: "cover" }} />
            )
          ) : (
            <Img src={avatarSrc} style={{ width: "100%", height: "100%", objectFit: "cover" }} />
          )}
          {/* Subtle broadcast lower-third gradient during fullscreen kickoff */}
          {shrinkProgress < 0.5 && (
            <div
              style={{
                position: "absolute",
                left: 0,
                right: 0,
                bottom: 0,
                height: 220,
                background: "linear-gradient(to top, rgba(8,11,16,0.86) 0%, transparent 100%)",
                opacity: 1 - shrinkProgress * 2,
                pointerEvents: "none",
              }}
            />
          )}
          {props.avatar.name && (
            <div
              style={{
                position: "absolute",
                bottom: shrinkProgress < 0.5 ? 118 : 10,
                left: shrinkProgress < 0.5 ? LAYOUT.padX : 12,
                right: shrinkProgress < 0.5 ? undefined : 12,
                textAlign: shrinkProgress < 0.5 ? "left" : "center",
                padding: shrinkProgress < 0.5 ? "8px 18px" : "3px 8px",
                borderRadius: 8,
                backgroundColor: "rgba(8,11,16,0.82)",
                borderLeft: shrinkProgress < 0.5 ? `4px solid ${props.style.primaryAccent}` : "none",
                fontFamily: FONT_SANS,
                fontSize: shrinkProgress < 0.5 ? 20 : 13,
                fontWeight: 700,
                color: "#F8FAFC",
              }}
            >
              {props.avatar.name}
            </div>
          )}
        </div>
      )}

      {/* Top Progress Rail */}
      <div style={{ position: "absolute", top: 0, left: 0, right: 0, zIndex: 60 }}>
        <div style={{ height: 3, width: "100%", backgroundColor: "rgba(255,255,255,0.06)" }}>
          <div
            style={{
              height: "100%",
              width: `${Math.min(100, (frame / Math.max(1, durationInFrames)) * 100)}%`,
              backgroundColor: props.style.primaryAccent,
            }}
          />
        </div>
        {activeScene?.chapterLabel && (
          <div
            style={{
              position: "absolute",
              top: 12,
              right: LAYOUT.padX,
              fontFamily: FONT_MONO,
              fontSize: 13,
              letterSpacing: "0.08em",
              color: "#64748B",
            }}
          >
            {activeScene.chapterLabel}
          </div>
        )}
      </div>

      {/* Bottom Subtitle Strip */}
      {activeSub && (
        <div
          style={{
            position: "absolute",
            bottom: LAYOUT.subtitleBottom,
            left: 120,
            right: 120,
            display: "flex",
            justifyContent: "center",
            zIndex: 55,
          }}
        >
          <div
            style={{
              fontFamily: FONT_SANS,
              fontSize: 30,
              fontWeight: 700,
              color: "#FFFFFF",
              textAlign: "center",
              padding: "8px 26px",
              borderRadius: 10,
              backgroundColor: "rgba(8, 11, 16, 0.80)",
              textShadow: "0 2px 10px rgba(0,0,0,0.9)",
              maxWidth: 1580,
            }}
          >
            {activeSub.text}
          </div>
        </div>
      )}
    </AbsoluteFill>
  );
};
