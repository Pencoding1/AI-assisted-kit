# match_cut_anchor@v1

Pinned Veritasium-style hook: rapid image beats where the subject stays locked to
the same screen position while a short Ken-Burns push keeps the frame alive.

## When to use

- Opening hooks that need pattern interrupts every 18-30 frames.
- Image sequences where every asset has a tracked `AnchorBox`.
- Any scene that must feel like a hard cut, not a slide transition.

## Params (`schema.ts`)

| Key | Type | Default | Notes |
| --- | --- | --- | --- |
| `images` | `{ src, anchor? }[]` | `[]` | Optional fixture images; timeline assets win at render time. |
| `cutIntervalFrames` | int `2..240` | `24` | Frames per image beat. |
| `zoomScale` | float `1..3` | `1.15` | Ken-Burns scale reached at the end of a beat. |
| `ease` | string | `"easeOut"` | Reserved for future non-linear beats. |

## Frozen transform

`computeAnchorTransform(anchor, localFrame, cutIntervalFrames, zoomScale)`:

- Anchors the subject at `(0.5, 0.42)`.
- Applies a linear Ken-Burns ramp and a 3-frame cut pop.
- Rounds to 4 decimals so output is platform-stable.

Rendering uses CSS individual transform properties (`translate`, `scale`) with an
explicit identity base. No `transform`, `@keyframes`, or `transition` is used.

## Immutability

`v1` is pinned. Any behavioural change must ship as `v2` so historical timelines
keep resolving to the exact component that produced them.
