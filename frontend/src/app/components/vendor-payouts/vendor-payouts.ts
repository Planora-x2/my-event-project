import { Component, OnInit } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { EventService } from '../../services/event/event';
import { AuthService } from '../../services/auth/auth';
import { PaymentService } from '../../services/payment/payment.service';
import { ToastService } from '../../services/toast/toast';

@Component({
  selector: 'app-vendor-payouts',
  standalone: true,
  imports: [CommonModule, FormsModule],
  template: `
    <h1>Earnings &amp; settlements</h1>
    <p class="sub">
      Gateway-managed marketplace split settlements (Razorpay Route / Cashfree Easy Split) with configurable 4% platform commission.
    </p>

    <div class="grid">
      <div class="card"><div class="big">{{ authService.formatMoney(commSummary.gross_payments_inr || 0) }}</div>Gross customer payments</div>
      <div class="card"><div class="big">{{ authService.formatMoney(commSummary.platform_commission_inr || 0) }}</div>Platform commission (4%)</div>
      <div class="card"><div class="big">{{ authService.formatMoney(commSummary.vendor_share_inr || 0) }}</div>Vendor share (96%)</div>
      <div class="card"><div class="big" style="color: var(--ok);">{{ authService.formatMoney(commSummary.settled_inr || 0) }}</div>Settled by provider</div>
    </div>

    <div class="split" style="margin-top: 14px;">
      <!-- Provider Onboarding -->
      <div class="card">
        <div style="display: flex; justify-content: space-between; align-items: center; gap: 8px;">
          <h3>Payment provider onboarding</h3>
          <span class="tag" [class.ok]="providerAcct?.onboarding_status === 'APPROVED'" [class.bad]="providerAcct?.onboarding_status === 'RESTRICTED' || providerAcct?.onboarding_status === 'REJECTED'">
            {{ providerAcct?.onboarding_status || 'NOT_STARTED' }}
          </span>
        </div>
        <p class="sub" style="margin-bottom: 10px;">
          Only provider-approved linked merchant accounts receive split online bookings ({{ providerAcct?.settlement_schedule_label || 'T+2 working days' }}).
        </p>

        <div *ngIf="providerAcct?.provider_account_id" style="margin-bottom: 10px; font-size: 13px;">
          <b>Provider:</b> {{ providerAcct.provider }} · <b>Account Ref:</b> <code>{{ providerAcct.provider_account_id }}</code>
        </div>

        <label>Provider partner</label>
        <select [(ngModel)]="onbProvider">
          <option value="RAZORPAY_ROUTE">Razorpay Route</option>
          <option value="CASHFREE_EASY_SPLIT">Cashfree Easy Split</option>
        </select>

        <div class="two">
          <div><label>Business / Studio name</label><input type="text" [(ngModel)]="onbBusinessName" placeholder="Golden Hour Photography" /></div>
          <div><label>PAN (masked)</label><input type="text" [(ngModel)]="onbPan" maxlength="10" placeholder="ABCDE1234F" /></div>
        </div>
        <label>GSTIN (optional)</label>
        <input type="text" [(ngModel)]="onbGstin" maxlength="15" placeholder="32ABCDE1234F1Z5" />

        <p style="margin-top: 12px;">
          <button type="button" class="btn sm" (click)="submitOnboarding()">
            {{ providerAcct?.provider_account_id ? 'Update provider KYC' : 'Submit provider onboarding' }}
          </button>
        </p>
      </div>

      <!-- Settlement Bank Account -->
      <div class="card">
        <h3>Settlement bank account</h3>
        <ng-container *ngIf="bankAccount && !editingBank; else bankForm">
          <p style="margin: 8px 0;">
            {{ bankAccount.account_holder }}<br />
            •••• {{ bankAccount.account_number.slice(-4) }} · {{ bankAccount.ifsc_code }}
          </p>
          <button type="button" class="btn ghost sm" (click)="editingBank = true">Change bank account</button>
        </ng-container>

        <ng-template #bankForm>
          <label>Account holder</label>
          <input type="text" [(ngModel)]="holder" />
          <label>Account number</label>
          <input type="text" [(ngModel)]="accountNumber" />
          <label>IFSC</label>
          <input type="text" [(ngModel)]="ifscCode" maxlength="11" placeholder="SBIN0001234" />
          <div class="err">{{ bankError }}</div>
          <button type="button" class="btn sm" (click)="saveBank()">Save bank details</button>
        </ng-template>
      </div>
    </div>

    <!-- Separate Provider Settlement Lifecycle -->
    <div class="card scroll" style="margin-top: 14px;">
      <h3>Provider split transfers &amp; settlements</h3>
      <div *ngIf="settlements.length === 0" class="empty">No split transfers initiated yet.</div>
      <table *ngIf="settlements.length > 0">
        <tr><th>Booking</th><th>Tx Ref</th><th>Transfer ID</th><th>Vendor Share</th><th>Est. Settlement</th><th>Status</th></tr>
        <tr *ngFor="let s of settlements">
          <td>{{ s.event_title }}</td>
          <td><code>{{ s.transaction_id }}</code></td>
          <td><code>{{ s.provider_transfer_id || '—' }}</code></td>
          <td>{{ authService.formatMoney(s.amount_inr) }}</td>
          <td>{{ s.settled_at ? (s.settled_at | date:'mediumDate') : (s.estimated_settlement_date || 'T+2') }}</td>
          <td>
            <span class="tag" [class.ok]="s.status === 'SETTLED'" [class.bad]="s.status === 'FAILED' || s.status === 'REVERSED' || s.status === 'ON_HOLD'">
              {{ s.status }}
            </span>
          </td>
        </tr>
      </table>
    </div>

    <!-- Refund Adjustments -->
    <div class="card scroll" style="margin-top: 14px;" *ngIf="refunds.length > 0">
      <h3>Refund adjustments</h3>
      <table>
        <tr><th>Booking</th><th>Refund Amount</th><th>Reason</th><th>Status</th></tr>
        <tr *ngFor="let r of refunds">
          <td>{{ r.event_title }}</td>
          <td>{{ authService.formatMoney(r.amount_inr) }}</td>
          <td>{{ r.reason }}</td>
          <td><span class="tag">{{ r.status }}</span></td>
        </tr>
      </table>
    </div>
  `
})
export class VendorPayoutsComponent implements OnInit {
  providerAcct: any = null;
  commSummary: any = { gross_payments_inr: 0, platform_commission_inr: 0, vendor_share_inr: 0, settled_inr: 0, pending_settlement_inr: 0 };
  settlements: any[] = [];
  refunds: any[] = [];

  onbProvider = 'RAZORPAY_ROUTE';
  onbBusinessName = '';
  onbPan = '';
  onbGstin = '';

  bankAccount: any = null;
  editingBank = false;
  holder = '';
  accountNumber = '';
  ifscCode = '';
  bankError = '';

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
    this.paymentService.getVendorAccount().subscribe(a => {
      this.providerAcct = a;
      if (a?.provider) this.onbProvider = a.provider;
      if (a?.business_name) this.onbBusinessName = a.business_name;
      if (a?.gstin) this.onbGstin = a.gstin;
    });
    this.paymentService.getVendorCommissionSummary().subscribe(c => this.commSummary = c);
    this.paymentService.getVendorSettlements().subscribe(s => this.settlements = s);
    this.paymentService.getVendorRefunds().subscribe(r => this.refunds = r);
    this.authService.getBankAccounts().subscribe(b => {
      this.bankAccount = b[0] || null;
      if (this.bankAccount) {
        this.holder = this.bankAccount.account_holder;
        this.accountNumber = this.bankAccount.account_number;
        this.ifscCode = this.bankAccount.ifsc_code;
      }
    });
  }

  submitOnboarding() {
    this.paymentService.submitVendorOnboarding({
      provider: this.onbProvider,
      business_name: this.onbBusinessName,
      pan_masked: this.onbPan || 'XXXXX0000X',
      gstin: this.onbGstin,
    }).subscribe({
      next: (acct) => {
        this.providerAcct = acct;
        this.toast.show('Provider onboarding submitted for review');
      },
      error: (err) => this.toast.show(err.error?.error || 'Could not submit onboarding', 'warning')
    });
  }

  saveBank() {
    this.bankError = '';
    this.authService.saveBankAccount({
      account_holder: this.holder,
      account_number: this.accountNumber,
      ifsc_code: this.ifscCode
    }).subscribe({
      next: (b) => {
        this.bankAccount = b;
        this.editingBank = false;
        this.toast.show('Bank account saved');
      },
      error: (err) => {
        this.bankError = err.error?.error || 'Invalid bank details.';
      }
    });
  }
}
