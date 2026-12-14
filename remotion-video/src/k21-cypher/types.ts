import { z } from "zod";

export const TurnSchema = z.object({
  lineId: z.string(),
  speaker: z.enum(["tsao", "girl"]),
  speakerName: z.string(),
  text: z.string(),
  audioSrc: z.string(),
  durationSec: z.number(),
  durationFrames: z.number(),
  startOffsetFrames: z.number(),
  lipSyncVideoSrc: z.string().nullable().optional(),
});

export const ArtistCardSchema = z.object({
  indexLabel: z.string(),
  nameZh: z.string(),
  nameEn: z.string(),
  role: z.string(),
  badges: z.array(z.string()),
  photoSrc: z.string(),
  accent: z.string(),
});

export const SegmentSchema = z.object({
  id: z.string(),
  kind: z.enum(["intro_chat", "mv_clip", "commentary", "outro_cta"]),
  startFrame: z.number(),
  durationInFrames: z.number(),
  clipSrc: z.string().optional(),
  clipLabel: z.string().optional(),
  artist: ArtistCardSchema.nullable().optional(),
  turns: z.array(TurnSchema),
});

export const HostDisplaySchema = z.object({
  name: z.string(),
  subtitle: z.string(),
  accent: z.string(),
});

export const K21CypherVideoSchema = z.object({
  title: z.string(),
  subtitle: z.string(),
  fps: z.number().default(30),
  totalFrames: z.number(),
  totalDurationSec: z.number(),
  bgmSrc: z.string(),
  whooshSrc: z.string().nullable().optional(),
  masterAudioSrc: z.string().nullable().optional(),
  mvCutMode: z.enum(["razor_hard", "smooth_fade"]).default("razor_hard"),
  mvStartFromFrames: z.number().default(7),
  idleAvatarMode: z.enum(["still_photo", "base_video_loop"]).default("still_photo"),
  sourceUrl: z.string().optional(),
  ctaHeadline: z.string().optional(),
  ctaSubline: z.string().optional(),
  hosts: z
    .object({
      tsao: HostDisplaySchema,
      girl: HostDisplaySchema,
    })
    .optional(),
  avatars: z.object({
    tsao: z.string(),
    girl: z.string(),
    tsaoLoop: z.string().optional(),
    girlLoop: z.string().optional(),
    tsaoLoopFrames: z.number().optional(),
    girlLoopFrames: z.number().optional(),
  }),
  roster: z.array(ArtistCardSchema),
  segments: z.array(SegmentSchema),
});

export type TurnSpec = z.infer<typeof TurnSchema>;
export type ArtistCardSpec = z.infer<typeof ArtistCardSchema>;
export type SegmentSpec = z.infer<typeof SegmentSchema>;
export type K21CypherVideoProps = z.infer<typeof K21CypherVideoSchema>;
