import { Component, OnInit } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { EventService } from '../../services/event/event';
import { AuthService } from '../../services/auth/auth';
import { ToastService } from '../../services/toast/toast';

@Component({
  selector: 'app-client-analytics',
  standalone: true,
  imports: [CommonModule, FormsModule],
  templateUrl: './client-analytics.html',
  styleUrl: './client-analytics.css'
})
export class ClientAnalyticsComponent implements OnInit {
  events: any[] = [];
  enquiries: any[] = [];
  bookings: any[] = [];
  stages = ['PENDING', 'ACCEPTED', 'QUOTE', 'CONFIRMED', 'COMPLETED'];

  // GST Invoice Modal
  activeBooking: any = null;
  gstin = '';
  sacCode = '';
  gstRate = 18;
  placeOfSupply = 'Kerala';
  invError = '';

  constructor(
    private eventService: EventService,
    public authService: AuthService,
    private toast: ToastService
  ) {}

  ngOnInit() {
    this.loadData();
  }

  loadData() {
    this.eventService.getEvents(undefined, 'me').subscribe(e => this.events = e);
    this.eventService.getEnquiries().subscribe(e => this.enquiries = e);
    this.eventService.getClientBookings().subscribe(b => this.bookings = b);
  }

  get activeBookings(): any[] {
    return this.bookings.filter(b => b.status !== 'CANCELLED');
  }

  get totalRevenue(): number {
    return this.activeBookings.reduce((sum, b) => sum + Number(b.amount || b.event_details?.price || 0), 0);
  }

  get conversionRate(): number {
    if (!this.enquiries.length) return 0;
    const won = this.enquiries.filter(e => e.status === 'CONFIRMED' || e.status === 'COMPLETED').length;
    return Math.round((won / this.enquiries.length) * 100);
  }

  stageCount(st: string): number {
    return this.enquiries.filter(e => e.status === st).length;
  }

  barWidth(count: number, scale: number): number {
    return count ? Math.min(100, count * scale) : 3;
  }

  openInvoice(b: any) {
    this.activeBooking = b;
    this.invError = '';
    const inv = b.invoice;
    const userVer = this.authService.getCurrentUser()?.verification;
    this.gstin = inv?.gstin || userVer?.gstin || '';
    this.sacCode = inv?.sac_code || '';
    this.gstRate = inv?.gst_rate ?? 18;
    this.placeOfSupply = inv?.place_of_supply || 'Kerala';
  }

  get taxableInr(): number {
    const usd = Number(this.activeBooking?.amount || this.activeBooking?.event_details?.price || 0);
    return Math.round(usd * 83);
  }

  get gstInr(): number {
    return Math.round(this.taxableInr * (this.gstRate / 100));
  }

  get isIntraState(): boolean {
    const stateMap: Record<string, string> = { '32': 'Kerala', '29': 'Karnataka', '33': 'Tamil Nadu', '27': 'Maharashtra' };
    const sellerState = stateMap[this.gstin.slice(0, 2)] || 'Kerala';
    return sellerState === this.placeOfSupply;
  }

  saveInvoice() {
    this.invError = '';
    this.eventService.saveInvoice({
      booking: this.activeBooking.id,
      gstin: this.gstin.trim().toUpperCase(),
      sac_code: this.sacCode.trim(),
      gst_rate: Number(this.gstRate),
      place_of_supply: this.placeOfSupply
    }).subscribe({
      next: (inv) => {
        this.activeBooking.invoice = inv;
        this.activeBooking = null;
        this.toast.show(`Invoice ${inv.invoice_number} sent`);
      },
      error: (err) => {
        this.invError = err.error?.error || 'Could not save invoice.';
      }
    });
  }

  copyInvoiceText() {
    const txt = `Invoice ${this.activeBooking?.invoice?.invoice_number || '(draft)'}\n${this.activeBooking?.event_details?.title}\nTaxable value: INR ${this.taxableInr}\nGST ${this.gstRate}%: INR ${this.gstInr}\nTotal: INR ${this.taxableInr + this.gstInr}`;
    navigator.clipboard?.writeText(txt).catch(() => {});
    this.toast.show('Invoice text copied');
  }
}
