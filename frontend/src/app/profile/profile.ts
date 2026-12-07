import { Component, computed, inject } from '@angular/core';
import { AuthService } from '../core/auth.service';
import { TPipe } from '../core/t.pipe';

/** The signed-in user's own data. */
@Component({
  selector: 'app-profile',
  imports: [TPipe],
  template: `
    <main>
      <h1>{{ 'Profile' | t }}</h1>
      <table class="profile">
        <tbody>
          @for (row of rows(); track row[0]) {
            <tr>
              <th>{{ row[0] | t }}</th>
              <td>{{ row[0] === 'Role' ? ('' + row[1] | t) : row[1] }}</td>
            </tr>
          }
        </tbody>
      </table>
    </main>
  `,
})
export class Profile {
  private readonly auth = inject(AuthService);

  protected readonly rows = computed(() => {
    const u = this.auth.user();
    if (!u) return [];
    const all: [string, string | number | null][] = [
      ['Full name', u.fullName],
      ['Username', u.username],
      ['Role', u.role],
      ['Program', u.program],
      ['Year of study', u.year],
      ['GPA', u.gpa],
      ['Department', u.department],
      ['Position', u.title],
    ];
    return all.filter(([, value]) => value !== null && value !== '');
  });
}
