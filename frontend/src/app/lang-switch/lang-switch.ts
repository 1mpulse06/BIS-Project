import { Component } from '@angular/core';
import { Lang, lang, setLang } from '../core/i18n';

@Component({
  selector: 'app-lang-switch',
  template: `
    <span class="lang-switch" role="group" aria-label="Language / Язык">
      @for (code of codes; track code) {
        <button type="button" [class.active]="code === current" (click)="choose(code)">
          {{ code.toUpperCase() }}
        </button>
      }
    </span>
  `,
})
export class LangSwitch {
  protected readonly codes: Lang[] = ['en', 'ru'];
  protected readonly current = lang;

  protected choose(code: Lang): void {
    if (code !== this.current) setLang(code);
  }
}
