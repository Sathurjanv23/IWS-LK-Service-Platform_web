# Frontend Enterprise Architecture Foundation

## Current Feature Structure (`frontend/src/`)
- `config/env.js`: Centralized environment configuration (`API_BASE_URL`, `SUPPORTED_LANGUAGES`, `DEFAULT_LANGUAGE`).
- `services/httpClient.js` + `services/api.js`: Standardized `ApiError` normalization (supporting RFC-9457 Problem Details + legacy `{detail}`), `AbortSignal` timeout/cancellation, and bearer-authenticated blob loading (`fetchAuthenticatedAssetUrl`).
- `components/AsyncState.jsx`: Reusable `LoadingState`, `ErrorState`, and `EmptyState` patterns.
- `features/index.js`: Domain ownership map (`auth`, `profile`, `workers`, `tasks`, `admin`) over existing SPA pages.
- `context/LanguageContext.jsx` + `utils/translations.js`: Preserved English (`en`), Tamil (`ta`), and Sinhala (`si`) localization.

## Gradual TypeScript Adoption Strategy (Post-FEAT-002)
1. Enable `allowJs: true` + `checkJs: false` in `tsconfig.json` without rewriting existing `.jsx` screens.
2. Author new shared services (`httpClient.ts`), domain DTOs, and reusable hooks in TypeScript first.
3. Incrementally convert feature pages during `FEAT-004`–`FEAT-016` while keeping `vite build` green.
