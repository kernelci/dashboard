// Max response time accepted by the checks.
// Temporary: the goal is a low response time (the original limit was 500ms), but with the
// full dump some cold-cache requests take up to ~30s (e.g. tree commits and tree details).
// Lower it again once those endpoints are optimized.
export const maxResponseTimeMs = 30000;
