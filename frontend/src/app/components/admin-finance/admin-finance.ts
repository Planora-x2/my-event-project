import { Component, OnInit } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { EventService } from '../../services/event/event';
import { AuthService } from '../../services/auth/auth';
import { PaymentService } from '../../services/payment/payment.service';
import { ToastService } from '../../services/toast/toast';

@Component({
  selector: 'app-admin-finance',
  standalone: true,
  imports: [CommonModule, FormsModule],
  template: `
    <h1>Finance operations</h1>
    <p class="sub">Marketplace split settlements, vendor payment onboarding, refunds, daily reconciliation &amp; double-entry ledger.</p>

    <div class="grid">
      <div class="card"><div class="big">{{ authService.formatMoney(collectedTotal) }}</div>Collected</div>
      <div class="card"><div class="big">{{ authService.formatMoney(refundedTotal) }}</div>Refunded</div>
      <div class="card"><div class="big">{{ authService.formatMoney(platformFees) }}</div>Platform commission (4%)</div>
      <div class="card"><div class="big">{{ monitor?.transfers?.length || 0 }}</div>Split transfers</div>
    </div>

    <!-- Vendor Provider Onboarding Approvals -->
    <div class="card scroll" style="margin-top: 14px;">
      <h3>Vendor payment onboarding (Option B)</h3>
      <div *ngIf="!monitor?.vendor_accounts?.length" class="empty">No vendor payment onboarding submissions yet.</div>
      <table *ngIf="monitor?.vendor_accounts?.length">
        <tr><th>Vendor</th><th>Provider</th><th>Account Ref</th><th>Status</th><th></th></tr>
        <tr *ngFor="let va of monitor.vendor_accounts">
          <td><b>{{ va.vendor_name }}</b> · {{ va.business_name }}</td>
          <td>{{ va.provider }}</td>
          <td><code>{{ va.provider_account_id }}</code></td>
          <td><span class="tag" [class.ok]="va.onboarding_status === 'APPROVED'" [class.bad]="va.onboarding_status === 'RESTRICTED' || va.onboarding_status === 'REJECTED'">{{ va.onboarding_status }}</span></td>
          <td class="acts">
            <button type="button" class="btn sm" *ngIf="va.onboarding_status !== 'APPROVED'" (click)="setOnboardingStatus(va.vendor, 'APPROVED')">Approve</button>
            <button type="button" class="btn danger sm" *ngIf="va.onboarding_status !== 'RESTRICTED'" (click)="setOnboardingStatus(va.vendor, 'RESTRICTED')">Restrict</button>
          </td>
        </tr>
      </table>
    </div>

    <!-- Refund Queue -->
    <div class="card scroll" style="margin-top: 14px;">
      <h3>Refund requests</h3>
      <div *ngIf="!monitor?.refunds?.length" class="empty">No refund requests.</div>
      <table *ngIf="monitor?.refunds?.length">
        <tr><th>Booking</th><th>Requester</th><th>Amount</th><th>Policy Tier</th><th>Status</th><th></th></tr>
        <tr *ngFor="let r of monitor.refunds">
          <td>{{ r.event_title }}</td>
          <td>{{ r.requested_by_name }}</td>
          <td>{{ authService.formatMoney(r.amount_inr) }}</td>
          <td>{{ r.policy_tier_label || r.reason }}</td>
          <td><span class="tag" [class.ok]="r.status === 'PROCESSED'">{{ r.status }}</span></td>
          <td>
            <button type="button" class="btn sm" *ngIf="r.status === 'REQUESTED'" (click)="approveRefund(r.id)">Approve &amp; refund</button>
          </td>
        </tr>
      </table>
    </div>

    <!-- Daily Reconciliation -->
    <div class="card scroll" style="margin-top: 14px;">
      <div style="display: flex; justify-content: space-between; align-items: center; gap: 8px; margin-bottom: 8px;">
        <h3>Daily reconciliation</h3>
        <button type="button" class="btn sm" (click)="runRecon()">Run reconciliation now</button>
      </div>
      <div *ngIf="reconciliations.length === 0" class="empty">Run reconciliation to compare captured payments, transfers, and ledger balances.</div>
      <table *ngIf="reconciliations.length > 0">
        <tr><th>Ref</th><th>Provider</th><th>Checked</th><th>Diff (Paise)</th><th>Status</th></tr>
        <tr *ngFor="let rec of reconciliations">
          <td><code>{{ rec.statement_reference }}</code></td>
          <td>{{ rec.provider }}</td>
          <td>{{ rec.checked_transactions }}</td>
          <td>{{ rec.difference_paise }}</td>
          <td><span class="tag" [class.ok]="rec.status === 'MATCHED'" [class.bad]="rec.status !== 'MATCHED'">{{ rec.status }}</span></td>
        </tr>
      </table>
    </div>

    <!-- Immutable Double-Entry Ledger -->
    <div class="card scroll" style="margin-top: 14px;">
      <h3>Immutable double-entry ledger (paise)</h3>
      <div *ngIf="ledgerTx.length === 0" class="empty">Ledger entries post automatically upon captured split payments and refunds.</div>
      <div *ngFor="let ltx of ledgerTx" style="padding: 8px 0; border-bottom: 1px solid var(--border);">
        <div style="display: flex; justify-content: space-between; font-size: 13px;">
          <b>{{ ltx.description }}</b>
          <code>{{ ltx.external_event_ref }}</code>
        </div>
        <div style="display: flex; flex-wrap: wrap; gap: 8px; margin-top: 4px; font-size: 12px;">
          <span class="tag" *ngFor="let e of ltx.entries">
            {{ e.direction }} · {{ e.account_name }}: ₹{{ (e.amount_paise / 100) | number:'1.2-2' }}
          </span>
        </div>
      </div>
    </div>

    <!-- Legacy Transactions & Manual Refund Modal -->
    <div class="card scroll" style="margin-top: 14px;">
      <h3>Captured transactions</h3>
      <div *ngIf="payments.length === 0" class="empty">No transactions.</div>
      <table *ngIf="payments.length > 0">
        <tr><th>ID</th><th>Booking</th><th>Payer</th><th>Amount</th><th>Method</th><th></th></tr>
        <tr *ngFor="let p of payments">
          <td>{{ p.transaction_id }}</td>
          <td>{{ p.event_title }}</td>
          <td>{{ p.payer_name || '—' }}</td>
          <td>{{ p.kind === 'REFUND' ? '−' : '' }}{{ authService.formatMoney(p.amount) }}</td>
          <td>{{ p.kind === 'REFUND' ? 'Refund' : p.method }}</td>
          <td>
            <button type="button" class="btn ghost sm" *ngIf="p.kind !== 'REFUND'" (click)="openRefund(p)">Refund</button>
          </td>
        </tr>
      </table>
    </div>

    <div class="modal" *ngIf="refundTarget">
      <div class="card">
        <h3>Issue a refund</h3>
        <p class="sub">{{ refundTarget.event_title }} · {{ refundTarget.payer_name }}</p>
        <label>Amount ({{ authService.getCurrency() }})</label>
        <input type="number" [(ngModel)]="refundDisplayAmt" min="1" />
        <label>Reason</label>
        <select [(ngModel)]="refundReason">
          <option>Service not delivered</option>
          <option>Dispute resolved</option>
          <option>Duplicate payment</option>
          <option>Goodwill</option>
        </select>
        <div class="err">{{ refundError }}</div>
        <div class="acts">
          <button type="button" class="btn" (click)="submitRefund()">Issue refund</button>
          <button type="button" class="btn ghost" (click)="refundTarget = null">Close</button>
        </div>
      </div>
    </div>
  `
})
export class AdminFinanceComponent implements OnInit {
  summary: any = { collected: 0, refunded: 0, platform_fees: 0, pending_payouts: 0 };
  monitor: any = null;
  reconciliations: any[] = [];
  ledgerTx: any[] = [];
  payments: any[] = [];
  refundTarget: any = null;
  refundDisplayAmt = 0;
  refundReason = 'Service not delivered';
  refundError = '';

  constructor(
    private eventService: EventService,
    private paymentService: PaymentService,
    public authService: AuthService,
    private toast: ToastService
  ) {}

  ngOnInit() {
    this.loadAll();
  }

  loadAll() {
    this.eventService.getPaymentsSummary().subscribe(s => this.summary = s);
    this.eventService.getPayments().subscribe(p => this.payments = p);
    this.paymentService.getAdminPaymentsMonitor().subscribe(m => this.monitor = m);
    this.paymentService.getReconciliations().subscribe(r => this.reconciliations = r);
    this.paymentService.getLedgerTransactions().subscribe(l => this.ledgerTx = l);
  }

  get collectedTotal(): number { return this.summary.collected || 0; }
  get refundedTotal(): number { return this.summary.refunded || 0; }
  get platformFees(): number { return this.summary.platform_fees || 0; }

  setOnboardingStatus(vendorId: number, statusVal: string) {
    this.paymentService.approveVendorOnboarding(vendorId, statusVal).subscribe(() => {
      this.toast.show(`Vendor payment onboarding set to ${statusVal}`);
      this.loadAll();
    });
  }

  approveRefund(refundId: number) {
    this.paymentService.approveRefund(refundId).subscribe({
      next: () => {
        this.toast.show('Refund processed & posted to ledger');
        this.loadAll();
      },
      error: (err) => this.toast.show(err.error?.error || 'Refund failed', 'warning')
    });
  }

  runRecon() {
    this.paymentService.runReconciliation().subscribe(() => {
      this.toast.show('Daily reconciliation complete');
      this.loadAll();
    });
  }

  openRefund(p: any) {
    this.refundTarget = p;
    const rate = this.authService.getCurrency() === '₹' ? 83 : 1;
    this.refundDisplayAmt = Math.round(Number(p.amount || 0) * rate);
    this.refundError = '';
  }

  submitRefund() {
    const rate = this.authService.getCurrency() === '₹' ? 83 : 1;
    const usdAmount = Number((this.refundDisplayAmt / rate).toFixed(2));
    this.eventService.issueRefund(this.refundTarget.id, usdAmount, this.refundReason).subscribe({
      next: () => {
        this.refundTarget = null;
        this.toast.show('Refund issued');
        this.loadAll();
      },
      error: (err) => { this.refundError = err.error?.error || 'Could not issue refund.'; }
    });
  }
}
