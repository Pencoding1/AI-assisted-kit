import { z } from "zod";

/** Supported diagram layouts for manim_math_short@v1. */
export const ManimDiagramModeSchema = z.enum([
  "residual_dilution",
  "depth_cross_attention",
  "convergence_3x",
]);

/**
 * Pinned params for manim_math_short@v1.
 *
 * `formula_latex` is retained as declarative metadata only: the renderer uses
 * Pango/Cairo text and vector primitives, never MathTex or XeLaTeX.
 */
export const ManimMathShortParamsSchema = z.object({
  title: z.string().min(1).default("Math Short"),
  formula_latex: z.string().default(""),
  highlight_color: z
    .string()
    .regex(/^#[0-9a-fA-F]{6}$/)
    .default("#4ECDC4"),
  duration_sec: z.number().positive().default(8),
  diagram_mode: ManimDiagramModeSchema.default("convergence_3x"),
});

export type ManimDiagramMode = z.infer<typeof ManimDiagramModeSchema>;
export type ManimMathShortParams = z.infer<typeof ManimMathShortParamsSchema>;
