// ESLint flat config for the monorepo. Workspace packages (apps/web, packages/api-client)
// extend this in M3 with framework-specific and type-aware rules.
import js from "@eslint/js";
import globals from "globals";
import tseslint from "typescript-eslint";

export default tseslint.config(
  {
    ignores: [
      "**/node_modules/**",
      ".pnpm-store/**",
      ".venv/**",
      ".cache/**",
      "**/dist/**",
      "**/build/**",
      "**/.next/**",
      "**/coverage/**",
    ],
  },
  js.configs.recommended,
  {
    files: ["**/*.{ts,tsx,mts,cts}"],
    extends: [tseslint.configs.strict, tseslint.configs.stylistic],
  },
  {
    files: ["*.{js,mjs,cjs}"],
    languageOptions: { globals: globals.node },
  },
);
