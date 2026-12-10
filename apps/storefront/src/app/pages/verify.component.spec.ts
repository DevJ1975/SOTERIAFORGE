import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import {
  STOREFRONT_ENV,
  type StorefrontEnvironment,
} from '../../environments/storefront-environment';
import { VerifyComponent, cleanCode } from './verify.component';

const testEnv: StorefrontEnvironment = {
  production: false,
  rootDomain: 'localhost',
  contactEmail: 'hello@example.test',
  apiBaseUrl: 'https://api.example.test',
};

function setup(code?: string) {
  TestBed.configureTestingModule({
    imports: [VerifyComponent],
    providers: [
      provideRouter([]),
      provideHttpClient(),
      provideHttpClientTesting(),
      { provide: STOREFRONT_ENV, useValue: testEnv },
    ],
  });
  const fixture = TestBed.createComponent(VerifyComponent);
  if (code) fixture.componentRef.setInput('code', code);
  fixture.detectChanges();
  return { fixture, http: TestBed.inject(HttpTestingController) };
}

const flush = () => new Promise((resolve) => setTimeout(resolve));

describe('cleanCode', () => {
  it('normalises what people type or scan', () => {
    expect(cleanCode(' abcd efgh-jkmn ')).toBe('ABCD-EFGH-JKMN');
    expect(cleanCode('oooo-iiii-llll')).toBe('0000-1111-1111');
    expect(cleanCode('short')).toBeNull();
  });
});

describe('VerifyComponent', () => {
  it('checks the code from the QR link and shows a current certificate', async () => {
    const { fixture, http } = setup('7k3m-q9td-2hxw');
    const req = http.expectOne('https://api.example.test/api/public/certificates/7K3M-Q9TD-2HXW');
    req.flush({
      status: 'current',
      code: '7K3M-Q9TD-2HXW',
      recipient: 'Maria Delgado',
      course: 'Forklift Operator',
      issuer: 'Granite Peak',
      completedOn: '2026-12-10',
      expiresOn: '2029-12-10',
      renewedUntil: null,
    });
    await flush();
    fixture.detectChanges();
    const text = fixture.nativeElement.textContent as string;
    expect(text).toContain('Valid certificate');
    expect(text).toContain('Maria Delgado');
    expect(text).toContain('December 10, 2029');
    http.verify();
  });

  it('says so when no certificate has the code', async () => {
    const { fixture, http } = setup('AAAA-AAAA-AAAA');
    http
      .expectOne('https://api.example.test/api/public/certificates/AAAA-AAAA-AAAA')
      .flush({ detail: 'Not found.' }, { status: 404, statusText: 'Not Found' });
    await flush();
    fixture.detectChanges();
    expect(fixture.nativeElement.textContent).toContain('No certificate has that code');
  });

  it('shows an expired certificate as not current', async () => {
    const { fixture, http } = setup('AAAA-AAAA-AAAA');
    http
      .expectOne(() => true)
      .flush({
        status: 'expired',
        code: 'AAAA-AAAA-AAAA',
        recipient: 'Ben',
        course: 'Forklift',
        issuer: 'Acme',
        completedOn: '2020-01-01',
        expiresOn: '2023-01-01',
        renewedUntil: null,
      });
    await flush();
    fixture.detectChanges();
    expect(fixture.nativeElement.textContent).toContain('Certificate expired');
    expect(fixture.nativeElement.querySelector('.verify-result--expired')).not.toBeNull();
  });
});
