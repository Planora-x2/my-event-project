import { Component, OnInit } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { RouterModule } from '@angular/router';
import { EventService } from '../../services/event/event';
import { AuthService } from '../../services/auth/auth';
import { ToastService } from '../../services/toast/toast';

@Component({
  selector: 'app-client-dashboard',
  standalone: true,
  imports: [CommonModule, FormsModule, RouterModule],
  templateUrl: './client-dashboard.html',
  styleUrl: './client-dashboard.css'
})
export class ClientDashboardComponent implements OnInit {
  subscription: any = null;
  verification: any = null;
  events: any[] = [];
  venues: any[] = [];
  enquiries: any[] = [];
  blockedDatesCount = 0;

  subPeriod = '1 month';
  gstin = '';
  regFile: File | null = null;
  idFile: File | null = null;
  addrFile: File | null = null;
  verError = '';

  confirmDeleteKey: string | null = null;

  constructor(
    private eventService: EventService,
    public authService: AuthService,
    private toast: ToastService
  ) {}

  ngOnInit() {
    this.loadWorkspace();
  }

  loadWorkspace() {
    this.authService.getSubscriptions().subscribe(subs => {
      this.subscription = subs[0] || null;
    });
    this.authService.getVerifications().subscribe(vs => {
      this.verification = vs[0] || null;
    });
    this.eventService.getEvents(undefined, 'me').subscribe(evs => this.events = evs);
    this.eventService.getVenues().subscribe(v => this.venues = v);
    this.eventService.getEnquiries().subscribe(e => this.enquiries = e);
    this.eventService.getAvailability('me').subscribe(av => this.blockedDatesCount = av.length);
  }

  get isApproved(): boolean {
    return this.subscription?.status === 'APPROVED';
  }

  get onboardingStep(): number {
    if (!this.subscription) return 1;
    if (this.subscription.status !== 'APPROVED') return 2;
    return 3;
  }

  get profileStrength(): number {
    let score = 0;
    if (this.isApproved) score += 40;
    if (this.venues.length > 0) score += 20;
    if (this.events.length > 0) score += 20;
    if (this.blockedDatesCount > 0) score += 20;
    return score;
  }

  get profileTip(): string {
    if (!this.isApproved) return 'Get your subscription approved (+40%)';
    if (this.venues.length === 0) return 'Register a venue (+20%)';
    if (this.events.length === 0) return 'Publish a listing (+20%)';
    if (this.blockedDatesCount === 0) return 'Block unavailable dates (+20%)';
    return 'Your profile is complete';
  }

  get totalCapacity(): number {
    return this.venues.reduce((sum, v) => sum + Number(v.capacity || 0), 0);
  }

  get newEnquiryCount(): number {
    return this.enquiries.filter(e => e.status === 'PENDING' && !e.is_cancelled).length;
  }

  requestSubscription() {
    this.authService.requestSubscription(this.subPeriod).subscribe(sub => {
      this.subscription = sub;
      this.toast.show('Subscription requested');
    });
  }

  onFileChange(kind: 'reg' | 'id' | 'addr', evt: any) {
    const file = evt.target.files?.[0] || null;
    if (kind === 'reg') this.regFile = file;
    if (kind === 'id') this.idFile = file;
    if (kind === 'addr') this.addrFile = file;
  }

  submitVerification() {
    const g = this.gstin.trim().toUpperCase();
    if (!/^\d{2}[A-Z]{5}\d{4}[A-Z][A-Z\d]Z[A-Z\d]$/.test(g)) {
      this.verError = 'Enter a valid 15-character GSTIN.';
      return;
    }
    const fd = new FormData();
    fd.append('gstin', g);
    if (this.regFile) fd.append('business_reg_doc', this.regFile);
    if (this.idFile) fd.append('id_proof_doc', this.idFile);
    if (this.addrFile) fd.append('address_proof_doc', this.addrFile);
    this.verError = '';
    this.authService.submitVerification(fd).subscribe({
      next: (v) => {
        this.verification = v;
        this.toast.show('Submitted for review');
      },
      error: (err) => {
        this.verError = err.error?.error || 'Could not submit verification.';
      }
    });
  }

  deleteListing(id: number) {
    const key = 'l' + id;
    if (this.confirmDeleteKey !== key) { this.confirmDeleteKey = key; return; }
    this.eventService.deleteEvent(id).subscribe(() => {
      this.events = this.events.filter(e => e.id !== id);
      this.confirmDeleteKey = null;
      this.toast.show('Listing deleted');
    });
  }

  deleteVenue(id: number) {
    const key = 'v' + id;
    if (this.confirmDeleteKey !== key) { this.confirmDeleteKey = key; return; }
    this.eventService.deleteVenue(id).subscribe(() => {
      this.venues = this.venues.filter(v => v.id !== id);
      this.confirmDeleteKey = null;
      this.toast.show('Venue deleted');
    });
  }
}
