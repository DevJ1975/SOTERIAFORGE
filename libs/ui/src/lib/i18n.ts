import {
  DOCUMENT,
  type EnvironmentProviders,
  Injectable,
  inject,
  makeEnvironmentProviders,
  provideEnvironmentInitializer,
} from '@angular/core';
import { HttpClient } from '@angular/common/http';
import {
  type Translation,
  type TranslocoLoader,
  TranslocoService,
  provideTransloco,
} from '@jsverse/transloco';
import type { Observable } from 'rxjs';

/** Languages ASSURANCE ships translations for. Add a locale + an asset file to grow. */
export const ASSURANCE_LANGS = ['en', 'es'] as const;
export type AssuranceLang = (typeof ASSURANCE_LANGS)[number];

/** Loads `/assets/i18n/{lang}.json` at runtime. */
@Injectable({ providedIn: 'root' })
export class AssuranceTranslocoLoader implements TranslocoLoader {
  private readonly http = inject(HttpClient);
  getTranslation(lang: string): Observable<Translation> {
    return this.http.get<Translation>(`/assets/i18n/${lang}.json`);
  }
}

/**
 * Wire Transloco for an app. Strings are translated via the `transloco` pipe/
 * directive; adoption is incremental (untranslated keys fall back to the key).
 * Apps must also provide `provideHttpClient()` for the loader.
 */
export function provideForgeTransloco(): EnvironmentProviders {
  return makeEnvironmentProviders([
    ...provideTransloco({
      config: {
        availableLangs: [...ASSURANCE_LANGS],
        defaultLang: 'en',
        fallbackLang: 'en',
        reRenderOnLangChange: true,
        missingHandler: { useFallbackTranslation: true },
      },
      loader: AssuranceTranslocoLoader,
    }),
    // Keep <html lang> on the language the learner chose. Screen readers pick their
    // voice from it, and so does the read-aloud button on quizzes and games
    // (ReadAloudService in @assurance/sfx) when content has no recorded clip.
    provideEnvironmentInitializer(() => {
      const doc = inject(DOCUMENT);
      inject(TranslocoService).langChanges$.subscribe((lang) => {
        if (lang) doc.documentElement.lang = lang;
      });
    }),
  ]);
}
