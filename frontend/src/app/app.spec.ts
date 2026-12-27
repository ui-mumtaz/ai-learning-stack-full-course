import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { App } from './app';

describe('App', () => {
  it('shows which AI provider is active', async () => {
    vi.stubGlobal('fetch', async () => Response.json({ status: 'ok', ai_provider: 'mock' }));
    TestBed.configureTestingModule({ providers: [provideRouter([])] });
    const fixture = TestBed.createComponent(App);
    await fixture.whenStable();
    expect(fixture.nativeElement.querySelector('.badge').textContent).toContain('AI: mock');
    vi.unstubAllGlobals();
  });
});
