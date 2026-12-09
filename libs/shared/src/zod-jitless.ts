/*
 * Loaded as a polyfill (before the app's own code) by learner, admin and superadmin.
 * Zod probes for `new Function` (its JIT) the first time it builds an object schema;
 * the web apps' Content Security Policy forbids eval, so the probe would log a CSP
 * violation on every page. Zod reads this global config when it loads and works the
 * same without the JIT. It has to be set before Zod's chunk runs, hence a polyfill.
 */
const scope = globalThis as { __zod_globalConfig?: Record<string, unknown> };
scope.__zod_globalConfig = { ...(scope.__zod_globalConfig ?? {}), jitless: true };

export {};
