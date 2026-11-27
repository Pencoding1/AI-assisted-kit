import js from "@eslint/js";
import tseslint from "typescript-eslint";

export default tseslint.config(
  js.configs.recommended,
  ...tseslint.configs.recommended,
  {
    ignores: [
      "node_modules/**",
      ".venv/**",
      "core/remotion/public/media/**",
      "skills/_drafts/**",
    ],
  }
);
