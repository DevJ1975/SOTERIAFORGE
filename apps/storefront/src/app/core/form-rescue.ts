import type { FormGroup } from '@angular/forms';

const TEXT =
  'input[formcontrolname]:not([type=radio]):not([type=checkbox]), textarea[formcontrolname]';

/**
 * What the visitor already typed into a form's text fields, read from the DOM.
 *
 * The site is server-rendered, so a fast visitor can type before Angular hydrates the
 * page; hydration then writes the (empty) form model back over the fields. Browser
 * autofill can also fill a field without the input event the form listens for. Reading
 * the DOM catches both.
 */
export function typedValues(host: Element | null | undefined): Record<string, string> {
  const out: Record<string, string> = {};
  host?.querySelectorAll<HTMLInputElement | HTMLTextAreaElement>(TEXT).forEach((el) => {
    const name = el.getAttribute('formcontrolname');
    const value = el.value?.trim();
    if (name && value) out[name] = value;
  });
  return out;
}

/** Put typed values into empty controls, and trim the rest. */
export function rescueTyped(form: FormGroup, typed: Record<string, string>): void {
  for (const [name, control] of Object.entries(form.controls)) {
    const current = control.value;
    if (typeof current !== 'string') continue;
    const next = current.trim() || typed[name] || '';
    if (next !== current) control.setValue(next);
  }
}

/** Plain-language list of the fields still missing or wrong, e.g. "your name and company". */
export function missingFields(form: FormGroup, labels: Record<string, string>): string {
  const bad = Object.keys(labels).filter((k) => form.controls[k]?.invalid);
  if (bad.length === 0) return '';
  const words = bad.map((k) => labels[k]);
  return words.length === 1
    ? words[0]
    : `${words.slice(0, -1).join(', ')} and ${words[words.length - 1]}`;
}
