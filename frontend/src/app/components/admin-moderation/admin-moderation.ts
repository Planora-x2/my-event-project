import { Component, OnInit } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { AuthService } from '../../services/auth/auth';
import { EventService } from '../../services/event/event';
import { ToastService } from '../../services/toast/toast';

@Component({
  selector: 'app-admin-moderation',
  standalone: true,
  imports: [CommonModule, FormsModule],
  template: `
    <h1>Verification, Disputes &amp; Audit</h1>
    <p class="sub">Verify vendors, resolve customer disputes, flag risky listings, and monitor audit history.</p>

    <div class="card scroll" style="margin-bottom: 14px;">
      <h3>Vendor verification requests</h3>
      <div *ngIf="pendingVerifications.length === 0" class="empty">No pending requests.</div>
      <div *ngFor="let v of pendingVerifications" class="chips" style="margin: 8px 0;">
        <b>{{ v.client_name }}</b>
        <small style="color: var(--text-muted);">GSTIN {{ v.gstin }} · {{ v.doc_names?.join(', ') }}</small>
        <span class="gap"></span>
        <button type="button" class="btn sm" (click)="approveVer(v)">Approve</button>
        <button type="button" class="btn danger sm" (click)="rejectVer(v)">Reject</button>
      </div>
    </div>

    <div class="card scroll" style="margin-bottom: 14px;">
      <h3>Disputes &amp; Risk Monitoring</h3>
      <div *ngIf="disputes.length === 0" class="empty">No disputes open.</div>
      <table *ngIf="disputes.length > 0">
        <tr><th>Service</th><th>Raised by</th><th>Reason</th><th>Status</th><th></th></tr>
        <tr *ngFor="let d of disputes">
          <td>{{ d.event_title }}</td>
          <td>{{ d.raised_by_name }}</td>
          <td>{{ d.reason }}</td>
          <td><span class="tag" [class.ok]="d.status === 'RESOLVED'" [class.bad]="d.status === 'OPEN'">{{ d.status }}</span></td>
          <td class="acts">
            <button type="button" class="btn sm" *ngIf="d.status === 'OPEN' || d.status === 'UNDER_REVIEW'" (click)="resolveDispute(d, 'RESOLVED')">
              Resolve
            </button>
            <button type="button" class="btn ghost sm" *ngIf="d.status === 'OPEN'" (click)="resolveDispute(d, 'CLOSED')">
              Close
            </button>
          </td>
        </tr>
      </table>
    </div>

    <div class="card scroll">
      <h3>Listings</h3>
      <table>
        <tr><th>Listing</th><th>Vendor</th><th>Status</th><th></th></tr>
        <tr *ngFor="let s of events">
          <td>{{ s.title }}</td>
          <td>{{ s.client_details?.username || '—' }}</td>
          <td>
            <span class="tag" [class.ok]="s.is_verified">{{ s.is_verified ? 'Verified' : 'Unverified' }}</span>
            <span class="tag bad" *ngIf="s.is_flagged" style="margin-left: 4px;">Flagged: image</span>
          </td>
          <td class="acts">
            <button type="button" class="btn sm" (click)="toggleVerify(s)">
              {{ s.is_verified ? 'Remove badge' : 'Verify' }}
            </button>
            <button type="button" class="btn ghost sm" (click)="toggleFlag(s)">
              {{ s.is_flagged ? 'Clear flag' : 'Flag image' }}
            </button>
          </td>
        </tr>
      </table>
    </div>

    <div class="card" style="margin-top: 14px;">
      <h3>Audit log</h3>
      <div *ngIf="auditLogs.length === 0" class="empty">No actions yet.</div>
      <p *ngFor="let x of auditLogs" style="margin: 6px 0;">
        <b>{{ x.actor_name }}</b> {{ x.action }}
        <small style="color: var(--text-muted);">{{ x.created_at | date:'short' }}</small>
      </p>
    </div>
  `
})
export class AdminModerationComponent implements OnInit {
  verifications: any[] = [];
  disputes: any[] = [];
  events: any[] = [];
  auditLogs: any[] = [];

  constructor(
    private authService: AuthService,
    private eventService: EventService,
    private toast: ToastService
  ) {}

  ngOnInit() {
    this.loadAll();
  }

  loadAll() {
    this.authService.getVerifications().subscribe(v => this.verifications = v);
    this.eventService.getDisputes().subscribe(d => this.disputes = d);
    this.eventService.getEvents().subscribe(e => this.events = e);
    this.authService.getAuditLogs().subscribe(a => this.auditLogs = a);
  }

  get pendingVerifications(): any[] {
    return this.verifications.filter(v => v.status === 'PENDING');
  }

  approveVer(v: any) {
    this.authService.approveVerification(v.id).subscribe(() => {
      this.toast.show('Vendor verified');
      this.loadAll();
    });
  }

  rejectVer(v: any) {
    this.authService.rejectVerification(v.id, 'GSTIN or documents could not be matched').subscribe(() => {
      this.toast.show('Verification rejected');
      this.loadAll();
    });
  }

  resolveDispute(d: any, status: string) {
    this.eventService.resolveDispute(d.id, status, 'Reviewed by platform admin').subscribe(() => {
      this.toast.show(`Dispute marked ${status}`);
      this.loadAll();
    });
  }

  toggleVerify(s: any) {
    this.eventService.toggleVerifyEvent(s.id).subscribe(res => {
      s.is_verified = res.is_verified;
      this.authService.getAuditLogs().subscribe(a => this.auditLogs = a);
    });
  }

  toggleFlag(s: any) {
    this.eventService.toggleFlagEvent(s.id).subscribe(res => {
      s.is_flagged = res.is_flagged;
      this.authService.getAuditLogs().subscribe(a => this.auditLogs = a);
    });
  }
}
