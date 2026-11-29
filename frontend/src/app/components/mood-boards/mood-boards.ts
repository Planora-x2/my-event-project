import { Component, OnInit } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { PlanningService, Collection } from '../../services/planning/planning.service';
import { EventService } from '../../services/event/event';
import { SavedVendorService } from '../../services/saved-vendor/saved-vendor';
import { ToastService } from '../../services/toast/toast';

@Component({
  selector: 'app-mood-boards',
  standalone: true,
  imports: [CommonModule, FormsModule],
  template: `
    <h1>Mood boards</h1>
    <p class="sub">Collect colours, notes and vendors for each ceremony.</p>

    <div class="chips">
      <button
        type="button"
        class="chip"
        *ngFor="let b of boards"
        [attr.aria-pressed]="activeBoard?.id === b.id"
        (click)="activeBoard = b">
        {{ b.title }}
      </button>
      <input type="text" [(ngModel)]="newBoardName" placeholder="New board name" style="width: 180px;" />
      <button type="button" class="btn sm" (click)="addBoard()">Add board</button>
    </div>

    <div class="split" *ngIf="activeBoard">
      <div class="card">
        <h3>Palette</h3>
        <div style="margin: 10px 0;">
          <button
            type="button"
            class="sw"
            *ngFor="let c of activeBoard.palette || []; let i = index"
            [style.background]="c"
            (click)="removeColor(i)"
            [title]="'Remove ' + c">
          </button>
          <small *ngIf="!activeBoard.palette?.length" style="color: var(--text-muted);">No colours yet.</small>
        </div>
        <div class="acts">
          <input type="color" [(ngModel)]="newColor" style="width: 70px;" />
          <button type="button" class="btn ghost sm" (click)="addColor()">Add colour</button>
        </div>

        <label>Notes</label>
        <textarea rows="3" [(ngModel)]="activeBoard.notes" (blur)="saveBoardMeta()"></textarea>
      </div>

      <div class="card">
        <h3>Pinned vendors</h3>
        <div *ngIf="activeBoard.items?.length; else noPins">
          <p *ngFor="let item of activeBoard.items" style="margin: 8px 0;">
            <b>{{ item.event_title || ('Vendor #' + item.event) }}</b>
            <button type="button" class="btn ghost sm" style="margin-left: 8px;" (click)="unpin(item.event)">Remove</button>
          </p>
        </div>
        <ng-template #noPins>
          <p class="sub">Pin vendors from your saved list.</p>
        </ng-template>

        <ng-container *ngIf="pinnableSaved.length > 0">
          <select [(ngModel)]="selectedEventToPin" style="margin-top: 8px;">
            <option *ngFor="let s of pinnableSaved" [value]="s.id">{{ s.title }}</option>
          </select>
          <p style="margin-top: 8px;">
            <button type="button" class="btn sm" (click)="pinVendor()">Pin vendor</button>
          </p>
        </ng-container>
      </div>
    </div>
  `
})
export class MoodBoardsComponent implements OnInit {
  boards: Collection[] = [];
  activeBoard: Collection | null = null;
  savedEvents: any[] = [];
  newBoardName = '';
  newColor = '#7B5C8E';
  selectedEventToPin: number | null = null;

  constructor(
    private planningService: PlanningService,
    private eventService: EventService,
    private savedVendorService: SavedVendorService,
    private toast: ToastService
  ) {}

  ngOnInit() {
    this.loadBoards();
    this.eventService.getEvents().subscribe(all => {
      const ids = this.savedVendorService.getSavedEvents();
      this.savedEvents = all.filter(e => ids.includes(e.id));
      if (this.savedEvents.length) this.selectedEventToPin = this.savedEvents[0].id;
    });
  }

  loadBoards() {
    this.planningService.getCollections().subscribe(cols => {
      if (cols.length === 0) {
        this.planningService.createCollection({ title: 'Ceremony', palette: ['#7B5C8E', '#D4AF37'], notes: 'Soft garden look' }).subscribe(c => {
          this.boards = [c];
          this.activeBoard = c;
        });
      } else {
        this.boards = cols;
        this.activeBoard = this.boards[0];
      }
    });
  }

  addBoard() {
    const title = this.newBoardName.trim();
    if (!title) return;
    this.planningService.createCollection({ title, palette: [], notes: '' }).subscribe(c => {
      this.boards.push(c);
      this.activeBoard = c;
      this.newBoardName = '';
    });
  }

  addColor() {
    if (!this.activeBoard?.id) return;
    const pal = [...(this.activeBoard.palette || [])];
    if (pal.includes(this.newColor)) return;
    pal.push(this.newColor);
    this.activeBoard.palette = pal;
    this.saveBoardMeta();
  }

  removeColor(idx: number) {
    if (!this.activeBoard?.id) return;
    const pal = [...(this.activeBoard.palette || [])];
    pal.splice(idx, 1);
    this.activeBoard.palette = pal;
    this.saveBoardMeta();
  }

  saveBoardMeta() {
    if (!this.activeBoard?.id) return;
    this.planningService.updateCollection(this.activeBoard.id, {
      palette: this.activeBoard.palette || [],
      notes: this.activeBoard.notes || ''
    }).subscribe();
  }

  get pinnableSaved(): any[] {
    const pinnedIds = new Set((this.activeBoard?.items || []).map((i: any) => i.event));
    return this.savedEvents.filter(e => !pinnedIds.has(e.id));
  }

  pinVendor() {
    if (!this.activeBoard?.id || !this.selectedEventToPin) return;
    this.planningService.addToCollection(this.activeBoard.id, Number(this.selectedEventToPin)).subscribe(() => {
      this.toast.show('Pinned to mood board');
      this.planningService.getCollections().subscribe(cols => {
        this.boards = cols;
        this.activeBoard = cols.find(c => c.id === this.activeBoard?.id) || cols[0];
      });
    });
  }

  unpin(eventId: number) {
    if (!this.activeBoard?.id) return;
    this.planningService.removeFromCollection(this.activeBoard.id, eventId).subscribe(() => {
      this.activeBoard!.items = (this.activeBoard!.items || []).filter((i: any) => i.event !== eventId);
    });
  }
}
