# AGENTS.md

## Cursor Cloud specific instructions

This is a single-package React + TypeScript app built with Vite. Standard commands
live in `package.json` (`dev`, `build`, `lint`, `test`) and are documented in
`README.md`.

- Weather data comes from the free public [Open-Meteo API](https://open-meteo.com/)
  (`geocoding-api.open-meteo.com` and `api.open-meteo.com`). No API key or secret is
  required, but the dev/test machine must have outbound internet access for the live
  UI to fetch data. The unit/component tests mock `fetch`, so they pass offline.
- The dev server runs at `http://localhost:5173` and is configured with `host: true`
  in `vite.config.ts` so it is reachable from outside the VM. It does not exit on its
  own; run it in a background/tmux session.
- Vitest config lives inside `vite.config.ts` (jsdom environment, global test APIs,
  `src/test/setup.ts` loads jest-dom matchers). There is no separate `vitest.config`.
- `npm run build` runs `tsc -b` first, so TypeScript errors fail the build.
