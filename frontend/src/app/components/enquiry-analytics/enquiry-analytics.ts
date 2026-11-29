import { Component, OnInit } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { EventService } from '../../services/event/event';
import { AuthService } from '../../services/auth/auth';
import { ToastService } from '../../services/toast/toast';

@Component({
  selector: 'app-enquiry-analytics',
  standalone: true,
  imports: [CommonModule, FormsModule],
  templateUrl: './enquiry-analytics.html',
  styleUrl: './enquiry-analytics.css'
})
export class EnquiryAnalyticsComponent implements OnInit {
  enquiries: any[] = [];
  filter: 'ALL' | 'NEW' | 'LIVE' | 'DONE' = 'ALL';
  stages = ['Sent', 'Accepted', 'Quote', 'Confirmed', 'Completed'];

  // Quotation & PDF builder modal
  quoteTarget: any = null;
  quoteItems: { description: string; qty: number; unit_price: number }[] = [];
  quoteDiscount = 0;
  quoteTaxRate = 0;
  quoteValidUntil = '';
  quoteNotes = 'Thank you for enquiring with Eternally Yours.';
  quoteTerms = '20% deposit confirms your event date. Balance due prior to event.';

  rescheduleTarget: any = null;
  newDate = '';
  cancelTarget: any = null;
  cancelReason = 'Unavailable on the date';
  cancelConfirmed = false;
  modalError = '';

  constructor(
    public eventService: EventService,
    public authService: AuthService,
    private toast: ToastService
  ) {}

  ngOnInit() {
    this.loadEnquiries();
  }

  loadEnquiries() {
    this.eventService.getEnquiries().subscribe(list => this.enquiries = list);
  }

  get filteredEnquiries(): any[] {
    return this.enquiries.filter(e => {
      if (this.filter === 'NEW') return e.status === 'PENDING' && !e.is_cancelled;
      if (this.filter === 'LIVE') return !e.is_cancelled && ['ACCEPTED', 'RESPONDED', 'SCHEDULED', 'QUOTE', 'CONFIRMED'].includes(e.status);
      if (this.filter === 'DONE') return e.status === 'COMPLETED';
      return true;
    });
  }

  getStageIndex(status: string): number {
    const map: Record<string, number> = {
      PENDING: 0, RESPONDED: 1, ACCEPTED: 1, SCHEDULED: 1,
      QUOTE: 2, CONFIRMED: 3, COMPLETED: 4
    };
    return map[status] ?? 0;
  }

  accept(e: any) {
    this.eventService.acceptEnquiry(e.id).subscribe(updated => {
      Object.assign(e, updated);
      this.toast.show('Enquiry accepted');
    });
  }

  openQuoteModal(e: any) {
    this.quoteTarget = e;
    const base = Number(e.event_details?.price || 2500);
    const mult = e.package_tier === 'Gold' ? 1.6 : e.package_tier === 'Platinum' ? 2.4 : 1;
    this.quoteItems = e.quote_items?.length
      ? JSON.parse(JSON.stringify(e.quote_items))
      : [{ description: `${e.event_details?.title} (${e.package_tier || 'Silver'} Package)`, qty: 1, unit_price: Math.round(base * mult) }];
    this.quoteDiscount = Number(e.quote_discount || 0);
    this.quoteTaxRate = Number(e.quote_tax_rate || 0);
    this.quoteValidUntil = e.quote_valid_until || new Date(Date.now() + 30 * 864e5).toISOString().slice(0, 10);
    this.quoteNotes = e.quote_notes || 'Thank you for enquiring with us!';
    this.quoteTerms = e.quote_contract_terms || '20% deposit confirms your event date. Balance due prior to event.';
  }

  addQuoteItem() {
    this.quoteItems.push({ description: 'Add-on service', qty: 1, unit_price: 250 });
  }

  removeQuoteItem(idx: number) {
    if (this.quoteItems.length > 1) this.quoteItems.splice(idx, 1);
  }

  get quoteSubtotal(): number {
    return this.quoteItems.reduce((s, i) => s + Number(i.qty || 1) * Number(i.unit_price || 0), 0);
  }

  get quoteGrandTotal(): number {
    const taxable = Math.max(0, this.quoteSubtotal - Number(this.quoteDiscount || 0));
    return Math.round((taxable + taxable * (Number(this.quoteTaxRate || 0) / 100)) * 100) / 100;
  }

  submitQuotation() {
    if (!this.quoteTarget) return;
    this.eventService.sendQuote(this.quoteTarget.id, {
      quote_items: this.quoteItems,
      quote_discount: this.quoteDiscount,
      quote_tax_rate: this.quoteTaxRate,
      quote_valid_until: this.quoteValidUntil,
      quote_notes: this.quoteNotes,
      quote_contract_terms: this.quoteTerms
    }).subscribe(updated => {
      Object.assign(this.quoteTarget, updated);
      this.quoteTarget = null;
      this.toast.show('Quotation sent with PDF ready');
    });
  }

  complete(e: any) {
    this.eventService.completeEnquiry(e.id).subscribe(updated => {
      Object.assign(e, updated);
      this.toast.show('Marked as completed');
    });
  }

  respondReschedule(e: any, decision: 'approve' | 'decline') {
    this.eventService.respondReschedule(e.id, decision).subscribe(updated => {
      Object.assign(e, updated);
      this.toast.show(decision === 'approve' ? 'New date confirmed' : 'Request declined');
    });
  }

  submitReschedule() {
    if (!this.newDate) { this.modalError = 'Pick a new date.'; return; }
    this.eventService.requestReschedule(this.rescheduleTarget.id, this.newDate).subscribe({
      next: (u) => {
        Object.assign(this.rescheduleTarget, u);
        this.rescheduleTarget = null;
        this.toast.show('Reschedule request sent');
      },
      error: (err) => { this.modalError = err.error?.error || 'Could not request reschedule.'; }
    });
  }

  submitCancel() {
    if (!this.cancelConfirmed) { this.modalError = 'Please confirm to continue.'; return; }
    this.eventService.cancelEnquiryBooking(this.cancelTarget.id, this.cancelReason).subscribe({
      next: (u) => {
        Object.assign(this.cancelTarget, u);
        this.cancelTarget = null;
        this.toast.show('Booking cancelled');
      },
      error: (err) => { this.modalError = err.error?.error || 'Could not cancel.'; }
    });
  }
}
