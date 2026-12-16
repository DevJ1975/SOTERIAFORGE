import { TestBed } from '@angular/core/testing';
import { DOCUMENT } from '@angular/common';
import { Meta, Title } from '@angular/platform-browser';
import {
  STOREFRONT_ENV,
  type StorefrontEnvironment,
} from '../../environments/storefront-environment';
import { SeoService } from './seo.service';

const testEnv: StorefrontEnvironment = {
  production: false,
  rootDomain: 'soteria.example',
  contactEmail: 'hello@soteria.example',
};

describe('SeoService', () => {
  let service: SeoService;
  let meta: Meta;
  let title: Title;
  let doc: Document;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [SeoService, Title, Meta, { provide: STOREFRONT_ENV, useValue: testEnv }],
    });
    service = TestBed.inject(SeoService);
    meta = TestBed.inject(Meta);
    title = TestBed.inject(Title);
    doc = TestBed.inject(DOCUMENT);
    // Clear any canonical left by a previous test.
    doc.head.querySelectorAll("link[rel='canonical']").forEach((l) => l.remove());
  });

  it('sets the document title', () => {
    service.setSeo({ title: 'Hello', description: 'World', path: '/' });
    expect(title.getTitle()).toBe('Hello');
  });

  it('sets the meta description', () => {
    service.setSeo({ title: 'T', description: 'A clear description', path: '/' });
    expect(meta.getTag("name='description'")?.content).toBe('A clear description');
  });

  it('sets Open Graph tags (title, description, type, url, image)', () => {
    service.setSeo({
      title: 'OG Title',
      description: 'OG Desc',
      path: '/catalog',
      type: 'website',
      image: '/assets/cover.png',
    });
    expect(meta.getTag("property='og:title'")?.content).toBe('OG Title');
    expect(meta.getTag("property='og:description'")?.content).toBe('OG Desc');
    expect(meta.getTag("property='og:type'")?.content).toBe('website');
    expect(meta.getTag("property='og:url'")?.content).toBe('https://www.soteria.example/catalog');
    expect(meta.getTag("property='og:image'")?.content).toBe(
      'https://www.soteria.example/assets/cover.png',
    );
  });

  it('sets Twitter card tags', () => {
    service.setSeo({ title: 'TW', description: 'TWD', path: '/' });
    expect(meta.getTag("name='twitter:card'")?.content).toBe('summary_large_image');
    expect(meta.getTag("name='twitter:title'")?.content).toBe('TW');
    expect(meta.getTag("name='twitter:description'")?.content).toBe('TWD');
    expect(meta.getTag("name='twitter:image'")?.content).toContain('https://www.soteria.example/');
  });

  it('writes a single canonical <link> derived from rootDomain + path', () => {
    service.setSeo({ title: 'C', description: 'D', path: '/catalog' });
    const links = doc.head.querySelectorAll("link[rel='canonical']");
    expect(links.length).toBe(1);
    expect((links[0] as HTMLLinkElement).getAttribute('href')).toBe(
      'https://www.soteria.example/catalog',
    );
  });

  it('updates (does not duplicate) the canonical link on repeated calls', () => {
    service.setSeo({ title: 'A', description: 'D', path: '/' });
    service.setSeo({ title: 'B', description: 'D', path: '/catalog' });
    const links = doc.head.querySelectorAll("link[rel='canonical']");
    expect(links.length).toBe(1);
    expect((links[0] as HTMLLinkElement).getAttribute('href')).toBe(
      'https://www.soteria.example/catalog',
    );
  });

  it('falls back to a default OG image when none is provided', () => {
    service.setSeo({ title: 'X', description: 'Y', path: '/' });
    expect(meta.getTag("property='og:image'")?.content).toBe(
      'https://www.soteria.example/assets/site/og-image.jpg',
    );
  });

  it('passes absolute image URLs through unchanged', () => {
    service.setSeo({
      title: 'X',
      description: 'Y',
      path: '/',
      image: 'https://cdn.example.com/a.png',
    });
    expect(meta.getTag("property='og:image'")?.content).toBe('https://cdn.example.com/a.png');
  });

  it('writes site-wide and page JSON-LD, escaped, and clears the page data on the next page', () => {
    service.setSeo({
      title: 'J',
      description: 'D',
      path: '/support',
      jsonLd: { '@type': 'FAQPage', name: '</script><b>x' },
    });
    const site = doc.head.querySelector("script[data-sf-ld='site']");
    const page = doc.head.querySelector("script[data-sf-ld='page']");
    expect(site?.getAttribute('type')).toBe('application/ld+json');
    expect(JSON.parse(site?.textContent ?? '{}')['@graph'][0].url).toBe(
      'https://www.soteria.example/',
    );
    expect(page?.textContent).not.toContain('</script>');
    expect(JSON.parse(page?.textContent ?? '{}').name).toBe('</script><b>x');

    service.setSeo({ title: 'K', description: 'D', path: '/' });
    expect(doc.head.querySelector("script[data-sf-ld='page']")).toBeNull();
    expect(doc.head.querySelectorAll("script[data-sf-ld='site']").length).toBe(1);
  });
});
