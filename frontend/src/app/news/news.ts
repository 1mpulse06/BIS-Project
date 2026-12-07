import { Component, inject, signal } from '@angular/core';
import { Router } from '@angular/router';
import { AuthService } from '../core/auth.service';
import { handleApiFailure } from '../core/page';
import { NewsData, PortalService } from '../core/portal.service';
import { TPipe } from '../core/t.pipe';

@Component({
  selector: 'app-news',
  imports: [TPipe],
  template: `
    <main>
      <h1>{{ 'News' | t }}</h1>
      @if (error()) {
        <p class="error" role="alert">{{ error() }}</p>
      }
      @if (data(); as d) {
        @for (n of d.news; track n.id) {
          <article class="news-item">
            <h2>{{ n.title }}</h2>
            <small>{{ n.createdAt }} · {{ n.author }}</small>
            <p>{{ n.content }}</p>
          </article>
        } @empty {
          <p>{{ 'No news yet.' | t }}</p>
        }
      } @else if (!error()) {
        <p>{{ 'Loading…' | t }}</p>
      }
    </main>
  `,
})
export class News {
  private readonly auth = inject(AuthService);
  private readonly portal = inject(PortalService);
  private readonly router = inject(Router);

  protected readonly data = signal<NewsData | null>(null);
  protected readonly error = signal<string | null>(null);

  constructor() {
    void this.portal
      .news()
      .then((d) => this.data.set(d))
      .catch(async (e) => this.error.set(await handleApiFailure(e, this.auth, this.router)));
  }
}
