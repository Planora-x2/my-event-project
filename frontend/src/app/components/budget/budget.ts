import { Component, OnInit } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { PlanningService } from '../../services/planning/planning.service';
import { EventService } from '../../services/event/event';
import { AuthService } from '../../services/auth/auth';
import { PaymentService } from '../../services/payment/payment.service';
import { ToastService } from '../../services/toast/toast';

@Component({
  selector: 'app-budget',
  standalone: true,
  imports: [CommonModule, FormsModule],
  template: `
    <h1>Budget</h1>
    <p class="sub">Confirmed bookings fill this in automatically.</p>

    <div class="grid">
      <div class="card"><div class="big">{{ authService.formatMoney(totalBudget) }}</div>Total budget</div>
      <div class="card"><div class="big">{{ authService.formatMoney(committedTotal) }}</div>Committed</div>
      <div class="card"><div class="big">{{ authService.formatMoney(paidTotal) }}</div>Paid so far</div>
      <div class="card">
        <div class="big" [style.color]="totalBudget < committedTotal ? 'var(--bad)' : 'var(--primary)'">
          {{ authService.formatMoney(totalBudget - committedTotal) }}
        </div>
        Remaining
      </div>
    </div>

    <div class="card scroll" style="margin-top: 14px;">
      <h3>By category</h3>
      <table>
        <tr>
          <th>Category</th>
          <th>Planned ({{ authService.getCurrency() }})</th>
          <th>Committed</th>
          <th style="width: 30%;">Used</th>
        </tr>
        <tr *ngFor="let b of budgets">
          <td>{{ b.category }}</td>
          <td>
            <input
              type="number"
              [ngModel]="displayPlanned(b)"
              (change)="saveBudget(b, $event)"
              min="0"
              style="max-width: 130px;" />
          </td>
          <td>{{ authService.formatMoney(spentForCategory(b.category)) }}</td>
          <td>
            <div class="bar"
                 [style.width.%]="percentUsed(b)"
                 [style.background]="percentUsed(b) > 100 ? 'var(--bad)' : 'var(--primary)'">
            </div>
            <small>{{ rawPercentUsed(b) }}%</small>
          </td>
        </tr>
      </table>
    </div>

    <div class="card scroll" style="margin-top: 14px;">
      <h3>Bookings</h3>
      <div *ngIf="activeBookings.length === 0" class="empty">
        No confirmed bookings yet. Accept a quote to see it here.
      </div>
      <table *ngIf="activeBookings.length > 0">
        <tr><th>Service</th><th>Quote</th><th>Deposit</th><th>Status</th><th></th></tr>
        <tr *ngFor="let e of activeBookings">
          <td>
            {{ e.event_details?.title }}
            <div *ngIf="e.reschedule_status === 'PENDING'">
              <small *ngIf="e.reschedule_by === 'USER'">Reschedule to {{ e.reschedule_date }} waiting for vendor</small>
              <ng-container *ngIf="e.reschedule_by === 'CLIENT'">
                <small>Vendor proposed {{ e.reschedule_date }}</small>
                <button type="button" class="btn sm" (click)="respondReschedule(e, 'approve')">Approve</button>
                <button type="button" class="btn ghost sm" (click)="respondReschedule(e, 'decline')">Decline</button>
              </ng-container>
            </div>
          </td>
          <td>{{ authService.formatMoney(e.quote_amount) }}</td>
          <td>{{ authService.formatMoney(e.deposit_amount) }}</td>
          <td><span class="tag ok">{{ e.is_paid_full ? 'Paid in full' : e.status }}</span></td>
          <td class="acts">
            <button type="button" class="btn ghost sm" (click)="openPaymentPlan(e.id)">Instalments</button>
            <a [href]="eventService.getQuotationPdfUrl(e.id)" target="_blank" class="btn ghost sm">Quotation PDF</a>
            <button type="button" class="btn sm" *ngIf="e.status === 'CONFIRMED' && !e.is_paid_full" (click)="openPayBalance(e)">
              Pay balance {{ authService.formatMoney((e.quote_amount || 0) - (e.deposit_amount || 0)) }}
            </button>
            <button type="button" class="btn ghost sm" *ngIf="e.status === 'CONFIRMED'" (click)="openReschedule(e)">Reschedule</button>
            <button type="button" class="btn ghost sm" (click)="disputeEnquiry = e; disputeReason = ''; modalError = ''">Dispute</button>
            <button type="button" class="btn danger sm" *ngIf="e.status === 'CONFIRMED'" (click)="openCancel(e)">Cancel</button>
          </td>
        </tr>
      </table>
    </div>

    <div class="card scroll" style="margin-top: 14px;">
      <h3>Payments</h3>
      <div *ngIf="payments.length === 0" class="empty">No payments yet.</div>
      <div *ngFor="let p of payments" style="display: flex; justify-content: space-between; align-items: center; gap: 8px; padding: 6px 0; border-bottom: 1px solid var(--border);">
        <span><b>{{ p.transaction_id }}</b> · {{ p.kind === 'REFUND' ? '−' : '' }}{{ authService.formatMoney(p.amount) }} · {{ p.method }} · {{ p.event_title }}</span>
        <button type="button" class="btn ghost sm" (click)="viewReceipt(p.id)">Receipt</button>
      </div>
    </div>

    <!-- Option B Milestones & Receipt Modals -->
    <div class="modal" *ngIf="planSummary">
      <div class="card" style="max-width: 560px;">
        <h3>{{ planSummary.booking_ref }} · {{ planSummary.service_title }}</h3>
        <p class="sub">
          Vendor onboarding: <b>{{ planSummary.vendor_onboarding_status }}</b> · Policy: {{ planSummary.current_refund_policy_label }}
        </p>
        <div *ngIf="!planSummary.plan?.terms_accepted_at" style="margin-bottom: 10px;">
          <button type="button" class="btn sm" (click)="acceptQuoteTerms(planSummary.enquiry_id)">Accept Quote Terms &amp; Cancellation Policy</button>
        </div>
        <table>
          <tr><th>Instalment</th><th>Due</th><th>Amount</th><th>Status</th><th></th></tr>
          <tr *ngFor="let m of planSummary.plan?.milestones || []">
            <td>{{ m.description }}</td>
            <td>{{ m.due_date || 'Upon booking' }}</td>
            <td>{{ authService.formatMoney(m.amount_inr) }}</td>
            <td><span class="tag" [class.ok]="m.status === 'CAPTURED'">{{ m.status }}</span></td>
            <td>
              <button type="button" class="btn sm" *ngIf="m.status === 'PENDING' && planSummary.vendor_payment_eligible" (click)="initiateMilestoneCheckout(m.id)">Checkout</button>
            </td>
          </tr>
        </table>
        <div class="acts" style="margin-top: 10px;">
          <button type="button" class="btn ghost" (click)="planSummary = null">Close</button>
        </div>
      </div>
    </div>

    <div class="modal" *ngIf="activeReceipt">
      <div class="card">
        <h3>Payment receipt · {{ activeReceipt.booking_reference }}</h3>
        <p class="sub">{{ activeReceipt.notice }}</p>
        <p><b>Vendor:</b> {{ activeReceipt.vendor_name }}<br/>
           <b>Service:</b> {{ activeReceipt.service_title }}<br/>
           <b>Amount:</b> {{ authService.formatMoney(activeReceipt.amount_inr) }} ({{ activeReceipt.payment_method }})<br/>
           <b>Provider Ref:</b> <code>{{ activeReceipt.provider_reference }}</code><br/>
           <b>Milestone:</b> {{ activeReceipt.milestone }}<br/>
           <b>Remaining Balance:</b> {{ authService.formatMoney(activeReceipt.remaining_balance_inr) }}</p>
        <div class="acts"><button type="button" class="btn ghost" (click)="activeReceipt = null">Close</button></div>
      </div>
    </div>

    <div class="card scroll" style="margin-top: 14px;" *ngIf="cancelledBookings.length > 0">
      <h3>Cancelled bookings</h3>
      <table>
        <tr><th>Service</th><th>Cancelled by</th><th>Reason</th><th>Refund</th></tr>
        <tr *ngFor="let e of cancelledBookings">
          <td>{{ e.event_details?.title }}</td>
          <td>{{ e.cancelled_by === 'CLIENT' ? 'Vendor' : 'You' }}</td>
          <td>{{ e.cancel_reason }}</td>
          <td>{{ authService.formatMoney(e.refund_amount) }} <small>5–7 days</small></td>
        </tr>
      </table>
    </div>

    <!-- Balance Payment Modal -->
    <div class="modal" *ngIf="payModalEnquiry">
      <div class="card">
        <h3>Pay {{ authService.formatMoney((payModalEnquiry.quote_amount || 0) - (payModalEnquiry.deposit_amount || 0)) }}</h3>
        <p class="sub">{{ payModalEnquiry.event_details?.title }} · Balance</p>
        <div class="chips">
          <button type="button" class="chip" [attr.aria-pressed]="payMethod === 'UPI'" (click)="payMethod = 'UPI'; modalError = ''">UPI</button>
          <button type="button" class="chip" [attr.aria-pressed]="payMethod === 'CARD'" (click)="payMethod = 'CARD'; modalError = ''">Card</button>
          <button type="button" class="chip" [attr.aria-pressed]="payMethod === 'NB'" (click)="payMethod = 'NB'; modalError = ''">Net banking</button>
        </div>
        <ng-container *ngIf="payMethod === 'UPI'">
          <label>UPI ID</label>
          <input type="text" [(ngModel)]="upiId" placeholder="name@bank" />
        </ng-container>
        <ng-container *ngIf="payMethod === 'CARD'">
          <label>Card number</label>
          <input type="text" [(ngModel)]="cardNumber" placeholder="1234 5678 9012 3456" />
        </ng-container>
        <div class="err">{{ modalError }}</div>
        <div class="acts">
          <button type="button" class="btn" (click)="submitBalance()">Pay balance</button>
          <button type="button" class="btn ghost" (click)="payModalEnquiry = null">Cancel</button>
        </div>
      </div>
    </div>

    <!-- Reschedule Modal -->
    <div class="modal" *ngIf="rescheduleEnquiry">
      <div class="card">
        <h3>Request a new date</h3>
        <p class="sub">{{ rescheduleEnquiry.event_details?.title }} · currently {{ rescheduleEnquiry.event_date || 'not set' }}</p>
        <label>New date</label>
        <input type="date" [(ngModel)]="newDate" />
        <div class="err">{{ modalError }}</div>
        <div class="acts">
          <button type="button" class="btn" (click)="submitReschedule()">Send request</button>
          <button type="button" class="btn ghost" (click)="rescheduleEnquiry = null">Close</button>
        </div>
      </div>
    </div>

    <!-- Cancel Modal -->
    <div class="modal" *ngIf="cancelEnquiry">
      <div class="card">
        <h3>Cancel booking</h3>
        <p class="sub">{{ cancelEnquiry.event_details?.title }}</p>
        <p class="sub">60+ days: 100% · 30–59 days: 50% · under 30 days: 0% (minus 2% fee).</p>
        <label>Reason</label>
        <select [(ngModel)]="cancelReason">
          <option>Change of plans</option>
          <option>Found another vendor</option>
          <option>Date changed</option>
          <option>Other</option>
        </select>
        <label class="ck"><input type="checkbox" [(ngModel)]="cancelConfirmed" /> I understand this cannot be undone</label>
        <div class="err">{{ modalError }}</div>
        <div class="acts">
          <button type="button" class="btn danger" (click)="submitCancel()">Cancel booking</button>
          <button type="button" class="btn ghost" (click)="cancelEnquiry = null">Keep booking</button>
        </div>
      </div>
    </div>

    <!-- Dispute Modal -->
    <div class="modal" *ngIf="disputeEnquiry">
      <div class="card">
        <h3>Open a dispute</h3>
        <p class="sub">{{ disputeEnquiry.event_details?.title }}</p>
        <label>Describe the issue</label>
        <textarea rows="3" [(ngModel)]="disputeReason" placeholder="Explain billing, quality, or cancellation issue..."></textarea>
        <div class="err">{{ modalError }}</div>
        <div class="acts">
          <button type="button" class="btn" (click)="submitDispute()">Submit dispute</button>
          <button type="button" class="btn ghost" (click)="disputeEnquiry = null">Close</button>
        </div>
      </div>
    </div>
  `
})
export class BudgetComponent implements OnInit {
  budgets: any[] = [];
  enquiries: any[] = [];
  payments: any[] = [];

  payModalEnquiry: any = null;
  payMethod: 'UPI' | 'CARD' | 'NB' = 'UPI';
  upiId = '';
  cardNumber = '';

  rescheduleEnquiry: any = null;
  newDate = '';

  cancelEnquiry: any = null;
  cancelReason = 'Change of plans';
  cancelConfirmed = false;
  disputeEnquiry: any = null;
  disputeReason = '';
  modalError = '';
  planSummary: any = null;
  activeReceipt: any = null;

  constructor(
    private planningService: PlanningService,
    public eventService: EventService,
    public authService: AuthService,
    private paymentService: PaymentService,
    private toast: ToastService
  ) {}

  ngOnInit() {
    this.loadAll();
  }

  loadAll() {
    this.planningService.getBudgets().subscribe(b => this.budgets = b);
    this.eventService.getEnquiries().subscribe(e => this.enquiries = e);
    this.eventService.getPayments().subscribe(p => this.payments = p);
  }

  openPaymentPlan(enquiryId: number) {
    this.paymentService.getBookingPaymentSummary(enquiryId).subscribe(s => this.planSummary = s);
  }

  acceptQuoteTerms(enquiryId: number) {
    this.paymentService.acceptQuoteTerms(enquiryId).subscribe(() => {
      this.toast.show('Quotation & cancellation policy accepted');
      this.openPaymentPlan(enquiryId);
    });
  }

  initiateMilestoneCheckout(milestoneId: number) {
    this.paymentService.checkoutMilestone(milestoneId).subscribe({
      next: (res) => {
        this.toast.show(`Order ${res.provider_order_id} initiated via ${res.provider}. Awaiting authoritative confirmation.`);
        if (this.planSummary) this.openPaymentPlan(this.planSummary.enquiry_id);
      },
      error: (err) => this.toast.show(err.error?.error || 'Checkout blocked', 'warning')
    });
  }

  viewReceipt(paymentId: number) {
    this.paymentService.getPaymentReceipt(paymentId).subscribe(r => this.activeReceipt = r);
  }

  get activeBookings(): any[] {
    return this.enquiries.filter(e => !e.is_cancelled && (e.status === 'CONFIRMED' || e.status === 'COMPLETED'));
  }

  get cancelledBookings(): any[] {
    return this.enquiries.filter(e => e.is_cancelled);
  }

  get totalBudget(): number {
    return this.budgets.reduce((sum, b) => sum + Number(b.planned_amount || 0), 0);
  }

  get committedTotal(): number {
    return this.activeBookings.reduce((sum, e) => sum + Number(e.quote_amount || 0), 0);
  }

  get paidTotal(): number {
    return this.activeBookings.reduce((sum, e) => {
      if (e.status === 'COMPLETED' || e.is_paid_full) return sum + Number(e.quote_amount || 0);
      return sum + Number(e.deposit_amount || 0);
    }, 0);
  }

  displayPlanned(b: any): number {
    const rate = this.authService.getCurrency() === '₹' ? 83 : 1;
    return Math.round(Number(b.planned_amount || 0) * rate);
  }

  saveBudget(b: any, event: any) {
    const rate = this.authService.getCurrency() === '₹' ? 83 : 1;
    const raw = Math.max(0, Number(event.target.value || 0)) / rate;
    this.planningService.updateBudget(b.id, Number(raw.toFixed(2))).subscribe(u => {
      b.planned_amount = u.planned_amount;
      this.toast.show('Budget updated');
    });
  }

  spentForCategory(catName: string): number {
    const upper = catName.toUpperCase();
    return this.activeBookings
      .filter(e => {
        const c = (e.event_details?.category || '').toUpperCase();
        if (upper === 'OTHER') return !['PHOTOGRAPHY', 'BEAUTY', 'VENUES', 'RECEPTION'].includes(c);
        if (upper === 'VENUES') return c === 'VENUES' || c === 'RECEPTION';
        return c === upper;
      })
      .reduce((sum, e) => sum + Number(e.quote_amount || 0), 0);
  }

  rawPercentUsed(b: any): number {
    const planned = Number(b.planned_amount || 0);
    if (!planned) return 0;
    return Math.round((this.spentForCategory(b.category) / planned) * 100);
  }

  percentUsed(b: any): number {
    return Math.max(2, Math.min(100, this.rawPercentUsed(b)));
  }

  openPayBalance(e: any) {
    this.payModalEnquiry = e;
    this.modalError = '';
  }

  submitBalance() {
    if (this.payMethod === 'UPI' && !/^[\w.\-]{2,}@[a-z]{2,}$/i.test(this.upiId.trim())) {
      this.modalError = 'Enter a valid UPI ID, like name@bank.';
      return;
    }
    this.eventService.payBalance(this.payModalEnquiry.id, { method: this.payMethod, card_number: this.cardNumber }).subscribe({
      next: () => {
        this.payModalEnquiry = null;
        this.toast.show('Balance paid');
        this.loadAll();
      },
      error: (err) => { this.modalError = err.error?.error || 'Payment failed.'; }
    });
  }

  openReschedule(e: any) {
    this.rescheduleEnquiry = e;
    this.newDate = '';
    this.modalError = '';
  }

  submitReschedule() {
    if (!this.newDate) { this.modalError = 'Pick a new date.'; return; }
    this.eventService.requestReschedule(this.rescheduleEnquiry.id, this.newDate).subscribe({
      next: () => {
        this.rescheduleEnquiry = null;
        this.toast.show('Reschedule request sent');
        this.loadAll();
      },
      error: (err) => { this.modalError = err.error?.error || 'Could not request reschedule.'; }
    });
  }

  respondReschedule(e: any, decision: 'approve' | 'decline') {
    this.eventService.respondReschedule(e.id, decision).subscribe(() => {
      this.toast.show(decision === 'approve' ? 'New date confirmed' : 'Request declined');
      this.loadAll();
    });
  }

  openCancel(e: any) {
    this.cancelEnquiry = e;
    this.cancelConfirmed = false;
    this.modalError = '';
  }

  submitCancel() {
    if (!this.cancelConfirmed) { this.modalError = 'Please confirm to continue.'; return; }
    this.eventService.cancelEnquiryBooking(this.cancelEnquiry.id, this.cancelReason).subscribe({
      next: () => {
        this.cancelEnquiry = null;
        this.toast.show('Booking cancelled');
        this.loadAll();
      },
      error: (err) => { this.modalError = err.error?.error || 'Cancellation failed.'; }
    });
  }

  submitDispute() {
    if (!this.disputeReason.trim()) { this.modalError = 'Describe the issue first.'; return; }
    this.eventService.createDispute(this.disputeEnquiry.id, this.disputeReason.trim()).subscribe({
      next: () => {
        this.disputeEnquiry = null;
        this.toast.show('Dispute opened for admin review');
      },
      error: (err) => { this.modalError = err.error?.error || 'Could not submit dispute.'; }
    });
  }
}
