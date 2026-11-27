# manim_math_short@v1

Pinned 3Blue1Brown-style vertical diagram skill. Geometry is drawn with Manim
vector primitives and Vietnamese text is rendered through Pango/Cairo
(`make_text`), so no `MathTex`, `Tex`, or XeLaTeX is ever required.

## When to use

- Explaining residual streams, depth-wise attention, or convergence speed.
- Scenes that need a calm, dark editorial canvas behind spoken narration.
- Any vertical explainer where captions are overlaid later by Remotion.

## Params (`schema.ts`)

| Key | Type | Default | Notes |
| --- | --- | --- | --- |
| `title` | string | `"Math Short"` | Headline inside the top safe zone. |
| `formula_latex` | string | `""` | Declarative metadata only; never compiled. |
| `highlight_color` | hex string | `"#4ECDC4"` | Accent for the active curve or arrows. |
| `duration_sec` | float | `8` | Total clip length; remaining time is padded with `wait`. |
| `diagram_mode` | enum | `"convergence_3x"` | `residual_dilution`, `depth_cross_attention`, or `convergence_3x`. |

## Safe-zone contract

All diagram mobjects stay inside `x in [-3.7, 3.1]` and `y in [-3.2, 6.2]` on the
9x16 frame. The band `y < -3.2` is deliberately empty: Remotion draws
`KineticCaptions` there at `bottom: 445px`.

## Render path

`core/manim/cache_runner.py` resolves `<style_id>@v<N>` to
`skills/manim_math_short/v1/impl/scene.py`, injects `MANIM_PARAMS_JSON`, and renders
`MainScene`. Cache keys include scene source, `base_config`, font hash, params,
tier, fps, and transparency.

## Immutability

`v1` is pinned. Publish changes as `v2`; never edit this directory in place.
