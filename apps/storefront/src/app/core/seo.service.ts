import { DOCUMENT } from '@angular/common';
import { Injectable, inject } from '@angular/core';
import { Title, Meta } from '@angular/platform-browser';
import { STOREFRONT_ENV } from '../../environments/storefront-environment';

/** Options accepted by {@link SeoService.setSeo}. */
export interface SeoOptions {
  /** Page `<title>` (also used for `og:title` / `twitter:title`). */
  title: string;
  /** Meta description (also used for `og:description` / `twitter:description`). */
  description: string;
  /**
   * Path of the current page (e.g. `/catalog`). Combined with the configured
   * root domain to produce an absolute canonical / `og:url`. Defaults to `/`.
   */
  path?: string;
  /** Open Graph object type. Defaults to `website`. */
  type?: string;
  /** Absolute or root-relative image URL for OG/Twitter cards. */
  image?: string;
  /** Alt text for the share image. */
  imageAlt?: string;
  /**
   * Page-specific schema.org data (one object or several), written as JSON-LD next to
   * the site-wide Organization and WebSite data. Omit to clear the previous page's.
   */
  jsonLd?: object | readonly object[];
}

const DEFAULT_IMAGE = '/assets/site/og-image.jpg';
const DEFAULT_IMAGE_ALT = 'A Soteria Forge crew training in a warehouse';

/**
 * Centralises head-tag management for the public storefront so every page sets
 * a consistent set of SEO + social tags with one call.
 *
 * SSR-safe: `Title`/`Meta` write into the document on both the server (during
 * prerender) and the browser, with **no** reliance on `window`/`document`/
 * `location`. The absolute canonical/`og:url` is derived from the configured
 * `rootDomain` rather than `location.href`, so it is stable during SSR.
 */
@Injectable({ providedIn: 'root' })
export class SeoService {
  private readonly title = inject(Title);
  private readonly meta = inject(Meta);
  private readonly env = inject(STOREFRONT_ENV);
  private readonly doc = inject(DOCUMENT);

  /**
   * `https://www.<rootDomain>` with no trailing slash. The public site lives on www (the
   * bare domain redirects there), so canonical URLs, og:url and the sitemap all use www.
   */
  get origin(): string {
    const domain = ((this.env.rootDomain ?? '').trim() || 'soteriaforge.online')
      .replace(/^https?:\/\//, '')
      .replace(/\/+$/, '')
      .replace(/^www\./, '');
    return `https://www.${domain}`;
  }

  /** Build an absolute URL from a root-relative path. */
  private absolute(pathOrUrl: string): string {
    if (/^https?:\/\//i.test(pathOrUrl)) return pathOrUrl;
    const path = pathOrUrl.startsWith('/') ? pathOrUrl : `/${pathOrUrl}`;
    return `${this.origin}${path}`;
  }

  /**
   * Set title, description, Open Graph, Twitter card and the canonical link in
   * one call. Idempotent — repeated calls update the same tags.
   */
  setSeo(options: SeoOptions): void {
    const { title, description } = options;
    const type = options.type ?? 'website';
    const url = this.absolute(options.path ?? '/');
    const image = this.absolute(options.image ?? DEFAULT_IMAGE);
    const imageAlt = options.imageAlt ?? DEFAULT_IMAGE_ALT;

    this.title.setTitle(title);
    this.meta.updateTag({ name: 'description', content: description });

    // Open Graph
    this.meta.updateTag({ property: 'og:title', content: title });
    this.meta.updateTag({ property: 'og:description', content: description });
    this.meta.updateTag({ property: 'og:type', content: type });
    this.meta.updateTag({ property: 'og:url', content: url });
    this.meta.updateTag({ property: 'og:image', content: image });
    this.meta.updateTag({ property: 'og:image:alt', content: imageAlt });
    this.meta.updateTag({ property: 'og:site_name', content: 'Soteria Forge' });
    this.meta.updateTag({ property: 'og:locale', content: 'en_US' });
    this.meta.updateTag({
      name: 'robots',
      content: 'index, follow, max-image-preview:large, max-snippet:-1, max-video-preview:-1',
    });

    // Twitter card
    this.meta.updateTag({ name: 'twitter:card', content: 'summary_large_image' });
    this.meta.updateTag({ name: 'twitter:title', content: title });
    this.meta.updateTag({ name: 'twitter:description', content: description });
    this.meta.updateTag({ name: 'twitter:image', content: image });
    this.meta.updateTag({ name: 'twitter:image:alt', content: imageAlt });

    this.setCanonical(url);
    this.setJsonLd('site', this.siteGraph());
    this.setJsonLd('page', options.jsonLd ?? null);
  }

  /** Site-wide schema.org data: the organization and the website. */
  private siteGraph(): object {
    const o = this.origin;
    return {
      '@context': 'https://schema.org',
      '@graph': [
        {
          '@type': 'Organization',
          '@id': `${o}/#organization`,
          name: 'Soteria Forge',
          url: `${o}/`,
          logo: `${o}/assets/forge/logo/forge-shield.svg`,
          description:
            'Soteria Forge makes a safety training LMS with OSHA-aligned courses, 3D simulators and audit-ready reports.',
          parentOrganization: { '@type': 'Organization', name: 'Trainovation Technologies, LLC' },
          address: {
            '@type': 'PostalAddress',
            addressLocality: 'Las Vegas',
            addressRegion: 'NV',
            addressCountry: 'US',
          },
          knowsAbout: [
            'Safety training LMS',
            'OSHA safety training',
            'Forklift operator training',
            'Manufacturing safety training',
            'Fire extinguisher training',
            'Compliance training records',
          ],
          contactPoint: [
            {
              '@type': 'ContactPoint',
              contactType: 'sales',
              email: this.env.contactEmail,
              availableLanguage: 'English',
            },
            {
              '@type': 'ContactPoint',
              contactType: 'customer support',
              url: `${o}/support`,
              availableLanguage: 'English',
            },
          ],
        },
        {
          '@type': 'WebSite',
          '@id': `${o}/#website`,
          name: 'Soteria Forge',
          url: `${o}/`,
          publisher: { '@id': `${o}/#organization` },
          inLanguage: 'en-US',
        },
      ],
    };
  }

  /**
   * Write (or remove, with `null`) one `<script type="application/ld+json">` in the head.
   * Like the canonical link, this runs on the server too, so crawlers get it in the HTML.
   */
  private setJsonLd(key: string, data: object | readonly object[] | null): void {
    const head = this.doc.head;
    if (!head) return;
    let el = head.querySelector(`script[data-sf-ld='${key}']`);
    if (!data) {
      el?.remove();
      return;
    }
    if (!el) {
      el = this.doc.createElement('script');
      el.setAttribute('type', 'application/ld+json');
      el.setAttribute('data-sf-ld', key);
      head.appendChild(el);
    }
    // "<" is escaped so the JSON can never close the script tag.
    el.textContent = JSON.stringify(data).replace(/</g, '\\u003c');
  }

  /**
   * Maintain a single `<link rel="canonical">` in the document head. Angular's
   * `Meta`/`Title` do not manage `<link>`, so we manage it directly on the
   * injected `DOCUMENT` — which is the Domino document during SSR (so the tag is
   * server-rendered for crawlers) and the real document in the browser.
   */
  private setCanonical(href: string): void {
    const head = this.doc.head;
    if (!head) return;
    let link = head.querySelector("link[rel='canonical']") as HTMLLinkElement | null;
    if (!link) {
      link = this.doc.createElement('link');
      link.setAttribute('rel', 'canonical');
      head.appendChild(link);
    }
    link.setAttribute('href', href);
  }
}
