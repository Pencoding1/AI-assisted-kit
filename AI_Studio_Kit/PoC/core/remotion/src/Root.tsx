import type { FC } from "react";
import {
  AbsoluteFill,
  Composition,
  Folder,
  staticFile,
} from "remotion";
import type { CalculateMetadataFunction } from "remotion";

import { FONT_FAMILY_VI } from "./fontFamily";
import "./fonts";
import { MasterVideo } from "./MasterVideo";
import type { MasterVideoProps } from "./MasterVideo";
import { SafeZoneHud } from "./SafeZoneHud";
import type {
  CaptionItem,
  SkillComponentProps,
  Timeline,
  TimelineScene,
} from "./skillRegistry";
import { ManimVideoPlayer } from "./skillRegistry";
import { MatchCutAnchor } from "../../../skills/match_cut_anchor/v1/impl/MatchCutAnchor";

const DEFAULT_TIMELINE_PATH = "media/timelines/ep001_mvp_sample.json";

const FIXTURE_CAPTIONS: CaptionItem[] = [
  { text: "Trí", startMs: 0, endMs: 300, timestampMs: 150, confidence: 0.98 },
  { text: "tuệ", startMs: 300, endMs: 600, timestampMs: 450, confidence: 0.98 },
  { text: "nhân", startMs: 600, endMs: 900, timestampMs: 750, confidence: 0.98 },
  { text: "tạo", startMs: 900, endMs: 1200, timestampMs: 1050, confidence: 0.98 },
  { text: "đang", startMs: 1200, endMs: 1500, timestampMs: 1350, confidence: 0.98 },
  { text: "học", startMs: 1500, endMs: 1800, timestampMs: 1650, confidence: 0.98 },
  { text: "cách", startMs: 1800, endMs: 2100, timestampMs: 1950, confidence: 0.98 },
  { text: "nối", startMs: 2100, endMs: 2400, timestampMs: 2250, confidence: 0.98 },
  { text: "lại", startMs: 2400, endMs: 2700, timestampMs: 2550, confidence: 0.98 },
  { text: "tầng", startMs: 2700, endMs: 3000, timestampMs: 2850, confidence: 0.98 },
];

const FIXTURE_CUE_FRAMES: Record<string, number> = {
  "nhân": 15,
  "tầng": 75,
};

const FIXTURE_MATCH_CUT_SCENE: TimelineScene = {
  scene_id: "fixture_match_cut",
  start_frame: 0,
  duration_in_frames: 90,
  engine: "remotion",
  style_ref: "match_cut_anchor@v1",
  transparent: false,
  audio_src: null,
  captions: FIXTURE_CAPTIONS,
  cue_frames: FIXTURE_CUE_FRAMES,
  assets: [],
  manim_clip_src: null,
  sfx: [],
  params: { cutIntervalFrames: 24, zoomScale: 1.15 },
};

const FIXTURE_MANIM_SCENE: TimelineScene = {
  scene_id: "fixture_manim",
  start_frame: 0,
  duration_in_frames: 90,
  engine: "manim",
  style_ref: "manim_math_short@v1",
  transparent: false,
  audio_src: null,
  captions: FIXTURE_CAPTIONS,
  cue_frames: FIXTURE_CUE_FRAMES,
  assets: [],
  manim_clip_src: null,
  sfx: [],
  params: {
    title: "Depth-Wise Cross-Attention",
    diagram_mode: "depth_cross_attention",
  },
};

const FIXTURE_SKILL_PROPS: SkillComponentProps = {
  scene: FIXTURE_MATCH_CUT_SCENE,
  fps: 30,
  tier: "DRAFT",
};

function isTimeline(value: unknown): value is Timeline {
  if (typeof value !== "object" || value === null || Array.isArray(value)) {
    return false;
  }
  const candidate = value as Record<string, unknown>;
  const fps = candidate.fps;
  const tier = candidate.tier;
  return (
    typeof candidate.video_id === "string" &&
    (fps === 30 || fps === 60) &&
    (tier === "DRAFT" || tier === "FINAL") &&
    typeof candidate.total_frames === "number" &&
    candidate.total_frames > 0 &&
    Array.isArray(candidate.scenes)
  );
}

/**
 * Load timeline.json via `staticFile()`. Any failure (missing public media
 * junction, uncompiled project, malformed payload) falls back to a 90-frame
 * placeholder so `npm run compositions` never crashes before Phase 3 exists.
 */
const calculateMasterMetadata: CalculateMetadataFunction<MasterVideoProps> = async ({
  props,
}) => {
  try {
    const response = await fetch(staticFile(props.timelinePath));
    if (!response.ok) {
      throw new Error(`Cannot load timeline: ${props.timelinePath}`);
    }
    const payload: unknown = await response.json();
    if (!isTimeline(payload)) {
      throw new Error(`Invalid timeline payload: ${props.timelinePath}`);
    }
    return {
      durationInFrames: payload.total_frames,
      fps: payload.fps,
      props: { ...props, timeline: payload },
    };
  } catch (err) {
    if (props.timelinePath !== "media/timelines/ep001_mvp_sample.json") {
      throw err;
    }
    return {
      durationInFrames: 90,
      fps: 30,
      props,
    };
  }
};

type SkillFixturePreviewProps = {
  headline?: string;
  subtitle?: string;
};

const SkillFixturePreview: FC<SkillFixturePreviewProps> = ({
  headline = "Kiểm định dấu tiếng Việt: ế, ộ, ử, ặ — DeepCrossAttention",
  subtitle = "SAFE-ZONE 9:16",
}) => {
  return (
    <AbsoluteFill
      style={{
        background:
          "radial-gradient(circle at 50% 40%, #152238 0%, #05070c 70%)",
        justifyContent: "center",
        alignItems: "center",
        padding: "130px 160px 420px 56px",
      }}
    >
      <div
        style={{
          fontFamily: FONT_FAMILY_VI,
          fontSize: 58,
          fontWeight: 800,
          color: "#F8FAFC",
          textAlign: "center",
          lineHeight: 1.18,
          textShadow: "0 6px 30px rgba(0, 0, 0, 0.75)",
        }}
      >
        {headline}
      </div>
      <div
        style={{
          marginTop: 26,
          fontFamily: FONT_FAMILY_VI,
          fontSize: 26,
          fontWeight: 600,
          color: "#7DD3FC",
          letterSpacing: "0.18em",
        }}
      >
        {subtitle}
      </div>
      <SafeZoneHud visible />
    </AbsoluteFill>
  );
};

/** Main Remotion Studio root (production entry point). */
export const RemotionRoot: FC = () => {
  return (
    <>
      <Composition
        id="MasterVideo"
        component={MasterVideo}
        durationInFrames={90}
        fps={30}
        width={1080}
        height={1920}
        defaultProps={{
          timelinePath: DEFAULT_TIMELINE_PATH,
          showSafeZone: false,
        }}
        calculateMetadata={calculateMasterMetadata}
      />
      <Composition
        id="SkillFixturePreview"
        component={SkillFixturePreview}
        durationInFrames={90}
        fps={30}
        width={1080}
        height={1920}
      />
      <Folder name="Style-Gallery">
        <Composition
          id="MatchCutAnchor-v1"
          component={MatchCutAnchor}
          durationInFrames={90}
          fps={30}
          width={1080}
          height={1920}
          defaultProps={FIXTURE_SKILL_PROPS}
        />
        <Composition
          id="ManimMathShort-v1"
          component={ManimVideoPlayer}
          durationInFrames={90}
          fps={30}
          width={1080}
          height={1920}
          defaultProps={{
            scene: FIXTURE_MANIM_SCENE,
            fps: 30,
            tier: "DRAFT",
          }}
        />
      </Folder>
    </>
  );
};

/** Draft root with the safe-zone HUD enabled by default. */
export const DraftRemotionRoot: FC = () => {
  return (
    <Composition
      id="MasterVideo"
      component={MasterVideo}
      durationInFrames={90}
      fps={30}
      width={1080}
      height={1920}
      defaultProps={{
        timelinePath: DEFAULT_TIMELINE_PATH,
        showSafeZone: true,
      }}
      calculateMetadata={calculateMasterMetadata}
    />
  );
};
