import { Component, OnInit, OnDestroy } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, RouterModule } from '@angular/router';
import * as L from 'leaflet';
import { EventService } from '../../services/event/event';
import { AuthService } from '../../services/auth/auth';
import { InteractionService } from '../../services/interaction/interaction';
import { SavedVendorService } from '../../services/saved-vendor/saved-vendor';
import { ToastService } from '../../services/toast/toast';
import { API_BASE } from '../../constants';

@Component({
  selector: 'app-event-detail',
  standalone: true,
  imports: [CommonModule, FormsModule, RouterModule],
  templateUrl: './event-detail.html',
  styleUrl: './event-detail.css'
})
export class EventDetailComponent implements OnInit, OnDestroy {
  private leafletMap: L.Map | null = null;
  event: any = null;
  comments: any[] = [];
  myEnquiry: any = null;
  currentUser: any = null;
  loading = true;

  packages = [
    { name: 'Silver', mult: 1 },
    { name: 'Gold', mult: 1.6 },
    { name: 'Platinum', mult: 2.4 }
  ];
  selectedPkg = 'Silver';

  enquiryName = '';
  enquiryPhone = '';
  enquiryDate = '';
  enquiryError = '';

  starRating = 0;
  reviewText = '';
  replyDrafts: Record<number, string> = {};

  // Payment modal
  payModalOpen = false;
  payMethod: 'UPI' | 'CARD' | 'NB' = 'UPI';
  upiId = '';
  cardNumber = '';
  cardExp = '';
  cardCvv = '';
  bankName = 'State Bank of India';
  payError = '';
  payBusy = false;
  payTxId = '';

  stages = ['Sent', 'Accepted', 'Quote', 'Confirmed', 'Completed'];

  constructor(
    private route: ActivatedRoute,
    public eventService: EventService,
    public authService: AuthService,
    private interactionService: InteractionService,
    public savedVendorService: SavedVendorService,
    private toast: ToastService
  ) {}

  ngOnDestroy() {
    this.leafletMap?.remove();
  }

  ngOnInit() {
    this.authService.currentUser$.subscribe(u => {
      this.currentUser = u;
      if (u && !this.enquiryName) this.enquiryName = u.username;
    });
    const id = this.route.snapshot.paramMap.get('id');
    if (id) {
      this.loadEvent(id);
    }
  }

  loadEvent(id: string | number) {
    this.loading = true;
    this.eventService.getEventById(id).subscribe({
      next: (ev) => {
        this.event = ev;
        this.loading = false;
        this.loadComments(ev.id);
        if (this.authService.getCurrentUser()) {
          this.loadMyEnquiry(ev.id);
        }
        setTimeout(() => this.initLeafletMap(), 50);
      },
      error: () => { this.loading = false; }
    });
  }

  loadComments(eventId: number) {
    this.interactionService.getComments(eventId).subscribe(c => this.comments = c);
  }

  loadMyEnquiry(eventId: number) {
    this.eventService.getEnquiries(undefined, String(eventId)).subscribe({
      next: (list) => {
        this.myEnquiry = list.find(e => !e.is_cancelled) || null;
      },
      error: () => {}
    });
  }

  getStageIndex(status: string): number {
    const map: Record<string, number> = {
      PENDING: 0, RESPONDED: 1, ACCEPTED: 1, SCHEDULED: 1,
      QUOTE: 2, CONFIRMED: 3, COMPLETED: 4
    };
    return map[status] ?? 0;
  }

  sendEnquiry() {
    if (!this.enquiryName.trim() || !this.enquiryPhone.trim()) {
      this.enquiryError = 'Add your name and mobile number.';
      return;
    }
    this.enquiryError = '';
    this.eventService.trackEnquiry(this.event.id, this.enquiryName.trim(), this.enquiryPhone.trim(), this.enquiryDate, this.selectedPkg).subscribe({
      next: (res) => {
        this.myEnquiry = res.enquiry;
        this.toast.show('Enquiry sent');
      },
      error: (err) => {
        this.enquiryError = err.error?.error || 'Could not send enquiry.';
      }
    });
  }

  reenquire() {
    if (!this.myEnquiry) return;
    this.eventService.reenquire(this.myEnquiry.id).subscribe(() => {
      this.toast.show('Vendor reminded');
    });
  }

  openPayModal() {
    this.payModalOpen = true;
    this.payError = '';
    this.payTxId = '';
  }

  submitDepositPayment() {
    if (this.payMethod === 'UPI' && !/^[\w.\-]{2,}@[a-z]{2,}$/i.test(this.upiId.trim())) {
      this.payError = 'Enter a valid UPI ID, like name@bank.';
      return;
    }
    if (this.payMethod === 'CARD') {
      const num = this.cardNumber.replace(/\s/g, '');
      if (!/^\d{16}$/.test(num)) { this.payError = 'Enter a 16-digit card number.'; return; }
      if (!/^(0[1-9]|1[0-2])\/\d{2}$/.test(this.cardExp)) { this.payError = 'Enter expiry as MM/YY.'; return; }
      if (!/^\d{3}$/.test(this.cardCvv)) { this.payError = 'Enter 3-digit CVV.'; return; }
    }
    this.payBusy = true;
    this.payError = '';
    this.eventService.payDeposit(this.myEnquiry.id, { method: this.payMethod, card_number: this.cardNumber }).subscribe({
      next: (res) => {
        this.payBusy = false;
        this.payTxId = res.transaction_id;
        this.myEnquiry = res.enquiry;
        this.toast.show('Deposit paid. Booking confirmed');
      },
      error: (err) => {
        this.payBusy = false;
        this.payError = err.error?.error || 'Payment declined.';
      }
    });
  }

  postReview() {
    if (!this.starRating || !this.reviewText.trim()) {
      this.toast.show('Add a rating and a review', 'warning');
      return;
    }
    this.eventService.rateEvent(this.event.id, this.starRating).subscribe(() => {
      this.interactionService.postComment(this.event.id, this.reviewText.trim()).subscribe(() => {
        this.reviewText = '';
        this.starRating = 0;
        this.toast.show('Review posted');
        this.loadEvent(this.event.id);
      });
    });
  }

  replyToReview(comment: any) {
    const text = (this.replyDrafts[comment.id] || '').trim();
    if (!text) return;
    this.interactionService.replyToComment(comment.id, text).subscribe((updated) => {
      comment.vendor_reply = updated.vendor_reply;
      this.replyDrafts[comment.id] = '';
      this.toast.show('Reply posted');
    });
  }

  getImageUrl(url: string | null): string {
    if (!url) return '';
    return url.startsWith('http') ? url : `${API_BASE}${url}`;
  }

  get canPostReview(): boolean {
    return !!this.myEnquiry && this.myEnquiry.status === 'COMPLETED';
  }

  private initLeafletMap() {
    const el = document.getElementById('event-leaflet-map');
    if (!el || !this.event) return;
    this.leafletMap?.remove();
    const lat = this.event.latitude ?? 9.9312;
    const lng = this.event.longitude ?? 76.2673;
    this.leafletMap = L.map(el).setView([lat, lng], 12);
    L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
      attribution: '&copy; OpenStreetMap contributors'
    }).addTo(this.leafletMap);
    L.circleMarker([lat, lng], {
      radius: 9,
      color: '#7B5C8E',
      fillColor: '#D4AF37',
      fillOpacity: 0.9,
      weight: 3
    }).addTo(this.leafletMap).bindPopup(this.event.venue_details?.name || this.event.title);
    L.circle([lat, lng], {
      radius: (this.event.coverage_radius || 20) * 1000,
      color: '#7B5C8E',
      fillColor: '#7B5C8E',
      fillOpacity: 0.1
    }).addTo(this.leafletMap);
  }
}
