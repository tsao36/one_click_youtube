import React, { useMemo } from "react";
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
import {
  ArtistCardSpec,
  K21CypherVideoProps,
  SegmentSpec,
  TurnSpec,
} from "./types";

function resolveAsset(src?: string | null): string | undefined {
  if (!src) return undefined;
  if (src.startsWith("http://") || src.startsWith("https://") || src.startsWith("data:")) {
    return src;
  }
  return staticFile(src.replace(/^\/+/, ""));
}

const FONT_SANS = "'OpenHuninn', 'PingFang TC', 'Microsoft JhengHei', sans-serif";
const FONT_SERIF = "'GenYoMin', 'Noto Serif TC', serif";

interface SubtitleChunk {
  text: string;
  startFrame: number;
  endFrame: number;
}

function splitTextIntoChunks(text: string, maxChars = 24): string[] {
  const cleaned = text.replace(/\s+/g, " ").trim();
  if (cleaned.length <= maxChars) return [cleaned];

  // Split along natural Chinese punctuation pauses
  const rawParts = cleaned
    .split(/(?<=[，。！？；、：])/)
    .map((s) => s.trim())
    .filter(Boolean);

  const chunks: string[] = [];
  let buf = "";
  for (const part of rawParts) {
    if (!buf) {
      buf = part;
    } else if ((buf + part).length <= maxChars) {
      buf += part;
    } else {
      chunks.push(buf);
      buf = part;
    }
  }
  if (buf) chunks.push(buf);

  // Hard-split any chunk that is still too long
  const finalChunks: string[] = [];
  for (const c of chunks) {
    if (c.length <= maxChars + 4) {
      finalChunks.push(c);
    } else {
      for (let i = 0; i < c.length; i += maxChars) {
        finalChunks.push(c.slice(i, i + maxChars));
      }
    }
  }
  return finalChunks;
}

function buildTurnChunks(turn: TurnSpec, segStartFrame: number): SubtitleChunk[] {
  const parts = splitTextIntoChunks(turn.text, 24);
  const totalChars = Math.max(1, parts.reduce((acc, s) => acc + s.length, 0));
  const absStart = segStartFrame + turn.startOffsetFrames;
  let cursor = absStart;
  return parts.map((p, idx) => {
    const isLast = idx === parts.length - 1;
    const span = isLast
      ? absStart + turn.durationFrames - cursor
      : Math.max(12, Math.round((p.length / totalChars) * turn.durationFrames));
    const chunk: SubtitleChunk = {
      text: p,
      startFrame: cursor,
      endFrame: cursor + span,
    };
    cursor += span;
    return chunk;
  });
}

const VinylBackdrop: React.FC<{ accent?: string }> = ({ accent = "#F59E0B" }) => {
  const frame = useCurrentFrame();
  const rot = (frame * 0.25) % 360;

  return (
    <AbsoluteFill
      style={{
        background:
          "radial-gradient(circle at 20% 18%, #221B15 0%, #111015 48%, #09090C 100%)",
        overflow: "hidden",
      }}
    >
      {/* Warm ambient glow */}
      <div
        style={{
          position: "absolute",
          top: -180,
          left: -140,
          width: 760,
          height: 760,
          borderRadius: "50%",
          background: `radial-gradient(circle, ${accent}24 0%, transparent 70%)`,
          filter: "blur(30px)",
        }}
      />
      <div
        style={{
          position: "absolute",
          bottom: -240,
          right: -120,
          width: 820,
          height: 820,
          borderRadius: "50%",
          background: "radial-gradient(circle, #FB71851E 0%, transparent 68%)",
          filter: "blur(36px)",
        }}
      />
      {/* Subtle rotating vinyl grooves */}
      <svg
        width="1100"
        height="1100"
        viewBox="0 0 1100 1100"
        style={{
          position: "absolute",
          right: -340,
          top: -120,
          opacity: 0.08,
          transform: `rotate(${rot}deg)`,
        }}
      >
        {[140, 200, 260, 320, 380, 440, 500].map((r) => (
          <circle
            key={r}
            cx="550"
            cy="550"
            r={r}
            fill="none"
            stroke="#FAF5EE"
            strokeWidth={r === 140 ? 3 : 1.2}
            strokeDasharray={r % 120 === 0 ? "18 10" : undefined}
          />
        ))}
      </svg>
      {/* Fine grid overlay */}
      <div
        style={{
          position: "absolute",
          inset: 0,
          backgroundImage:
            "linear-gradient(rgba(255,255,255,0.025) 1px, transparent 1px), linear-gradient(90deg, rgba(255,255,255,0.025) 1px, transparent 1px)",
          backgroundSize: "64px 64px",
        }}
      />
    </AbsoluteFill>
  );
};

const WaveformBars: React.FC<{ active: boolean; color: string }> = ({ active, color }) => {
  const frame = useCurrentFrame();
  const bars = [0.4, 0.8, 1.0, 0.7, 0.5];
  return (
    <div style={{ display: "flex", alignItems: "center", gap: 4, height: 22 }}>
      {bars.map((base, idx) => {
        const wave = active
          ? 0.35 + 0.65 * Math.abs(Math.sin(frame * 0.32 + idx * 1.15))
          : 0.22;
        return (
          <div
            key={idx}
            style={{
              width: 4,
              height: Math.round(20 * base * wave) + 4,
              borderRadius: 99,
              backgroundColor: active ? color : "rgba(255,255,255,0.28)",
            }}
          />
        );
      })}
    </div>
  );
};

const CharacterCard: React.FC<{
  name: string;
  subtitle: string;
  avatarSrc: string;
  loopVideoSrc?: string;
  loopFrames?: number;
  idleAvatarMode?: "still_photo" | "base_video_loop";
  activeLipSyncTurn?: TurnSpec | null;
  accent: string;
  active: boolean;
  compact?: boolean;
}> = ({
  name,
  subtitle,
  avatarSrc,
  loopVideoSrc,
  loopFrames,
  idleAvatarMode = "still_photo",
  activeLipSyncTurn,
  accent,
  active,
  compact = false,
}) => {
  const mediaStyle: React.CSSProperties = {
    width: "100%",
    height: "100%",
    objectFit: "cover",
    objectPosition: "center 20%",
    filter: active ? "contrast(1.03) saturate(1.06)" : "grayscale(18%) brightness(0.88)",
  };

  return (
    <div
      style={{
        position: "relative",
        borderRadius: compact ? 22 : 28,
        overflow: "hidden",
        background: "#16151C",
        border: active ? `3px solid ${accent}` : "1.5px solid rgba(255,255,255,0.12)",
        boxShadow: active
          ? `0 22px 60px -12px ${accent}55, 0 0 0 1px ${accent}33`
          : "0 14px 36px rgba(0,0,0,0.45)",
        transform: `scale(${active ? 1.025 : 0.975})`,
        opacity: active ? 1 : 0.72,
        height: compact ? "100%" : 660,
        flex: compact ? 1 : undefined,
        minHeight: compact ? 0 : undefined,
        width: "100%",
      }}
    >
      {active && activeLipSyncTurn?.lipSyncVideoSrc ? (
        <Sequence
          from={activeLipSyncTurn.startOffsetFrames}
          durationInFrames={activeLipSyncTurn.durationFrames}
          layout="none"
        >
          <OffthreadVideo
            src={resolveAsset(activeLipSyncTurn.lipSyncVideoSrc)!}
            muted
            style={mediaStyle}
          />
        </Sequence>
      ) : idleAvatarMode === "base_video_loop" && loopVideoSrc && loopFrames ? (
        <Loop durationInFrames={loopFrames} layout="none">
          <OffthreadVideo
            src={resolveAsset(loopVideoSrc)!}
            muted
            style={mediaStyle}
          />
        </Loop>
      ) : (
        <Img src={resolveAsset(avatarSrc)!} style={mediaStyle} />
      )}
      {/* Bottom gradient scrim */}
      <div
        style={{
          position: "absolute",
          inset: 0,
          background:
            "linear-gradient(180deg, rgba(10,10,14,0.08) 40%, rgba(10,10,14,0.88) 100%)",
        }}
      />

      {/* Top active mic badge */}
      {active && (
        <div
          style={{
            position: "absolute",
            top: 16,
            left: 16,
            display: "flex",
            alignItems: "center",
            gap: 8,
            padding: "6px 14px",
            borderRadius: 999,
            background: "rgba(13,12,16,0.82)",
            border: `1px solid ${accent}`,
          }}
        >
          <div
            style={{
              width: 8,
              height: 8,
              borderRadius: "50%",
              backgroundColor: accent,
            }}
          />
          <span
            style={{
              fontFamily: FONT_SANS,
              fontSize: 14,
              fontWeight: 700,
              letterSpacing: 1.2,
              color: "#FAF5EE",
            }}
          >
            ON MIC
          </span>
        </div>
      )}

      {/* Bottom identity + EQ */}
      <div
        style={{
          position: "absolute",
          left: 20,
          right: 20,
          bottom: 16,
          display: "flex",
          alignItems: "flex-end",
          justifyContent: "space-between",
          gap: 12,
        }}
      >
        <div>
          <div
            style={{
              fontFamily: FONT_SANS,
              fontSize: compact ? 26 : 36,
              fontWeight: 800,
              color: "#FAF5EE",
              lineHeight: 1.15,
            }}
          >
            {name}
          </div>
          <div
            style={{
              fontFamily: FONT_SANS,
              fontSize: compact ? 15 : 18,
              color: active ? accent : "rgba(250,245,238,0.72)",
              marginTop: 4,
              fontWeight: 600,
            }}
          >
            {subtitle}
          </div>
        </div>
        <WaveformBars active={active} color={accent} />
      </div>
    </div>
  );
};

function getActiveTurn(seg: SegmentSpec, localFrame: number): TurnSpec | null {
  for (const t of seg.turns) {
    if (localFrame >= t.startOffsetFrames && localFrame < t.startOffsetFrames + t.durationFrames) {
      return t;
    }
  }
  return null;
}

const DEFAULT_HOSTS = {
  tsao: { name: "嘻哈小曹", subtitle: "資深嘻哈聽眾 · 廠牌導遊", accent: "#F59E0B" },
  girl: { name: "Kelly", subtitle: "流行樂聽眾 · 好奇提問擔當", accent: "#FB7185" },
};

const IntroChatScene: React.FC<{
  seg: SegmentSpec;
  avatars: K21CypherVideoProps["avatars"];
  hosts: typeof DEFAULT_HOSTS;
  idleAvatarMode: "still_photo" | "base_video_loop";
  title?: string;
}> = ({ seg, avatars, hosts, idleAvatarMode, title }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const activeTurn = getActiveTurn(seg, frame);
  const activeSpeaker = activeTurn?.speaker ?? "tsao";

  const enter = spring({ frame, fps, config: { damping: 18, stiffness: 110 } });
  const headerY = interpolate(enter, [0, 1], [-24, 0]);

  return (
    <AbsoluteFill>
      <VinylBackdrop accent="#F59E0B" />
      <div
        style={{
          position: "relative",
          width: "100%",
          height: "100%",
          padding: "46px 86px 136px",
          display: "flex",
          flexDirection: "column",
          justifyContent: "space-between",
        }}
      >
        {/* Top studio header */}
        <div
          style={{
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
            transform: `translateY(${headerY}px)`,
            opacity: enter,
          }}
        >
          <div style={{ display: "flex", alignItems: "center", gap: 16 }}>
            <div
              style={{
                padding: "8px 18px",
                borderRadius: 999,
                background: "rgba(245,158,11,0.16)",
                border: "1px solid rgba(245,158,11,0.5)",
                color: "#FBBF24",
                fontFamily: FONT_SANS,
                fontSize: 17,
                fontWeight: 700,
                letterSpacing: 1.5,
              }}
            >
              KAO!INC. 21ST ANNIVERSARY
            </div>
            <div
              style={{
                fontFamily: FONT_SERIF,
                fontSize: 34,
                fontWeight: 700,
                color: "#FAF5EE",
                letterSpacing: 0.6,
              }}
            >
              {title || "顏社《K21 Cypher：饒舌歌》全陣容導覽"}
            </div>
          </div>

          <div
            style={{
              display: "flex",
              gap: 10,
              fontFamily: FONT_SANS,
              fontSize: 15,
              color: "rgba(250,245,238,0.78)",
            }}
          >
            {["12 位接力", "一鏡到底", "蛋堡編曲"].map((tag) => (
              <span
                key={tag}
                style={{
                  padding: "7px 14px",
                  borderRadius: 10,
                  background: "rgba(255,255,255,0.06)",
                  border: "1px solid rgba(255,255,255,0.12)",
                }}
              >
                {tag}
              </span>
            ))}
          </div>
        </div>

        {/* Side-by-side hosts */}
        <div
          style={{
            display: "grid",
            gridTemplateColumns: "1fr 1fr",
            gap: 44,
            alignItems: "center",
            flex: 1,
            marginTop: 28,
          }}
        >
          <CharacterCard
            name={hosts.tsao.name}
            subtitle={hosts.tsao.subtitle}
            avatarSrc={avatars.tsao}
            loopVideoSrc={avatars.tsaoLoop}
            loopFrames={avatars.tsaoLoopFrames}
            idleAvatarMode={idleAvatarMode}
            activeLipSyncTurn={activeTurn?.speaker === "tsao" ? activeTurn : null}
            accent={hosts.tsao.accent}
            active={activeSpeaker === "tsao"}
          />
          <CharacterCard
            name={hosts.girl.name}
            subtitle={hosts.girl.subtitle}
            avatarSrc={avatars.girl}
            loopVideoSrc={avatars.girlLoop}
            loopFrames={avatars.girlLoopFrames}
            idleAvatarMode={idleAvatarMode}
            activeLipSyncTurn={activeTurn?.speaker === "girl" ? activeTurn : null}
            accent={hosts.girl.accent}
            active={activeSpeaker === "girl"}
          />
        </div>
      </div>
    </AbsoluteFill>
  );
};

const MvClipScene: React.FC<{
  seg: SegmentSpec;
  mvCutMode?: "razor_hard" | "smooth_fade";
  mvStartFromFrames?: number;
}> = ({ seg, mvCutMode = "razor_hard", mvStartFromFrames = 7 }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const opacity =
    mvCutMode === "smooth_fade"
      ? Math.min(
          interpolate(frame, [0, 8], [0, 1], { extrapolateRight: "clamp" }),
          interpolate(
            frame,
            [seg.durationInFrames - 8, seg.durationInFrames],
            [1, 0],
            { extrapolateLeft: "clamp" }
          )
        )
      : 1;
  const cardSpring = spring({
    frame: Math.max(0, frame - 3),
    fps,
    config: { damping: 18, stiffness: 140 },
  });
  const cardX = interpolate(cardSpring, [0, 1], [-48, 0]);
  const progressPct = Math.min(100, (frame / Math.max(1, seg.durationInFrames)) * 100);
  const accent = seg.artist?.accent ?? "#F59E0B";

  return (
    <AbsoluteFill style={{ backgroundColor: "#000000", opacity }}>
      {seg.clipSrc && (
        <OffthreadVideo
          src={resolveAsset(seg.clipSrc)!}
          startFrom={mvStartFromFrames}
          muted
          style={{ width: "100%", height: "100%", objectFit: "cover" }}
        />
      )}

      {/* Subtle top-left NOW PLAYING badge */}
      <div
        style={{
          position: "absolute",
          top: 34,
          left: 42,
          display: "flex",
          alignItems: "center",
          gap: 12,
          padding: "10px 20px",
          borderRadius: 999,
          background: "rgba(10,10,14,0.88)",
          border: "1px solid rgba(255,255,255,0.16)",
        }}
      >
        <div
          style={{
            width: 10,
            height: 10,
            borderRadius: "50%",
            backgroundColor: "#EF4444",
            boxShadow: "0 0 10px #EF4444",
          }}
        />
        <span
          style={{
            fontFamily: FONT_SANS,
            fontSize: 17,
            fontWeight: 700,
            color: "#FAF5EE",
            letterSpacing: 0.8,
          }}
        >
          原片片段 · {seg.clipLabel || "K21 Cypher"}
        </span>
      </div>

      {/* Lower-third artist overlay (only during artist/Dela clips) */}
      {seg.artist && (
        <div
          style={{
            position: "absolute",
            left: 42,
            bottom: 42,
            transform: `translateX(${cardX}px)`,
            opacity: cardSpring,
            display: "flex",
            alignItems: "stretch",
            borderRadius: 18,
            overflow: "hidden",
            background: "rgba(12,12,16,0.88)",
            border: "1px solid rgba(255,255,255,0.14)",
          }}
        >
          <div style={{ width: 8, backgroundColor: accent }} />
          <div style={{ padding: "14px 24px" }}>
            <div style={{ display: "flex", alignItems: "baseline", gap: 12 }}>
              <span
                style={{
                  fontFamily: FONT_SANS,
                  fontSize: 16,
                  fontWeight: 800,
                  color: accent,
                  letterSpacing: 1.2,
                }}
              >
                {seg.artist.indexLabel}
              </span>
              <span
                style={{
                  fontFamily: FONT_SERIF,
                  fontSize: 32,
                  fontWeight: 700,
                  color: "#FAF5EE",
                }}
              >
                {seg.artist.nameZh}
              </span>
              <span
                style={{
                  fontFamily: FONT_SANS,
                  fontSize: 20,
                  color: "rgba(250,245,238,0.72)",
                  fontWeight: 600,
                }}
              >
                {seg.artist.nameEn}
              </span>
            </div>
            <div
              style={{
                fontFamily: FONT_SANS,
                fontSize: 17,
                color: "rgba(250,245,238,0.86)",
                marginTop: 4,
              }}
            >
              {seg.artist.role}
            </div>
          </div>
        </div>
      )}

      {/* Slim bottom progress line */}
      <div
        style={{
          position: "absolute",
          left: 0,
          right: 0,
          bottom: 0,
          height: 5,
          background: "rgba(255,255,255,0.15)",
        }}
      >
        <div
          style={{
            height: "100%",
            width: `${progressPct}%`,
            backgroundColor: accent,
          }}
        />
      </div>
    </AbsoluteFill>
  );
};

const CommentaryScene: React.FC<{
  seg: SegmentSpec;
  avatars: K21CypherVideoProps["avatars"];
  hosts: typeof DEFAULT_HOSTS;
  idleAvatarMode: "still_photo" | "base_video_loop";
}> = ({ seg, avatars, hosts, idleAvatarMode }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const artist = seg.artist!;
  const activeTurn = getActiveTurn(seg, frame);
  const activeSpeaker = activeTurn?.speaker ?? "girl";

  const photoScale = interpolate(frame, [0, seg.durationInFrames], [1.0, 1.06], {
    extrapolateRight: "clamp",
  });

  // Extract artist number 1..12 for progress dots
  const numMatch = artist.indexLabel.match(/^(\d{2})/);
  const activeIdx = numMatch ? parseInt(numMatch[1], 10) : 13;

  return (
    <AbsoluteFill>
      <VinylBackdrop accent={artist.accent} />
      <div
        style={{
          position: "relative",
          width: "100%",
          height: "100%",
          padding: "40px 72px 138px",
          display: "flex",
          flexDirection: "column",
          justifyContent: "space-between",
        }}
      >
        {/* Top bar with 12-artist progress */}
        <div
          style={{
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
          }}
        >
          <div style={{ display: "flex", alignItems: "center", gap: 14 }}>
            <span
              style={{
                padding: "6px 14px",
                borderRadius: 999,
                background: `${artist.accent}24`,
                border: `1px solid ${artist.accent}`,
                fontFamily: FONT_SANS,
                fontSize: 16,
                fontWeight: 800,
                color: artist.accent,
                letterSpacing: 1.2,
              }}
            >
              {artist.indexLabel}
            </span>
            <span
              style={{
                fontFamily: FONT_SANS,
                fontSize: 20,
                fontWeight: 700,
                color: "rgba(250,245,238,0.85)",
              }}
            >
              顏社 K21 CYPHER 點名導覽
            </span>
          </div>

          <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
            {Array.from({ length: 12 }, (_, i) => {
              const n = i + 1;
              const isCurrent = n === activeIdx;
              const isDone = n < activeIdx;
              return (
                <div
                  key={n}
                  style={{
                    width: isCurrent ? 34 : 16,
                    height: 8,
                    borderRadius: 99,
                    backgroundColor: isCurrent
                      ? artist.accent
                      : isDone
                      ? "rgba(250,245,238,0.58)"
                      : "rgba(255,255,255,0.16)",
                  }}
                />
              );
            })}
          </div>
        </div>

        {/* Main split stage: Artist Photo Card (left) + Dual Hosts (right) */}
        <div
          style={{
            display: "grid",
            gridTemplateColumns: "1.48fr 0.92fr",
            gap: 36,
            alignItems: "stretch",
            flex: 1,
            marginTop: 22,
          }}
        >
          {/* Left: Collector Artist Photo Card */}
          <div
            style={{
              position: "relative",
              borderRadius: 28,
              overflow: "hidden",
              background: "#15141B",
              border: `2px solid ${artist.accent}88`,
              boxShadow: `0 28px 70px -16px rgba(0,0,0,0.7), 0 0 0 1px rgba(255,255,255,0.08)`,
              display: "flex",
              flexDirection: "column",
            }}
          >
            <div style={{ position: "relative", flex: 1, overflow: "hidden" }}>
              <Img
                src={resolveAsset(artist.photoSrc)!}
                style={{
                  width: "100%",
                  height: "100%",
                  objectFit: "cover",
                  transform: `scale(${photoScale})`,
                }}
              />
              <div
                style={{
                  position: "absolute",
                  inset: 0,
                  background:
                    "linear-gradient(180deg, rgba(13,12,16,0.05) 48%, rgba(13,12,16,0.94) 100%)",
                }}
              />
              {/* Bottom info on the photo card */}
              <div
                style={{
                  position: "absolute",
                  left: 34,
                  right: 34,
                  bottom: 28,
                }}
              >
                <div style={{ display: "flex", alignItems: "baseline", gap: 16 }}>
                  <div
                    style={{
                      fontFamily: FONT_SERIF,
                      fontSize: 54,
                      fontWeight: 700,
                      color: "#FAF5EE",
                      lineHeight: 1.08,
                    }}
                  >
                    {artist.nameZh}
                  </div>
                  <div
                    style={{
                      fontFamily: FONT_SANS,
                      fontSize: 24,
                      fontWeight: 700,
                      color: artist.accent,
                    }}
                  >
                    {artist.nameEn}
                  </div>
                </div>
                <div
                  style={{
                    fontFamily: FONT_SANS,
                    fontSize: 21,
                    color: "rgba(250,245,238,0.86)",
                    marginTop: 8,
                    fontWeight: 600,
                  }}
                >
                  {artist.role}
                </div>
                <div style={{ display: "flex", flexWrap: "wrap", gap: 10, marginTop: 14 }}>
                  {artist.badges.map((b, idx) => {
                    const tagPop = spring({
                      frame: Math.max(0, frame - 8 - idx * 5),
                      fps,
                      config: { damping: 16, stiffness: 140 },
                    });
                    return (
                      <span
                        key={b}
                        style={{
                          padding: "7px 16px",
                          borderRadius: 999,
                          background: "rgba(13,12,16,0.78)",
                          border: `1px solid ${artist.accent}80`,
                          color: "#FAF5EE",
                          fontFamily: FONT_SANS,
                          fontSize: 16,
                          fontWeight: 700,
                          transform: `scale(${tagPop})`,
                          opacity: tagPop,
                        }}
                      >
                        # {b}
                      </span>
                    );
                  })}
                </div>
              </div>
            </div>
          </div>

          {/* Right: Stacked Dual Hosts */}
          <div
            style={{
              display: "flex",
              flexDirection: "column",
              justifyContent: "space-between",
              gap: 24,
            }}
          >
            <CharacterCard
              name={hosts.tsao.name}
              subtitle="導覽講解中"
              avatarSrc={avatars.tsao}
              loopVideoSrc={avatars.tsaoLoop}
              loopFrames={avatars.tsaoLoopFrames}
              idleAvatarMode={idleAvatarMode}
              activeLipSyncTurn={activeTurn?.speaker === "tsao" ? activeTurn : null}
              accent={hosts.tsao.accent}
              active={activeSpeaker === "tsao"}
              compact
            />
            <CharacterCard
              name={hosts.girl.name}
              subtitle="現場反應 & 吐槽"
              avatarSrc={avatars.girl}
              loopVideoSrc={avatars.girlLoop}
              loopFrames={avatars.girlLoopFrames}
              idleAvatarMode={idleAvatarMode}
              activeLipSyncTurn={activeTurn?.speaker === "girl" ? activeTurn : null}
              accent={hosts.girl.accent}
              active={activeSpeaker === "girl"}
              compact
            />
          </div>
        </div>
      </div>
    </AbsoluteFill>
  );
};

const OutroCtaScene: React.FC<{
  roster: ArtistCardSpec[];
  hosts: typeof DEFAULT_HOSTS;
  ctaHeadline?: string;
  ctaSubline?: string;
  sourceUrl?: string;
}> = ({ roster, hosts, ctaHeadline, ctaSubline, sourceUrl }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const fadeOut = interpolate(frame, [96, 120], [1, 0.85], { extrapolateLeft: "clamp" });

  return (
    <AbsoluteFill style={{ opacity: fadeOut }}>
      <VinylBackdrop accent="#F59E0B" />
      {/* 4x3 background mosaic of all 12 artists */}
      <div
        style={{
          position: "absolute",
          inset: 36,
          display: "grid",
          gridTemplateColumns: "repeat(4, 1fr)",
          gridTemplateRows: "repeat(3, 1fr)",
          gap: 14,
          opacity: 0.48,
        }}
      >
        {roster.map((a, idx) => {
          const pop = spring({
            frame: Math.max(0, frame - idx * 2),
            fps,
            config: { damping: 18, stiffness: 120 },
          });
          return (
            <div
              key={a.indexLabel}
              style={{
                position: "relative",
                borderRadius: 16,
                overflow: "hidden",
                border: "1px solid rgba(255,255,255,0.12)",
                transform: `scale(${pop})`,
              }}
            >
              <Img
                src={resolveAsset(a.photoSrc)!}
                style={{ width: "100%", height: "100%", objectFit: "cover" }}
              />
              <div
                style={{
                  position: "absolute",
                  left: 10,
                  bottom: 8,
                  padding: "3px 10px",
                  borderRadius: 8,
                  background: "rgba(10,10,14,0.8)",
                  fontFamily: FONT_SANS,
                  fontSize: 14,
                  fontWeight: 700,
                  color: "#FAF5EE",
                }}
              >
                {a.nameZh}
              </div>
            </div>
          );
        })}
      </div>

      {/* Center CTA Card */}
      <AbsoluteFill
        style={{
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
        }}
      >
        <div
          style={{
            padding: "46px 68px",
            borderRadius: 32,
            background: "rgba(13,12,16,0.9)",
            border: "2px solid rgba(245,158,11,0.7)",
            boxShadow: "0 30px 90px rgba(0,0,0,0.85)",
            textAlign: "center",
            maxWidth: 1040,
          }}
        >
          <div
            style={{
              fontFamily: FONT_SANS,
              fontSize: 18,
              fontWeight: 800,
              letterSpacing: 2,
              color: "#FBBF24",
              marginBottom: 12,
            }}
          >
            KAO!INC. 21ST ANNIVERSARY · K21 CYPHER：饒舌歌
          </div>
          <div
            style={{
              fontFamily: FONT_SERIF,
              fontSize: 52,
              fontWeight: 700,
              color: "#FAF5EE",
              lineHeight: 1.25,
            }}
          >
            {ctaHeadline || "這 12 段裡面，哪一位最讓你驚豔？"}
          </div>
          <div
            style={{
              fontFamily: FONT_SANS,
              fontSize: 26,
              color: hosts.girl.accent,
              fontWeight: 700,
              marginTop: 14,
            }}
          >
            {ctaSubline || `歡迎在留言區告訴${hosts.tsao.name}和 ${hosts.girl.name}！`}
          </div>
          <div
            style={{
              fontFamily: FONT_SANS,
              fontSize: 18,
              color: "rgba(250,245,238,0.68)",
              marginTop: 22,
            }}
          >
            原片完整收聽：{(sourceUrl || "https://www.youtube.com/watch?v=jFrJtmakn-M").replace(/^https?:\/\/(www\.)?/, "")}
          </div>
        </div>
      </AbsoluteFill>
    </AbsoluteFill>
  );
};

export const K21CypherVideo: React.FC<K21CypherVideoProps> = (props) => {
  const frame = useCurrentFrame();
  const {
    title,
    segments,
    avatars,
    masterAudioSrc,
    roster,
    hosts: customHosts,
    mvCutMode = "razor_hard",
    mvStartFromFrames = 7,
    idleAvatarMode = "still_photo",
    ctaHeadline,
    ctaSubline,
    sourceUrl,
  } = props;
  const hosts = {
    tsao: customHosts?.tsao || DEFAULT_HOSTS.tsao,
    girl: customHosts?.girl || DEFAULT_HOSTS.girl,
  };

  // Build subtitle lookup across all dialogue turns
  const activeSubtitle = useMemo(() => {
    for (const seg of segments) {
      if (frame < seg.startFrame || frame >= seg.startFrame + seg.durationInFrames) {
        continue;
      }
      for (const turn of seg.turns) {
        const tStart = seg.startFrame + turn.startOffsetFrames;
        const tEnd = tStart + turn.durationFrames;
        if (frame >= tStart && frame < tEnd) {
          const chunks = buildTurnChunks(turn, seg.startFrame);
          const match = chunks.find((c) => frame >= c.startFrame && frame < c.endFrame) || chunks[0];
          return {
            speaker: turn.speaker,
            speakerName: turn.speakerName,
            text: match.text,
          };
        }
      }
    }
    return null;
  }, [frame, segments]);

  const fontCss = `
    @font-face {
      font-family: 'OpenHuninn';
      src: url('${staticFile("k21/fonts/jf-openhuninn-2.1.ttf")}') format('truetype');
      font-weight: normal;
      font-style: normal;
    }
    @font-face {
      font-family: 'GenYoMin';
      src: url('${staticFile("k21/fonts/GenYoMin2TW-B.otf")}') format('opentype');
      font-weight: bold;
      font-style: normal;
    }
  `;

  return (
    <AbsoluteFill style={{ backgroundColor: "#0D0C10" }}>
      <style>{fontCss}</style>

      {/* Single pre-mixed stereo master audio (BGM ducked + 14 MV clips + whoosh + 30 TTS lines) */}
      {masterAudioSrc && (
        <Audio src={resolveAsset(masterAudioSrc)!} volume={1.0} />
      )}

      {/* Scene Sequences */}
      {segments.map((seg) => (
        <Sequence
          key={seg.id}
          from={seg.startFrame}
          durationInFrames={seg.durationInFrames}
        >
          {seg.kind === "intro_chat" && (
            <IntroChatScene
              seg={seg}
              avatars={avatars}
              hosts={hosts}
              idleAvatarMode={idleAvatarMode}
              title={title}
            />
          )}
          {seg.kind === "mv_clip" && (
            <MvClipScene
              seg={seg}
              mvCutMode={mvCutMode}
              mvStartFromFrames={mvStartFromFrames}
            />
          )}
          {seg.kind === "commentary" && (
            <CommentaryScene
              seg={seg}
              avatars={avatars}
              hosts={hosts}
              idleAvatarMode={idleAvatarMode}
            />
          )}
          {seg.kind === "outro_cta" && (
            <OutroCtaScene
              roster={roster}
              hosts={hosts}
              ctaHeadline={ctaHeadline}
              ctaSubline={ctaSubline}
              sourceUrl={sourceUrl}
            />
          )}
        </Sequence>
      ))}

      {/* Bottom Subtitle Pill */}
      {activeSubtitle && (
        <div
          style={{
            position: "absolute",
            left: 80,
            right: 80,
            bottom: 36,
            display: "flex",
            justifyContent: "center",
            pointerEvents: "none",
          }}
        >
          <div
            style={{
              display: "inline-flex",
              alignItems: "center",
              gap: 16,
              padding: "14px 28px",
              borderRadius: 999,
              background: "rgba(10,10,14,0.88)",
              border: `1.5px solid ${
                activeSubtitle.speaker === "tsao"
                  ? `${hosts.tsao.accent}8C`
                  : `${hosts.girl.accent}8C`
              }`,
              boxShadow: "0 16px 40px rgba(0,0,0,0.65)",
              maxWidth: 1620,
            }}
          >
            <span
              style={{
                padding: "5px 14px",
                borderRadius: 999,
                backgroundColor:
                  activeSubtitle.speaker === "tsao"
                    ? hosts.tsao.accent
                    : hosts.girl.accent,
                color: "#0D0C10",
                fontFamily: FONT_SANS,
                fontSize: 20,
                fontWeight: 800,
                whiteSpace: "nowrap",
              }}
            >
              {activeSubtitle.speakerName}
            </span>
            <span
              style={{
                fontFamily: FONT_SANS,
                fontSize: 30,
                fontWeight: 700,
                color: "#FAF5EE",
                lineHeight: 1.35,
                letterSpacing: 0.4,
              }}
            >
              {activeSubtitle.text}
            </span>
          </div>
        </div>
      )}
    </AbsoluteFill>
  );
};
