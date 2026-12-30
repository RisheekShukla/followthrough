declare const __API_BASE__: string;

/** Backend origin, fixed at build time. Tracking pixels and links live on the same origin. */
export const API_BASE: string = __API_BASE__;

declare const __DASHBOARD_BASE__: string;

/** Where the dashboard lives, fixed at build time. The popup links to it. */
export const DASHBOARD_BASE: string = __DASHBOARD_BASE__;

/** Sending must never wait longer than this for our server (PRD: failure-safe sending). */
export const REGISTER_TIMEOUT_MS = 1500;
