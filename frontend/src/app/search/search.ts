import { Component, computed, inject, signal } from '@angular/core';
import { Router } from '@angular/router';
import { AuthService } from '../core/auth.service';
import { handleApiFailure } from '../core/page';
import { PortalService, SearchData } from '../core/portal.service';
import { TPipe } from '../core/t.pipe';

/** One search box for three kinds of data: courses, library books and people. */
@Component({
  selector: 'app-search',
  imports: [TPipe],
  templateUrl: './search.html',
})
export class Search {
  private readonly auth = inject(AuthService);
  private readonly portal = inject(PortalService);
  private readonly router = inject(Router);

  protected readonly query = signal('');
  protected readonly result = signal<SearchData | null>(null);
  protected readonly error = signal<string | null>(null);
  protected readonly empty = computed(() => {
    const r = this.result();
    return !!r && !r.courses.length && !r.books.length && !r.people.length;
  });

  private timer: ReturnType<typeof setTimeout> | undefined;
  private latest = 0;

  /** Waits for a pause in typing; an older answer never replaces a newer one. */
  protected onInput(value: string): void {
    this.query.set(value);
    clearTimeout(this.timer);
    this.timer = setTimeout(() => void this.run(value.trim()), 300);
  }

  private async run(query: string): Promise<void> {
    const ticket = ++this.latest;
    this.error.set(null);
    if (query.length < 2) {
      this.result.set(null);
      return;
    }
    try {
      const data = await this.portal.search(query);
      if (ticket === this.latest) this.result.set(data);
    } catch (e) {
      if (ticket === this.latest) this.error.set(await handleApiFailure(e, this.auth, this.router));
    }
  }
}
