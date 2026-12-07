import { Pipe, PipeTransform } from '@angular/core';
import { t, tMessage } from './i18n';

/** `{{ 'Library' | t }}` — translation in templates. Server texts are matched too. */
@Pipe({ name: 't' })
export class TPipe implements PipeTransform {
  transform(value: string | null | undefined): string {
    if (!value) return value ?? '';
    const direct = t(value);
    return direct === value ? tMessage(value) : direct;
  }
}
