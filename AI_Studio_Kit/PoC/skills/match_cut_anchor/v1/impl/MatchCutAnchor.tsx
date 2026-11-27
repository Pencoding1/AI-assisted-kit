import type { CSSProperties, FC } from "react";
import { AbsoluteFill, Img, staticFile, useCurrentFrame } from "remotion";

import { FONT_FAMILY_VI } from "../../../../core/remotion/src/fontFamily";
import type { SkillComponentProps } from "../../../../core/remotion/src/skillRegistry";
import { MatchCutAnchorParamsSchema } from "../schema";
import type { AnchorBox } from "../schema";

const IMAGE_BASE: CSSProperties = {
  translate: "0px 0px",
  scale: 1,
};

/**
 * Frozen match-cut transform contract.
 *
 * Keeps the anchored subject at `(0.5, 0.42)` while applying a linear Ken-Burns
 * push and a three-frame cut pop. Values are rounded to 4 decimals so renders are
 * byte-stable across platforms.
 */
export function computeAnchorTransform(
  anchor: AnchorBox | null | undefined,
  localFrame: number,
  cutIntervalFrames: number,
  zoomScale: number,
): { translateXPercent: number; translateYPercent: number; scale: number } {
  const a = anchor ?? { x: 0.5, y: 0.42, scale: 1.0 };
  const translateXPercent = Number(((0.5 - a.x) * 100).toFixed(4));
  const translateYPercent = Number(((0.42 - a.y) * 100).toFixed(4));
  const progress = Math.min(
    1,
    Math.max(0, localFrame / Math.max(1, cutIntervalFrames - 1)),
  );
  const kenBurns = 1 + (zoomScale - 1) * progress;
  const cutPop = localFrame < 3 ? 1 + (3 - localFrame) * 0.012 : 1;
  const scale = Number((a.scale * kenBurns * cutPop).toFixed(4));
  return { translateXPercent, translateYPercent, scale };
}

/**
 * match_cut_anchor@v1 — Veritasium-style rapid image beats with a locked subject
 * anchor. Fully deterministic: every frame derives from the current frame index.
 */
interface AssetCueFrame {
  asset_id: string;
  start_frame: number;
}

function parseAssetCueFrames(raw: unknown): AssetCueFrame[] {
  if (!Array.isArray(raw)) {
    return [];
  }
  const result: AssetCueFrame[] = [];
  for (const item of raw) {
    if (
      typeof item === "object" &&
      item !== null &&
      typeof (item as Record<string, unknown>)["asset_id"] === "string" &&
      typeof (item as Record<string, unknown>)["start_frame"] === "number"
    ) {
      const rec = item as Record<string, unknown>;
      result.push({
        asset_id: rec["asset_id"] as string,
        start_frame: Math.max(0, Math.floor(rec["start_frame"] as number)),
      });
    }
  }
  return result;
}

export const MatchCutAnchor: FC<SkillComponentProps> = ({ scene }) => {
  const frame = useCurrentFrame();
  const parsed = MatchCutAnchorParamsSchema.safeParse(scene.params);
  const params = parsed.success
    ? parsed.data
    : MatchCutAnchorParamsSchema.parse({});
  const { cutIntervalFrames, zoomScale } = params;

  const assets = scene.assets;
  const cues = parseAssetCueFrames(scene.params?.["asset_cue_frames"]);

  let asset = assets[0];
  let localFrame = frame;
  let segmentDuration = Math.max(1, cutIntervalFrames);

  if (cues.length > 0 && assets.length > 0) {
    let activeIdx = 0;
    for (let i = 0; i < cues.length; i += 1) {
      const cue = cues[i];
      if (cue && cue.start_frame <= frame) {
        activeIdx = i;
      }
    }
    const activeCue = cues[activeIdx];
    const nextCue = cues[activeIdx + 1];
    if (activeCue) {
      const matched = assets.find((item) => item.asset_id === activeCue.asset_id);
      if (matched) {
        asset = matched;
      }
      const segmentStart = activeCue.start_frame;
      const segmentEnd = nextCue ? nextCue.start_frame : scene.duration_in_frames;
      segmentDuration = Math.max(1, segmentEnd - segmentStart);
      localFrame = Math.max(0, frame - segmentStart);
    }
  } else if (assets.length > 0) {
    const clampedIndex = Math.min(
      assets.length - 1,
      Math.floor(frame / cutIntervalFrames),
    );
    asset = assets[clampedIndex];
    const segmentStart = clampedIndex * cutIntervalFrames;
    localFrame = Math.max(0, frame - segmentStart);
  }

  const transform = computeAnchorTransform(
    asset?.anchor,
    localFrame,
    segmentDuration,
    zoomScale,
  );

  const rawTitle = scene.params.title;
  const title =
    typeof rawTitle === "string" && rawTitle.trim().length > 0
      ? rawTitle
      : null;

  return (
    <AbsoluteFill style={{ backgroundColor: "#07080c", overflow: "hidden" }}>
      {asset ? (
        <AbsoluteFill
          style={{
            ...IMAGE_BASE,
            translate: `${transform.translateXPercent}% ${transform.translateYPercent}%`,
            scale: transform.scale,
            transformOrigin: "50% 42%",
          }}
        >
          <Img
            src={staticFile(asset.src)}
            style={{ width: "100%", height: "100%", objectFit: "cover" }}
          />
        </AbsoluteFill>
      ) : (
        <AbsoluteFill
          style={{
            background:
              "linear-gradient(155deg, #101a2e 0%, #07080c 58%, #17121f 100%)",
            justifyContent: "center",
            alignItems: "center",
            padding: "0 160px 420px 56px",
          }}
        >
          <div
            style={{
              fontFamily: FONT_FAMILY_VI,
              fontSize: title ? 58 : 36,
              fontWeight: 800,
              color: "#F8FAFC",
              textAlign: "center",
              lineHeight: 1.16,
              textShadow: "0 6px 28px rgba(0, 0, 0, 0.75)",
            }}
          >
            {title ?? "Match-Cut Anchor"}
          </div>
          <div
            style={{
              marginTop: 24,
              fontFamily: FONT_FAMILY_VI,
              fontSize: 24,
              fontWeight: 600,
              color: "#94A3B8",
              letterSpacing: "0.16em",
            }}
          >
            {`MATCH CUT · ${cutIntervalFrames}F · ×${zoomScale.toFixed(2)}`}
          </div>
        </AbsoluteFill>
      )}
    </AbsoluteFill>
  );
};
