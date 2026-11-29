import { Component, OnInit } from '@angular/core';
import { CommonModule } from '@angular/common';
import { EventService } from '../../services/event/event';
import { ToastService } from '../../services/toast/toast';

@Component({
  selector: 'app-vendor-availability',
  standalone: true,
  imports: [CommonModule],
  template: `
    <div class="cal-eyebrow">PLAN AHEAD</div>
    <h1 class="cal-title">Availability calendar</h1>
    <p class="sub">Manage the dates your business can accept bookings.</p>

    <div class="cal-card">
      <div class="cal-head">
        <div class="cal-month-row">
          <h2 class="cal-month">{{ monthLabel }}</h2>
          <div class="acts">
            <button type="button" class="btn ghost sm" (click)="shiftMonth(-1)">Prev</button>
            <button type="button" class="btn ghost sm" (click)="shiftMonth(1)">Next</button>
          </div>
        </div>
        <span class="cal-pill">Live backend sync · {{ bookedSet.size }} booked</span>
      </div>

      <div class="cal-grid">
        <div class="cal-wk" *ngFor="let h of ['Sun','Mon','Tue','Wed','Thu','Fri','Sat']">{{ h }}</div>
        <div class="cal-cell cal-blank" *ngFor="let b of leadingBlanks"></div>
        <button
          type="button"
          class="cal-cell"
          *ngFor="let d of days"
          [class.cal-booked]="isBooked(d.iso)"
          [class.cal-blocked]="!isBooked(d.iso) && isBlocked(d.iso)"
          [disabled]="isBooked(d.iso)"
          [title]="isBooked(d.iso) ? 'Confirmed booking' : (isBlocked(d.iso) ? 'Blocked (click to open)' : 'Available (click to block)')"
          (click)="toggleDate(d.iso)">
          <span>{{ d.day }}</span>
        </button>
      </div>

      <div class="cal-note">
        Green dates have confirmed bookings. Click any open date to toggle availability — blocked dates are tinted and prevent new couple enquiries.
      </div>
    </div>
  `,
  styles: [`
    .cal-eyebrow {
      font-size: 11px;
      font-weight: 600;
      letter-spacing: 0.14em;
      text-transform: uppercase;
      color: var(--accent);
      margin-bottom: 4px;
    }
    .cal-title {
      font-size: 34px;
      margin-bottom: 2px;
    }
    .cal-card {
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 20px;
      padding: 24px;
      box-shadow: 0 12px 35px rgba(42, 32, 48, 0.06);
    }
    .cal-head {
      display: flex;
      align-items: center;
      justify-content: space-between;
      flex-wrap: wrap;
      gap: 12px;
      margin-bottom: 18px;
    }
    .cal-month-row {
      display: flex;
      align-items: center;
      gap: 14px;
      flex-wrap: wrap;
    }
    .cal-month {
      font-family: var(--font-display);
      font-size: 26px;
      font-weight: 600;
      margin: 0;
    }
    .cal-pill {
      display: inline-flex;
      align-items: center;
      padding: 6px 14px;
      border-radius: 999px;
      font-size: 12px;
      font-weight: 600;
      background: rgba(46, 125, 91, 0.12);
      color: var(--ok);
    }
    .cal-grid {
      display: grid;
      grid-template-columns: repeat(7, 1fr);
      gap: 8px;
    }
    .cal-wk {
      background: var(--background-alt);
      color: var(--text-muted);
      border-radius: 10px;
      padding: 10px 6px;
      text-align: center;
      font-size: 12px;
      font-weight: 500;
    }
    .cal-cell {
      min-height: 44px;
      border-radius: 10px;
      border: 1px solid var(--border);
      background: var(--surface);
      color: var(--text-main);
      font-size: 13px;
      font-weight: 500;
      display: flex;
      align-items: center;
      justify-content: center;
      transition: transform 0.12s ease, background 0.15s ease, border-color 0.15s ease;
    }
    .cal-cell:not(:disabled):hover {
      border-color: var(--primary);
      transform: translateY(-1px);
    }
    .cal-blank {
      background: var(--background);
      border-color: transparent;
      pointer-events: none;
    }
    .cal-booked {
      background: rgba(46, 125, 91, 0.14);
      border-color: rgba(46, 125, 91, 0.35);
      color: var(--ok);
      font-weight: 600;
      cursor: default;
    }
    .cal-blocked {
      background: var(--primary-light);
      border-color: var(--primary);
      color: var(--primary);
      font-weight: 600;
    }
    .cal-note {
      margin-top: 18px;
      padding: 13px 16px;
      border-radius: 12px;
      background: var(--accent-light);
      color: var(--text-muted);
      font-size: 13px;
    }
  `]
})
export class VendorAvailabilityComponent implements OnInit {
  year = new Date().getFullYear();
  month = new Date().getMonth();
  blockedSet = new Set<string>();
  bookedSet = new Set<string>();
  days: { day: number; iso: string }[] = [];
  leadingBlanks: number[] = [];

  constructor(private eventService: EventService, private toast: ToastService) {}

  ngOnInit() {
    this.buildMonth();
    this.eventService.getAvailability('me').subscribe(list => {
      this.blockedSet = new Set(list.filter(x => x.is_booked).map(x => x.date));
    });
    this.eventService.getEnquiries().subscribe(list => {
      const booked = list
        .filter(e => !e.is_cancelled && (e.status === 'CONFIRMED' || e.status === 'COMPLETED') && e.event_date)
        .map(e => e.event_date);
      this.bookedSet = new Set(booked);
    });
  }

  get monthLabel(): string {
    return new Date(this.year, this.month, 1).toLocaleString('en-US', { month: 'long', year: 'numeric' });
  }

  shiftMonth(delta: number) {
    const dt = new Date(this.year, this.month + delta, 1);
    this.year = dt.getFullYear();
    this.month = dt.getMonth();
    this.buildMonth();
  }

  buildMonth() {
    const firstDay = new Date(this.year, this.month, 1).getDay();
    const totalDays = new Date(this.year, this.month + 1, 0).getDate();
    this.leadingBlanks = Array(firstDay).fill(0);
    this.days = [];
    for (let d = 1; d <= totalDays; d++) {
      const iso = `${this.year}-${String(this.month + 1).padStart(2, '0')}-${String(d).padStart(2, '0')}`;
      this.days.push({ day: d, iso });
    }
  }

  isBlocked(iso: string): boolean { return this.blockedSet.has(iso); }
  isBooked(iso: string): boolean { return this.bookedSet.has(iso); }

  toggleDate(iso: string) {
    this.eventService.toggleAvailabilityDate(iso).subscribe({
      next: (res) => {
        if (res.blocked) this.blockedSet.add(iso);
        else this.blockedSet.delete(iso);
        this.toast.show(res.blocked ? `${iso} blocked` : `${iso} open`);
      },
      error: (err) => this.toast.show(err.error?.error || 'Could not update date', 'warning')
    });
  }
}
