/**
 * Bundled font payload for Remotion only.
 *
 * This module is imported exactly once, from `Root.tsx`, so that the browser
 * bundle loads the Vietnamese-capable @fontsource families. Node-side tests import
 * `fontFamily.ts` instead and therefore never evaluate a `.css` file.
 */
import "@fontsource/be-vietnam-pro/400.css";
import "@fontsource/be-vietnam-pro/600.css";
import "@fontsource/be-vietnam-pro/700.css";
import "@fontsource/be-vietnam-pro/800.css";
import "@fontsource/inter/400.css";
import "@fontsource/inter/600.css";
import "@fontsource/inter/700.css";

export { FONT_FAMILY_VI } from "./fontFamily";
