# Juvita-Weather

A small, modern weather app. Search for any city and see the current conditions.
Weather data comes from the free [Open-Meteo API](https://open-meteo.com/), which
requires **no API key**.

## Tech stack

- [React 18](https://react.dev/) + [TypeScript](https://www.typescriptlang.org/)
- [Vite](https://vitejs.dev/) for the dev server and production build
- [Vitest](https://vitest.dev/) + [Testing Library](https://testing-library.com/) for tests
- [ESLint](https://eslint.org/) (flat config) for linting

## Getting started

Requirements: Node.js 20+ (developed against Node 22).

```bash
npm install      # install dependencies
npm run dev      # start the dev server at http://localhost:5173
```

## Scripts

| Command          | Description                                  |
| ---------------- | -------------------------------------------- |
| `npm run dev`    | Start the Vite dev server (hot reload)       |
| `npm run build`  | Type-check and build for production (`dist/`) |
| `npm run preview`| Preview the production build locally         |
| `npm run lint`   | Run ESLint over the project                  |
| `npm test`       | Run the test suite once (Vitest)             |
| `npm run test:watch` | Run tests in watch mode                  |

## Project structure

```
src/
  api/weather.ts       # Open-Meteo client (geocoding + current weather)
  api/weather.test.ts  # Unit tests for the API client + helpers
  App.tsx              # Main UI: search box, results, weather card
  App.test.tsx         # Component/integration tests
  main.tsx             # React entry point
```
