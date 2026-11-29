import { Component, OnInit } from '@angular/core';
import { CommonModule } from '@angular/common';
import { RouterModule } from '@angular/router';
import { EventService } from '../../services/event/event';
import { AuthService } from '../../services/auth/auth';
import { SavedVendorService } from '../../services/saved-vendor/saved-vendor';
import { ToastService } from '../../services/toast/toast';
import { API_BASE } from '../../constants';

@Component({
  selector: 'app-saved-vendors',
  standalone: true,
  imports: [CommonModule, RouterModule],
  templateUrl: './saved-vendors.html',
  styleUrl: './saved-vendors.css'
})
export class SavedVendorsComponent implements OnInit {
  allEvents: any[] = [];
  savedEvents: any[] = [];
  compareIds: number[] = [];
  loading = true;

  constructor(
    private eventService: EventService,
    public authService: AuthService,
    public savedVendorService: SavedVendorService,
    private toast: ToastService
  ) {}

  ngOnInit() {
    this.eventService.getEvents().subscribe({
      next: (data) => {
        this.allEvents = data;
        this.syncSaved();
        this.loading = false;
      },
      error: () => { this.loading = false; }
    });
    this.savedVendorService.savedEvents$.subscribe(() => this.syncSaved());
  }

  syncSaved() {
    const ids = this.savedVendorService.getSavedEvents();
    this.savedEvents = this.allEvents.filter(e => ids.includes(e.id));
  }

  toggleCompare(ev: any) {
    if (this.compareIds.includes(ev.id)) {
      this.compareIds = this.compareIds.filter(id => id !== ev.id);
    } else if (this.compareIds.length >= 3) {
      this.toast.show('Compare up to 3 vendors', 'warning');
    } else {
      this.compareIds = [...this.compareIds, ev.id];
    }
  }

  get compareList(): any[] {
    return this.savedEvents.filter(e => this.compareIds.includes(e.id));
  }

  getImageUrl(url: string | null): string {
    if (!url) return '';
    return url.startsWith('http') ? url : `${API_BASE}${url}`;
  }
}
