import { describe, expect, it } from "vitest";
import { ZodError } from "zod";

import { resolveSkillComponent } from "../../core/remotion/src/skillRegistry";
import { MatchCutAnchorParamsSchema } from "../../skills/match_cut_anchor/v1/schema";

describe("skill registry", () => {
  it("T1 resolves pinned style refs and parses schema defaults", () => {
    const matchCut = resolveSkillComponent("match_cut_anchor@v1");
    const manim = resolveSkillComponent("manim_math_short@v1");

    expect(typeof matchCut).toBe("function");
    expect(typeof manim).toBe("function");

    const parsed = MatchCutAnchorParamsSchema.parse({
      cutIntervalFrames: 24,
      zoomScale: 1.15,
    });

    expect(parsed.cutIntervalFrames).toBe(24);
    expect(parsed.zoomScale).toBe(1.15);
    expect(parsed.images).toEqual([]);
    expect(parsed.ease).toBe("easeOut");
  });

  it("T3 rejects unknown style refs and out-of-range params", () => {
    expect(() => resolveSkillComponent("nonexistent@v99")).toThrowError(
      "Unknown style_ref: nonexistent@v99",
    );

    expect(() =>
      MatchCutAnchorParamsSchema.parse({
        cutIntervalFrames: 1,
        zoomScale: 9.0,
      }),
    ).toThrow(ZodError);
  });
});
