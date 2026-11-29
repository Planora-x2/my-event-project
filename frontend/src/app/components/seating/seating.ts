import { Component, OnInit } from '@angular/core';
import { CommonModule } from '@angular/common';
import { PlanningService } from '../../services/planning/planning.service';
import { WeddingCardService } from '../../services/wedding-card/wedding-card.service';
import { ToastService } from '../../services/toast/toast';

@Component({
  selector: 'app-seating',
  standalone: true,
  imports: [CommonModule],
  template: `
    <h1>Seating</h1>
    <p class="sub">Select a guest, then a table. Only attending guests appear. Households take as many seats as their guest count.</p>

    <div class="chips">
      <button type="button" class="btn ghost sm" (click)="autoAssign()">Auto-assign</button>
      <button type="button" class="btn ghost sm" (click)="addTable()">Add table</button>
      <button type="button" class="btn ghost sm" (click)="clearAll()">Clear all</button>
      <span class="tag">{{ unseatedGuests.length }} unseated</span>
    </div>

    <div class="card" style="margin-bottom: 14px;">
      <h3>Unseated guests</h3>
      <div *ngIf="unseatedGuests.length > 0" style="margin-top: 8px;">
        <button
          type="button"
          class="gc"
          *ngFor="let g of unseatedGuests"
          [attr.aria-pressed]="selectedGuest?.guest_name === g.guest_name"
          (click)="selectedGuest = selectedGuest?.guest_name === g.guest_name ? null : g">
          {{ g.guest_name }} ({{ g.guest_count || 1 }})
        </button>
      </div>
      <p class="sub" *ngIf="unseatedGuests.length === 0" style="margin: 6px 0;">
        {{ attendingGuests.length > 0 ? 'Everyone attending has a seat.' : 'No attending guests yet. Add RSVPs in Guests & card.' }}
      </p>
    </div>

    <div class="tbl">
      <div class="seat" *ngFor="let t of tables">
        <div class="chips" style="margin: 0 0 8px;">
          <b>{{ t.name }}</b>
          <span class="gap"></span>
          <span class="tag" [class.bad]="seatsUsed(t) > t.capacity">{{ seatsUsed(t) }}/{{ t.capacity }}</span>
        </div>

        <div *ngIf="t.assignments?.length; else emptyTable">
          <button
            type="button"
            class="gc"
            *ngFor="let a of t.assignments"
            (click)="unassign(a.guest_name)"
            title="Remove from table">
            {{ a.guest_name }} ({{ a.seats_needed }}) ×
          </button>
        </div>
        <ng-template #emptyTable><small style="color: var(--text-muted);">Empty</small></ng-template>

        <p style="margin-top: 10px;">
          <button type="button" class="btn ghost sm" (click)="seatAtTable(t)">Seat here</button>
        </p>
      </div>
    </div>
  `
})
export class SeatingComponent implements OnInit {
  tables: any[] = [];
  attendingGuests: any[] = [];
  selectedGuest: any = null;

  constructor(
    private planningService: PlanningService,
    private cardService: WeddingCardService,
    private toast: ToastService
  ) {}

  ngOnInit() {
    this.loadData();
  }

  loadData() {
    this.planningService.getSeatingTables().subscribe(t => this.tables = t);
    this.cardService.getMyCards().subscribe(cards => {
      const all: any[] = [];
      for (const c of cards) {
        for (const r of c.rsvps || []) {
          if (r.is_attending) all.push(r);
        }
      }
      this.attendingGuests = all;
    });
  }

  get assignedNames(): Set<string> {
    const s = new Set<string>();
    for (const t of this.tables) {
      for (const a of t.assignments || []) s.add(a.guest_name);
    }
    return s;
  }

  get unseatedGuests(): any[] {
    const assigned = this.assignedNames;
    return this.attendingGuests.filter(g => !assigned.has(g.guest_name));
  }

  seatsUsed(table: any): number {
    return (table.assignments || []).reduce((sum: number, a: any) => sum + (a.seats_needed || 1), 0);
  }

  seatAtTable(table: any) {
    if (!this.selectedGuest) {
      this.toast.show('Select a guest first', 'warning');
      return;
    }
    const need = Math.max(1, this.selectedGuest.guest_count || 1);
    this.planningService.assignSeat(table.id, this.selectedGuest.guest_name, need).subscribe({
      next: (tables) => {
        this.tables = tables;
        this.selectedGuest = null;
      },
      error: (err) => this.toast.show(err.error?.error || 'Could not assign seat', 'warning')
    });
  }

  unassign(guestName: string) {
    this.planningService.unassignSeat(guestName).subscribe(t => this.tables = t);
  }

  autoAssign() {
    this.planningService.autoAssignSeats().subscribe(t => {
      this.tables = t;
      this.toast.show('Guests auto-assigned');
    });
  }

  addTable() {
    this.planningService.addSeatingTable(8).subscribe(t => this.tables.push(t));
  }

  clearAll() {
    this.planningService.clearSeating().subscribe(t => {
      this.tables = t;
      this.selectedGuest = null;
    });
  }
}
