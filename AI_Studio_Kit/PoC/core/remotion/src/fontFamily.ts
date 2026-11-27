/**
 * Pure font-family constant with zero CSS side effects.
 *
 * Vitest runs in a Node environment, so any module imported by the unit tests must
 * never pull in `@fontsource/*.css`. The CSS imports live exclusively in `fonts.ts`.
 */
export const FONT_FAMILY_VI = "'Be Vietnam Pro', 'Inter', sans-serif";
