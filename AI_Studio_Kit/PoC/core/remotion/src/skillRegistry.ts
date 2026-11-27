import type { Caption } from "@remotion/captions";
import { createElement } from "react";
import type { CSSProperties, FC } from "react";
import { AbsoluteFill, OffthreadVideo, staticFile } from "remotion";

import { FONT_FAMILY_VI } from "./fontFamily";
import { MatchCutAnchor } from "../../../skills/match_cut_anchor/v1/impl/MatchCutAnchor";

/** Word-level caption item, structurally identical to @remotion/captions `Caption`. */
export type CaptionItem = Caption;

/** Normalized subject anchor used by match-cut scenes. */
export type AnchorBox = {
  x: number;
  y: number;
  scale: number;
};

/** Resolved visual asset entry inside timeline.json. */
export type TimelineAsset = {
  asset_id: string;
  src: string;
  width: number;
  height: number;
  anchor: AnchorBox | null;
};

/** Frame-accurate SFX event inside timeline.json. */
export type TimelineSfx = {
  cue_id: string;
  src: string;
  start_frame: number;
  volume: number;
};

/** Background music configuration inside timeline.json. */
export type TimelineBgm = {
  src: string;
  normal_volume: number;
  ducked_volume: number;
  attack_frames: number;
  release_frames: number;
};

/** Compiled scene entry inside timeline.json. */
export type TimelineScene = {
  scene_id: string;
  start_frame: number;
  duration_in_frames: number;
  engine: "remotion" | "manim";
  style_ref: string;
  transparent: boolean;
  audio_src: string | null;
  captions: CaptionItem[];
  cue_frames: Record<string, number>;
  assets: TimelineAsset[];
  manim_clip_src: string | null;
  sfx: TimelineSfx[];
  params: Record<string, unknown>;
};

/** Compiled master timeline consumed by Remotion. */
export type Timeline = {
  video_id: string;
  fps: 30 | 60;
  tier: "DRAFT" | "FINAL";
  total_frames: number;
  bgm: TimelineBgm | null;
  scenes: TimelineScene[];
};

/** Props passed to every registered style-skill component. */
export type SkillComponentProps = {
  scene: TimelineScene;
  fps: number;
  tier: "DRAFT" | "FINAL";
};

const FALLBACK_TITLE_STYLE: CSSProperties = {
  fontFamily: FONT_FAMILY_VI,
  fontSize: 62,
  fontWeight: 800,
  color: "#F8FAFC",
  textAlign: "center",
  lineHeight: 1.16,
  textShadow: "0 6px 28px rgba(0, 0, 0, 0.7)",
};

const FALLBACK_KICKER_STYLE: CSSProperties = {
  marginTop: 22,
  fontFamily: FONT_FAMILY_VI,
  fontSize: 26,
  fontWeight: 600,
  color: "#7DD3FC",
  letterSpacing: "0.18em",
};

const ManimFallback: FC<{ scene: TimelineScene }> = ({ scene }) => {
  const rawTitle = scene.params.title;
  const title =
    typeof rawTitle === "string" && rawTitle.trim().length > 0
      ? rawTitle
      : "Manim Math Short";

  return createElement(
    AbsoluteFill,
    {
      style: {
        background:
          "radial-gradient(circle at 50% 38%, #16233f 0%, #070a12 68%)",
        justifyContent: "center",
        alignItems: "center",
        padding: "0 160px 420px 56px",
      },
    },
    createElement("div", { style: FALLBACK_TITLE_STYLE }, title),
    createElement("div", { style: FALLBACK_KICKER_STYLE }, "MANIM · 9:16"),
  );
};

/**
 * Pinned player for manim_math_short@v1.
 *
 * Renders the cached Manim clip when the compiler resolved one, otherwise a dark
 * editorial fallback so the Style Gallery still previews without media assets.
 */
export const ManimVideoPlayer: FC<SkillComponentProps> = ({ scene }) => {
  const media =
    scene.manim_clip_src !== null
      ? createElement(OffthreadVideo, {
          src: staticFile(scene.manim_clip_src),
          transparent: scene.transparent,
          style: { width: "100%", height: "100%", objectFit: "cover" },
        })
      : createElement(ManimFallback, { scene });

  return createElement(
    AbsoluteFill,
    { style: { backgroundColor: "#05070c" } },
    media,
  );
};

/**
 * Static style-skill registry.
 *
 * A plain object keeps the Rspack/Webpack bundler deterministic: no dynamic
 * `import()` and no runtime filesystem lookup.
 */
export const SKILL_REGISTRY: Record<string, FC<SkillComponentProps>> = {
  "match_cut_anchor@v1": MatchCutAnchor,
  "manim_math_short@v1": ManimVideoPlayer,
};

/** Resolve a `style_ref` to its pinned component or fail loudly. */
export function resolveSkillComponent(
  styleRef: string,
): FC<SkillComponentProps> {
  const component = SKILL_REGISTRY[styleRef];
  if (!component) {
    throw new Error(`Unknown style_ref: ${styleRef}`);
  }
  return component;
}
