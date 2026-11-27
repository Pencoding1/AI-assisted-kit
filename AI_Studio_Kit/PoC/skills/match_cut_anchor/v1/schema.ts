import { z } from "zod";

/** Normalized subject anchor (0..1) with an optional zoom scale. */
export const AnchorBoxSchema = z.object({
  x: z.number().min(0).max(1),
  y: z.number().min(0).max(1),
  scale: z.number().min(0.2).max(3).default(1),
});

/** One image beat inside the match-cut sequence. */
export const MatchCutAnchorImageSchema = z.object({
  src: z.string().min(1),
  anchor: AnchorBoxSchema.nullable().optional(),
});

/**
 * Pinned params for match_cut_anchor@v1.
 *
 * `cutIntervalFrames` must be at least 2 so a cut always has an internal
 * Ken-Burns progression, and `zoomScale` stays at or above 1 to avoid zoom-out.
 */
export const MatchCutAnchorParamsSchema = z.object({
  images: z.array(MatchCutAnchorImageSchema).default([]),
  cutIntervalFrames: z.number().int().min(2).max(240).default(24),
  zoomScale: z.number().min(1).max(3).default(1.15),
  ease: z.string().min(1).default("easeOut"),
});

export type AnchorBox = z.infer<typeof AnchorBoxSchema>;
export type MatchCutAnchorImage = z.infer<typeof MatchCutAnchorImageSchema>;
export type MatchCutAnchorParams = z.infer<typeof MatchCutAnchorParamsSchema>;
