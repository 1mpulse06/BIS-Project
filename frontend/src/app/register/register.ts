import { t } from '../core/i18n';
import { Component, computed, inject, signal } from '@angular/core';
import { Router } from '@angular/router';
import { AuthService } from '../core/auth.service';
import { handleApiFailure } from '../core/page';
import { PortalService, RegistrationData, RegistrationPreview, RegistrationPreviewSession } from '../core/portal.service';
import { TPipe } from '../core/t.pipe';

const FIRST_HOUR = 8;
const LAST_HOUR = 18;
const toMinutes = (time: string) => time.split(':').map(Number).reduce((hours, minutes) => hours * 60 + minutes);
const startHour = (time: string) => Math.floor(toMinutes(time) / 60);

@Component({
  selector: 'app-register',
  imports: [TPipe],
  templateUrl: './register.html',
})
export class Register {
  private readonly auth = inject(AuthService);
  private readonly portal = inject(PortalService);
  private readonly router = inject(Router);

  protected readonly data = signal<RegistrationData | null>(null);
  protected readonly error = signal<string | null>(null);
  protected readonly notice = signal<string | null>(null);
  protected readonly preview = signal<RegistrationPreview | null>(null);
  protected readonly days = [
    { value: 1, label: 'Mon' }, { value: 2, label: 'Tue' }, { value: 3, label: 'Wed' },
    { value: 4, label: 'Thu' }, { value: 5, label: 'Fri' },
  ] as const;
  protected readonly hours = computed(() => {
    const sessions = this.preview()?.sessions ?? [];
    const first = Math.min(FIRST_HOUR, ...sessions.map((s) => startHour(s.start)));
    const last = Math.max(LAST_HOUR, ...sessions.map((s) => Math.ceil(toMinutes(s.end) / 60)));
    return Array.from({ length: last - first }, (_, index) => first + index);
  });

  constructor() {
    void this.load();
  }

  protected async showPreview(code: string): Promise<void> {
    this.error.set(null);
    this.notice.set(null);
    try {
      this.preview.set(await this.portal.previewRegistration(code));
    } catch (e) {
      this.error.set(await handleApiFailure(e, this.auth, this.router));
    }
  }

  protected previewCell(day: number, hour: number): RegistrationPreviewSession[] {
    return (this.preview()?.sessions ?? []).filter((session) => session.day === day && startHour(session.start) === hour);
  }

  protected hourLabel(hour: number): string {
    return `${String(hour).padStart(2, '0')}:00`;
  }

  protected lectureDays(days: number[]): string {
    const labels = ['', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri'];
    return days.map((day) => t(labels[day] ?? '')).filter(Boolean).join(', ') || '—';
  }

  protected dismissPreview(): void {
    this.preview.set(null);
  }

  protected async confirmRegistration(): Promise<void> {
    const preview = this.preview();
    if (!preview) return;
    this.error.set(null);
    this.notice.set(null);
    try {
      this.data.set(await this.portal.enroll(preview.course.code));
      this.preview.set(null);
      this.notice.set(t('Registered for {code}. Your schedule has been updated.', { code: preview.course.code }));
    } catch (e) {
      this.error.set(await handleApiFailure(e, this.auth, this.router));
    }
  }

  private async load(): Promise<void> {
    try {
      this.data.set(await this.portal.registration());
    } catch (e) {
      this.error.set(await handleApiFailure(e, this.auth, this.router));
    }
  }
}
