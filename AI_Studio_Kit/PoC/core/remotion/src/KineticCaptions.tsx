import type { CSSProperties, FC } from "react";
import { interpolate, spring, useCurrentFrame } from "remotion";

import { FONT_FAMILY_VI } from "./fontFamily";
import type { CaptionItem, TimelineScene } from "./skillRegistry";

const PHRASE_SIZE = 4;
const CUE_WINDOW_FRAMES = 30;

const TEXT_COLOR = "#F8FAFC";
const ACTIVE_COLOR = "#FFD166";
const CUE_COLOR = "#7DD3FC";

const CLAMP = {
  extrapolateLeft: "clamp",
  extrapolateRight: "clamp",
} as const;

const WORD_BASE: CSSProperties = {
  display: "inline-block",
  transformOrigin: "50% 100%",
  translate: "0px 0px",
  scale: 1,
};

type KineticCaptionsProps = {
  scene: TimelineScene;
  fps: number;
};

type RenderedWord = {
  caption: CaptionItem;
  absoluteIndex: number;
  isActive: boolean;
  cueFrame: number | null;
};

const WORD_EDGE_PUNCTUATION = /^[^\p{L}\p{N}]+|[^\p{L}\p{N}]+$/gu;

function normalizeWord(value: string): string {
  return value.trim().toLowerCase().replace(WORD_EDGE_PUNCTUATION, "");
}

function findActiveIndex(captions: CaptionItem[], currentTimeMs: number): number {
  let activeIndex = -1;
  for (let index = 0; index < captions.length; index += 1) {
    const caption = captions[index];
    if (!caption) {
      continue;
    }
    if (currentTimeMs >= caption.startMs && currentTimeMs < caption.endMs) {
      return index;
    }
    if (currentTimeMs >= caption.startMs) {
      activeIndex = index;
    }
  }
  return activeIndex;
}

function buildCueLookup(cueFrames: Record<string, number>): Map<string, number> {
  const lookup = new Map<string, number>();
  for (const [word, cueFrame] of Object.entries(cueFrames)) {
    lookup.set(normalizeWord(word), cueFrame);
  }
  return lookup;
}

function wordStyle(
  word: RenderedWord,
  frame: number,
  fps: number,
): CSSProperties {
  const startFrame = Math.round((word.caption.startMs / 1000) * fps);
  const sinceStart = Math.max(0, frame - startFrame);
  const enterSpring = spring({
    frame: sinceStart,
    fps,
    config: { damping: 14, stiffness: 160, mass: 0.5 },
    durationInFrames: 10,
  });
  const activeScale = word.isActive
    ? interpolate(enterSpring, [0, 1], [0.94, 1.06], CLAMP)
    : 1;

  if (word.cueFrame === null) {
    return {
      ...WORD_BASE,
      color: word.isActive ? ACTIVE_COLOR : TEXT_COLOR,
      scale: Number(activeScale.toFixed(4)),
    };
  }

  const sinceCue = frame - word.cueFrame;
  if (sinceCue < 0 || sinceCue > CUE_WINDOW_FRAMES) {
    return {
      ...WORD_BASE,
      color: word.isActive ? ACTIVE_COLOR : TEXT_COLOR,
      scale: Number(activeScale.toFixed(4)),
    };
  }

  const cueSpring = spring({
    frame: sinceCue,
    fps,
    config: { damping: 11, stiffness: 150, mass: 0.6 },
  });
  const cueDecay = interpolate(
    sinceCue,
    [0, 8, CUE_WINDOW_FRAMES],
    [0, 1, 0],
    CLAMP,
  );
  const emphasis = cueSpring * cueDecay;
  const cueScale = interpolate(emphasis, [0, 1], [1, 1.16], CLAMP);
  const cueLift = interpolate(emphasis, [0, 1], [0, -7], CLAMP);

  return {
    ...WORD_BASE,
    color: word.isActive ? ACTIVE_COLOR : CUE_COLOR,
    translate: `0px ${cueLift.toFixed(2)}px`,
    scale: Number((activeScale * cueScale).toFixed(4)),
  };
}

/**
 * Deterministic 5-word kinetic captions anchored inside the 9:16 safe zone.
 *
 * Transforms use CSS individual properties (`translate`, `scale`) with an explicit
 * identity base. No `@keyframes` and no `transition` are used anywhere.
 */
export const KineticCaptions: FC<KineticCaptionsProps> = ({ scene, fps }) => {
  const frame = useCurrentFrame();
  const captions = scene.captions;

  if (captions.length === 0) {
    return null;
  }

  const currentTimeMs = (frame / fps) * 1000;
  const activeIndex = findActiveIndex(captions, currentTimeMs);
  const phraseStart = Math.floor(Math.max(0, activeIndex) / PHRASE_SIZE) * PHRASE_SIZE;
  const phrase = captions.slice(phraseStart, phraseStart + PHRASE_SIZE);
  const cueLookup = buildCueLookup(scene.cue_frames);

  const words: RenderedWord[] = phrase.map((caption, offset) => {
    const absoluteIndex = phraseStart + offset;
    const cueFrame = cueLookup.get(normalizeWord(caption.text));
    return {
      caption,
      absoluteIndex,
      isActive: absoluteIndex === activeIndex,
      cueFrame: cueFrame ?? null,
    };
  });

  return (
    <div
      style={{
        position: "absolute",
        bottom: 430,
        left: 56,
        right: 176,
        display: "flex",
        flexWrap: "wrap",
        alignItems: "flex-end",
        columnGap: 16,
        rowGap: 4,
        fontFamily: FONT_FAMILY_VI,
        fontSize: 48,
        fontWeight: 800,
        lineHeight: 1.2,
        letterSpacing: "-0.01em",
        textShadow: "0 4px 24px rgba(0, 0, 0, 0.9)",
      }}
    >
      {words.map((word) => (
        <span key={word.absoluteIndex} style={wordStyle(word, frame, fps)}>
          {word.caption.text.trim()}
        </span>
      ))}
    </div>
  );
};
