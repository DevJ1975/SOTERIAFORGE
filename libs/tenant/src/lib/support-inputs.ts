/**
 * These pages are routed directly, and router input binding sets every input the
 * route doesn't name to `undefined`. Fall back to the default instead.
 */
export const orDefault =
  (fallback: string) =>
  (value: string | undefined): string =>
    value ?? fallback;
