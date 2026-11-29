import { Component, OnInit } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { AuthService } from '../../services/auth/auth';
import { ToastService } from '../../services/toast/toast';

@Component({
  selector: 'app-admin-users',
  standalone: true,
  imports: [CommonModule, FormsModule],
  template: `
    <h1>Users</h1>
    <p class="sub">Search, filter and manage accounts.</p>

    <div class="chips">
      <input type="text" [(ngModel)]="search" (input)="loadUsers()" placeholder="Search name or email" aria-label="Search users" style="max-width: 280px;" />
      <button type="button" class="chip" [attr.aria-pressed]="roleFilter === 'ALL'" (click)="setRole('ALL')">All roles</button>
      <button type="button" class="chip" [attr.aria-pressed]="roleFilter === 'USER'" (click)="setRole('USER')">Couple</button>
      <button type="button" class="chip" [attr.aria-pressed]="roleFilter === 'CLIENT'" (click)="setRole('CLIENT')">Vendor</button>
      <button type="button" class="chip" [attr.aria-pressed]="roleFilter === 'ADMIN'" (click)="setRole('ADMIN')">Admin</button>
    </div>

    <div class="card scroll">
      <div *ngIf="filtered.length === 0" class="empty">No users match your search.</div>
      <table *ngIf="filtered.length > 0">
        <tr><th>ID</th><th>User</th><th>Role</th><th></th></tr>
        <tr *ngFor="let u of filtered">
          <td>{{ u.pk || u.id }}</td>
          <td><b>{{ u.username }}</b><br /><small style="color: var(--text-muted);">{{ u.email }}</small></td>
          <td><span class="tag">{{ roleLabel(u.role) }}</span></td>
          <td>
            <button type="button" class="btn danger sm" *ngIf="u.role !== 'ADMIN'" (click)="deleteUser(u)">
              {{ confirmId === (u.pk || u.id) ? 'Confirm delete?' : 'Delete' }}
            </button>
          </td>
        </tr>
      </table>
    </div>
  `
})
export class AdminUsersComponent implements OnInit {
  users: any[] = [];
  search = '';
  roleFilter = 'ALL';
  confirmId: number | null = null;

  constructor(private authService: AuthService, private toast: ToastService) {}

  ngOnInit() {
    this.loadUsers();
  }

  loadUsers() {
    this.authService.getAdminUsers(this.search, this.roleFilter).subscribe(u => this.users = u);
  }

  setRole(role: string) {
    this.roleFilter = role;
    this.loadUsers();
  }

  get filtered(): any[] {
    return this.users;
  }

  roleLabel(r: string): string {
    return r === 'USER' ? 'Couple' : r === 'CLIENT' ? 'Vendor' : 'Admin';
  }

  deleteUser(u: any) {
    const id = u.pk || u.id;
    if (this.confirmId !== id) { this.confirmId = id; return; }
    this.authService.deleteAdminUser(id).subscribe(() => {
      this.users = this.users.filter(x => (x.pk || x.id) !== id);
      this.confirmId = null;
      this.toast.show('User deleted');
    });
  }
}
