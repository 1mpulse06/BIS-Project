import { Component, inject, signal } from '@angular/core';
import { Router } from '@angular/router';
import { AuthService } from '../core/auth.service';
import { t } from '../core/i18n';
import { handleApiFailure } from '../core/page';
import { PortalService, RequestsData } from '../core/portal.service';
import { TPipe } from '../core/t.pipe';

/** Send a request to the university and follow its status. */
@Component({
  selector: 'app-requests',
  imports: [TPipe],
  template: `
    <main>
      <h1>{{ 'Requests' | t }}</h1>
      @if (error()) {
        <p class="error" role="alert">{{ error() }}</p>
      }
      @if (notice()) {
        <p role="status">{{ notice() }}</p>
      }

      <h2>{{ 'New request' | t }}</h2>
      <form (submit)="$event.preventDefault(); send()">
        <label>
          {{ 'Describe what you need' | t }}
          <textarea rows="3" maxlength="500" [value]="draft()" (input)="draft.set($any($event.target).value)"></textarea>
        </label>
        <button type="submit">{{ 'Send request' | t }}</button>
      </form>

      <h2>{{ 'My requests' | t }}</h2>
      @if (data(); as d) {
        @if (d.requests.length) {
          <table>
            <thead>
              <tr>
                <th>{{ 'Request' | t }}</th>
                <th>{{ 'Created' | t }}</th>
                <th>{{ 'Status' | t }}</th>
              </tr>
            </thead>
            <tbody>
              @for (r of d.requests; track r.id) {
                <tr>
                  <td>{{ r.content }}</td>
                  <td>{{ r.createdAt }}</td>
                  <td>{{ r.status | t }}</td>
                </tr>
              }
            </tbody>
          </table>
        } @else {
          <p>{{ 'No requests yet.' | t }}</p>
        }
      } @else if (!error()) {
        <p>{{ 'Loading…' | t }}</p>
      }
    </main>
  `,
})
export class Requests {
  private readonly auth = inject(AuthService);
  private readonly portal = inject(PortalService);
  private readonly router = inject(Router);

  protected readonly data = signal<RequestsData | null>(null);
  protected readonly draft = signal('');
  protected readonly error = signal<string | null>(null);
  protected readonly notice = signal<string | null>(null);

  constructor() {
    void this.run(() => this.portal.requests());
  }

  protected async send(): Promise<void> {
    this.notice.set(null);
    const ok = await this.run(() => this.portal.sendRequest(this.draft().trim()));
    if (ok) {
      this.draft.set('');
      this.notice.set(t('Your request has been sent.'));
    }
  }

  private async run(call: () => Promise<RequestsData>): Promise<boolean> {
    this.error.set(null);
    try {
      this.data.set(await call());
      return true;
    } catch (e) {
      this.error.set(await handleApiFailure(e, this.auth, this.router));
      return false;
    }
  }
}
