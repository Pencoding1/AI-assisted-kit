import { describe, expect, it } from "vitest";

import { computeAnchorTransform } from "../../skills/match_cut_anchor/v1/impl/MatchCutAnchor";

describe("computeAnchorTransform", () => {
  it("T2 centers the anchor and applies ken burns plus cut pop", () => {
    const start = computeAnchorTransform(
      { x: 0.2, y: 0.8, scale: 1.5 },
      0,
      24,
      1.15,
    );

    expect(start.translateXPercent).toBe(30);
    expect(start.translateYPercent).toBe(-38);
    expect(start.scale).toBe(1.554);

    const end = computeAnchorTransform(
      { x: 0.2, y: 0.8, scale: 1.5 },
      23,
      24,
      1.15,
    );

    expect(end.translateXPercent).toBe(30);
    expect(end.translateYPercent).toBe(-38);
    expect(end.scale).toBe(1.725);
  });

  it("T2 falls back to the frozen default anchor when undefined", () => {
    const fallback = computeAnchorTransform(undefined, 0, 24, 1.15);

    expect(fallback.translateXPercent).toBe(0);
    expect(fallback.translateYPercent).toBe(0);
    expect(fallback.scale).toBe(1.036);
  });
});
