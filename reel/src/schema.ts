import { z } from "zod";

export const SceneSchema = z.object({
  id: z.string(),
  kind: z.enum(["intro", "price", "area", "amenities", "location", "cta"]),
  image: z.string(),
  durationInFrames: z.number().int().positive(),
  zoomFrom: z.number(),
  zoomTo: z.number(),
  kicker: z.string(),
  headline: z.string(),
  sub: z.string(),
  items: z.array(z.string()),
});

export const ReelSchema = z.object({
  fps: z.number(),
  width: z.number(),
  height: z.number(),
  project: z.string(),
  disclosure: z.string(),
  scenes: z.array(SceneSchema).min(1),
});

export type ReelProps = z.infer<typeof ReelSchema>;
export type SceneProps = z.infer<typeof SceneSchema>;
