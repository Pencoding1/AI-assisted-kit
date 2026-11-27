import type { FC } from "react";
import {
  AbsoluteFill,
  Audio,
  interpolate,
  Series,
  Sequence,
  staticFile,
} from "remotion";

import { KineticCaptions } from "./KineticCaptions";
import { SafeZoneHud } from "./SafeZoneHud";
import type {
  SkillComponentProps,
  Timeline,
  TimelineBgm,
  TimelineScene,
} from "./skillRegistry";
import { resolveSkillComponent } from "./skillRegistry";

/** Props shared by the main and draft Remotion roots. */
export type MasterVideoProps = {
  timelinePath: string;
  showSafeZone?: boolean;
  timeline?: Timeline;
};

const PLACEHOLDER_SCENE: TimelineScene = {
  scene_id: "placeholder",
  start_frame: 0,
  duration_in_frames: 90,
  engine: "remotion",
  style_ref: "match_cut_anchor@v1",
  transparent: false,
  audio_src: null,
  captions: [],
  cue_frames: {},
  assets: [],
  manim_clip_src: null,
  sfx: [],
  params: {},
};

/** Safe 90-frame fallback used when no timeline.json has been compiled yet. */
export const PLACEHOLDER_TIMELINE: Timeline = {
  video_id: "placeholder",
  fps: 30,
  tier: "DRAFT",
  total_frames: 90,
  bgm: null,
  scenes: [PLACEHOLDER_SCENE],
};

type FrameInterval = [number, number];

const CLAMP = {
  extrapolateLeft: "clamp",
  extrapolateRight: "clamp",
} as const;

function mergeVoicedIntervals(scenes: TimelineScene[]): FrameInterval[] {
  const ranges: FrameInterval[] = scenes
    .filter((scene) => scene.audio_src !== null)
    .map(
      (scene): FrameInterval => [
        scene.start_frame,
        scene.start_frame + scene.duration_in_frames,
      ],
    )
    .sort((left, right) => left[0] - right[0]);

  const merged: FrameInterval[] = [];
  for (const range of ranges) {
    const last = merged[merged.length - 1];
    if (last && range[0] <= last[1]) {
      last[1] = Math.max(last[1], range[1]);
    } else {
      merged.push([range[0], range[1]]);
    }
  }
  return merged;
}

function rampUp(frame: number, start: number, span: number): number {
  if (span <= 0) {
    return frame >= start ? 1 : 0;
  }
  return interpolate(frame, [start - span, start], [0, 1], CLAMP);
}

function rampDown(frame: number, end: number, span: number): number {
  if (span <= 0) {
    return frame < end ? 1 : 0;
  }
  return interpolate(frame, [end, end + span], [1, 0], CLAMP);
}

function duckEnvelope(
  frame: number,
  interval: FrameInterval,
  bgm: TimelineBgm,
): number {
  return Math.min(
    rampUp(frame, interval[0], bgm.attack_frames),
    rampDown(frame, interval[1], bgm.release_frames),
  );
}

/** Ramp normal_volume <-> ducked_volume across every contiguous voiced scene. */
export function computeBgmVolume(
  frame: number,
  intervals: FrameInterval[],
  bgm: TimelineBgm,
): number {
  let envelope = 0;
  for (const interval of intervals) {
    envelope = Math.max(envelope, duckEnvelope(frame, interval, bgm));
  }
  return bgm.normal_volume + (bgm.ducked_volume - bgm.normal_volume) * envelope;
}

const SceneView: FC<SkillComponentProps> = ({ scene, fps, tier }) => {
  const Skill = resolveSkillComponent(scene.style_ref);

  return (
    <>
      <Skill scene={scene} fps={fps} tier={tier} />
      <KineticCaptions scene={scene} fps={fps} />
      {scene.audio_src !== null ? (
        <Audio src={staticFile(scene.audio_src)} />
      ) : null}
      {scene.sfx.map((sfx) => (
        <Sequence key={sfx.cue_id} from={sfx.start_frame} layout="none">
          <Audio src={staticFile(sfx.src)} volume={sfx.volume} />
        </Sequence>
      ))}
    </>
  );
};

/**
 * Thin master composition: one `<Series.Sequence>` per compiled scene, with
 * scene voice-over, SFX cues and ducked BGM layered on top of the skill view.
 */
export const MasterVideo: FC<MasterVideoProps> = ({
  timeline,
  showSafeZone = false,
}) => {
  const resolved = timeline ?? PLACEHOLDER_TIMELINE;
  const bgm = resolved.bgm;
  const intervals = mergeVoicedIntervals(resolved.scenes);

  return (
    <AbsoluteFill style={{ backgroundColor: "#05060a" }}>
      <Series>
        {resolved.scenes.map((scene) => (
          <Series.Sequence
            key={scene.scene_id}
            durationInFrames={scene.duration_in_frames}
          >
            <SceneView
              scene={scene}
              fps={resolved.fps}
              tier={resolved.tier}
            />
          </Series.Sequence>
        ))}
      </Series>
      {bgm && (
        <Audio
          src={staticFile(bgm.src)}
          volume={(frame) => computeBgmVolume(frame, intervals, bgm)}
          loop
        />
      )}
      <SafeZoneHud visible={showSafeZone} />
    </AbsoluteFill>
  );
};
