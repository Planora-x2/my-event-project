import { Component, OnInit } from '@angular/core';
import { CommonModule } from '@angular/common';
import { AuthService } from '../../services/auth/auth';
import { ToastService } from '../../services/toast/toast';

@Component({
  selector: 'app-admin-subscriptions',
  standalone: true,
  imports: [CommonModule],
  template: `
    <h1>Subscriptions</h1>
    <p class="sub">Approving notifies the vendor so they can publish.</p>

    <div class="card scroll">
      <div *ngIf="subs.length === 0" class="empty">No requests.</div>
      <table *ngIf="subs.length > 0">
        <tr><th>Vendor</th><th>Period</th><th>Requested</th><th>Status</th><th></th></tr>
        <tr *ngFor="let s of subs">
          <td><b>{{ s.client_name }}</b></td>
          <td>{{ s.period }}</td>
          <td>{{ s.created_at | date:'shortDate' }}</td>
          <td><span class="tag" [class.ok]="s.status === 'APPROVED'" [class.bad]="s.status === 'CANCELLED'">{{ s.status }}</span></td>
          <td class="acts">
            <button type="button" class="btn sm" *ngIf="s.status === 'PENDING'" (click)="update(s, 'APPROVED')">Approve</button>
            <button type="button" class="btn danger sm" *ngIf="s.status !== 'CANCELLED'" (click)="cancelSub(s)">
              {{ confirmId === s.id ? 'Confirm cancel?' : 'Cancel' }}
            </button>
          </td>
        </tr>
      </table>
    </div>
  `
})
export class AdminSubscriptionsComponent implements OnInit {
  subs: any[] = [];
  confirmId: number | null = null;

  constructor(private authService: AuthService, private toast: ToastService) {}

  ngOnInit() {
    this.authService.getSubscriptions().subscribe(s => this.subs = s);
  }

  update(s: any, status: string) {
    this.authService.updateSubscriptionStatus(s.id, status).subscribe(u => {
      s.status = u.status;
      this.confirmId = null;
      this.toast.show(status === 'APPROVED' ? 'Approved. Vendor notified' : 'Subscription cancelled');
    });
  }

  cancelSub(s: any) {
    if (this.confirmId !== s.id) { this.confirmId = s.id; return; }
    this.update(s, 'CANCELLED');
  }
}
