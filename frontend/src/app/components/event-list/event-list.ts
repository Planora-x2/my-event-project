import { Component, OnInit } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { RouterModule } from '@angular/router';
import { EventService } from '../../services/event/event';
import { AuthService } from '../../services/auth/auth';
import { SavedVendorService } from '../../services/saved-vendor/saved-vendor';
import { ToastService } from '../../services/toast/toast';
import { API_BASE } from '../../constants';
import { WorldLocationPickerComponent } from '../shared/world-location-picker/world-location-picker.component';
import { GeoPlace } from '../../services/location/location.service';

@Component({
  selector: 'app-event-list',
  standalone: true,
  imports: [CommonModule, FormsModule, RouterModule, WorldLocationPickerComponent],
  templateUrl: './event-list.html',
  styleUrl: './event-list.css'
})
export class EventListComponent implements OnInit {
  events: any[] = [];
  displayedEvents: any[] = [];
  cities: string[] = [];
  selectedCity = 'All';
  selectedPlaceLabel = '';
  searchQuery = '';
  maxBudget: number | null = null;
  categoryQuery = 'All';
  ratingQuery = 0;
  radiusKm: number | null = null;
  userLat: number | undefined;
  userLng: number | undefined;
  compareIds: number[] = [];
  loading = true;
  private searchTimer: any;

  categories = [
    { key: 'All', label: 'All' },
    { key: 'PHOTOGRAPHY', label: 'Photography' },
    { key: 'BEAUTY', label: 'Beauty' },
    { key: 'WEDDING', label: 'Planners' },
    { key: 'RECEPTION', label: 'Venues' },
    { key: 'CATERING', label: 'Catering' },
    { key: 'DECORATION', label: 'Decoration' },
    { key: 'MUSIC', label: 'Music' }
  ];

  constructor(
    private eventService: EventService,
    public authService: AuthService,
    public savedVendorService: SavedVendorService,
    private toast: ToastService
  ) {}

  ngOnInit() {
    this.loadEvents();
  }

  loadEvents() {
    this.loading = true;
    this.eventService.getEvents(
      undefined,
      undefined,
      undefined,
      this.userLat,
      this.userLng,
      this.radiusKm || undefined,
      undefined,
      this.searchQuery.trim() || undefined
    ).subscribe({
      next: (data) => {
        this.events = data;
        const citySet = new Set<string>();
        for (const e of data) {
          const addr = e.venue_details?.address || e.venue_details?.district || '';
          if (addr) citySet.add(addr);
        }
        this.cities = Array.from(citySet);
        this.applyFilters();
        this.loading = false;
      },
      error: () => {
        this.loading = false;
      }
    });
  }

  onSearchInput() {
    this.applyFilters();
    clearTimeout(this.searchTimer);
    this.searchTimer = setTimeout(() => this.loadEvents(), 280);
  }

  clearSearch() {
    this.searchQuery = '';
    this.loadEvents();
  }

  onWorldLocationSelected(place: GeoPlace) {
    this.userLat = place.lat;
    this.userLng = place.lng;
    this.selectedPlaceLabel = place.label;
    this.selectedCity = 'All';
    if (!this.radiusKm) this.radiusKm = 100;
    this.toast.show(`Searching vendors near ${place.label}`);
    this.loadEvents();
  }

  clearDistance() {
    this.userLat = undefined;
    this.userLng = undefined;
    this.selectedPlaceLabel = '';
    this.radiusKm = null;
    this.loadEvents();
  }

  applyFilters() {
    const rateFactor = this.authService.getCurrency() === '₹' ? 83 : 1;
    const q = this.searchQuery.trim().toLowerCase();
    this.displayedEvents = this.events.filter(ev => {
      if (this.categoryQuery !== 'All' && ev.category !== this.categoryQuery) return false;
      if (this.ratingQuery > 0 && (ev.average_rating || 0) < this.ratingQuery) return false;
      if (this.selectedCity !== 'All') {
        const addr = ev.venue_details?.address || ev.venue_details?.district || '';
        if (addr !== this.selectedCity) return false;
      }
      if (this.maxBudget && Number(ev.price) > 0) {
        if (Number(ev.price) > this.maxBudget / rateFactor) return false;
      }
      if (q) {
        const haystack = [
          ev.title,
          ev.description,
          ev.category,
          ev.venue_details?.name,
          ev.venue_details?.address,
          ev.venue_details?.country,
          ev.venue_details?.state,
          ev.venue_details?.district,
          ev.client_details?.username,
          ev.client_details?.first_name,
          ev.is_verified ? 'verified' : '',
          String(ev.price || '')
        ]
          .filter(Boolean)
          .join(' ')
          .toLowerCase();
        if (!haystack.includes(q)) return false;
      }
      return true;
    });
  }

  setCategory(cat: string) {
    this.categoryQuery = cat;
    this.applyFilters();
  }

  setRating(rate: number) {
    this.ratingQuery = rate;
    this.applyFilters();
  }

  toggleCompare(event: any) {
    if (this.compareIds.includes(event.id)) {
      this.compareIds = this.compareIds.filter(id => id !== event.id);
    } else if (this.compareIds.length >= 3) {
      this.toast.show('Compare up to 3 vendors', 'warning');
    } else {
      this.compareIds = [...this.compareIds, event.id];
    }
  }

  get compareList(): any[] {
    return this.events.filter(e => this.compareIds.includes(e.id));
  }

  getImageUrl(url: string | null): string {
    if (!url) return '';
    return url.startsWith('http') ? url : `${API_BASE}${url}`;
  }
}
