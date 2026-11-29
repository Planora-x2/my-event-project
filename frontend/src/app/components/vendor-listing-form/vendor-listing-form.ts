import { Component, OnInit, AfterViewInit, OnDestroy } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { Router } from '@angular/router';
import * as L from 'leaflet';
import { EventService } from '../../services/event/event';
import { ToastService } from '../../services/toast/toast';
import { LocationService, GeoPlace } from '../../services/location/location.service';

@Component({
  selector: 'app-vendor-listing-form',
  standalone: true,
  imports: [CommonModule, FormsModule],
  template: `
    <h1>Add a listing or venue</h1>
    <p class="sub">Pin your service on the interactive map so couples can find you by distance.</p>

    <div class="split">
      <!-- Service Listing -->
      <div class="card">
        <h3>Service listing</h3>
        <label>Service name</label>
        <input type="text" [(ngModel)]="title" />

        <div class="two">
          <div>
            <label>Category</label>
            <select [(ngModel)]="category">
              <option value="PHOTOGRAPHY">Photography</option>
              <option value="BEAUTY">Beauty</option>
              <option value="WEDDING">Planners</option>
              <option value="RECEPTION">Venues</option>
              <option value="CATERING">Catering</option>
              <option value="DECORATION">Decoration</option>
              <option value="MUSIC">Music</option>
            </select>
          </div>
          <div>
            <label>Starting price ($)</label>
            <input type="number" [(ngModel)]="price" min="0" />
          </div>
        </div>

        <div class="two">
          <div>
            <label>Available from</label>
            <input type="date" [(ngModel)]="availableDate" />
          </div>
          <div>
            <label>Venue</label>
            <select [(ngModel)]="venueId">
              <option [ngValue]="null">Select a venue</option>
              <option *ngFor="let v of venues" [ngValue]="v.id">{{ v.name }}</option>
            </select>
          </div>
        </div>

        <label>Description</label>
        <textarea rows="3" [(ngModel)]="description"></textarea>

        <label>Coverage area</label>
        <div class="acts">
          <input type="text" [(ngModel)]="citySearch" placeholder="Search any city or country worldwide..." style="flex: 1;" />
          <button type="button" class="btn ghost sm" (click)="searchCity()">Search</button>
          <button type="button" class="btn ghost sm" (click)="useMyLocation()">My location</button>
        </div>

        <div id="vendor-leaflet-map" style="height: 230px; width: 100%; border-radius: 12px; border: 1px solid var(--border); margin-top: 8px; z-index: 1;"></div>
        <p class="sub" style="margin: 6px 0;">{{ locationHint }}</p>

        <label>Radius ({{ radius }} km)</label>
        <input type="range" min="5" max="100" [(ngModel)]="radius" (input)="updateMapCircle()" style="width: 100%;" />

        <div class="err">{{ errorMsg }}</div>
        <button type="button" class="btn" (click)="publishListing()">Publish listing</button>
      </div>

      <!-- Register Venue -->
      <div class="card">
        <h3>Register a venue</h3>
        <label>Venue name</label>
        <input type="text" [(ngModel)]="venueName" />

        <label>Address / City</label>
        <input type="text" [(ngModel)]="venueAddress" />

        <div class="two">
          <div><label>State / Region</label><input type="text" [(ngModel)]="venueState" placeholder="Kerala / California" /></div>
          <div><label>Country</label><input type="text" [(ngModel)]="venueCountry" placeholder="India / USA / UAE" /></div>
        </div>

        <label>Guest capacity</label>
        <input type="number" [(ngModel)]="venueCapacity" min="1" />

        <p style="margin-top: 14px;">
          <button type="button" class="btn" (click)="saveVenue()">Save venue</button>
        </p>
      </div>
    </div>
  `
})
export class VendorListingFormComponent implements OnInit, AfterViewInit, OnDestroy {
  private map: L.Map | null = null;
  private marker: L.CircleMarker | null = null;
  private circle: L.Circle | null = null;

  venues: any[] = [];
  title = '';
  category = 'PHOTOGRAPHY';
  price: number | null = 2500;
  availableDate = '';
  venueId: number | null = null;
  description = '';
  citySearch = '';
  pinSet = false;
  lat = 9.9312;
  lng = 76.2673;
  radius = 20;
  locationHint = 'Click anywhere on the map or search a city to set your exact coordinates.';
  errorMsg = '';

  venueName = '';
  venueAddress = '';
  venueState = 'Kerala';
  venueCountry = 'India';
  venueCapacity: number | null = 200;

  constructor(
    private eventService: EventService,
    private toast: ToastService,
    private router: Router,
    private locationService: LocationService
  ) {}

  ngOnInit() {
    this.eventService.getVenues().subscribe(v => {
      this.venues = v;
      if (v.length) this.venueId = v[0].id;
    });
  }

  ngAfterViewInit() {
    const el = document.getElementById('vendor-leaflet-map');
    if (!el) return;
    this.map = L.map(el).setView([this.lat, this.lng], 10);
    L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
      attribution: '&copy; OpenStreetMap contributors'
    }).addTo(this.map);

    this.map.on('click', (e: L.LeafletMouseEvent) => {
      this.lat = e.latlng.lat;
      this.lng = e.latlng.lng;
      this.pinSet = true;
      this.locationHint = `Pinned at ${this.lat.toFixed(4)}, ${this.lng.toFixed(4)}`;
      this.updateMapCircle();
    });
  }

  ngOnDestroy() {
    this.map?.remove();
  }

  updateMapCircle() {
    if (!this.map) return;
    this.marker?.remove();
    this.circle?.remove();
    this.marker = L.circleMarker([this.lat, this.lng], {
      radius: 8, color: '#7B5C8E', fillColor: '#D4AF37', fillOpacity: 0.9, weight: 3
    }).addTo(this.map);
    this.circle = L.circle([this.lat, this.lng], {
      radius: this.radius * 1000, color: '#7B5C8E', fillColor: '#7B5C8E', fillOpacity: 0.12
    }).addTo(this.map);
  }

  private applyGeoPlace(place: GeoPlace) {
    this.lat = place.lat;
    this.lng = place.lng;
    this.pinSet = true;
    this.citySearch = place.label;
    if (place.country) this.venueCountry = place.country;
    if (place.state) this.venueState = place.state;
    if (place.label && !this.venueAddress) this.venueAddress = place.label;
    this.locationHint = `${place.label} · ${this.lat.toFixed(4)}, ${this.lng.toFixed(4)}`;
    this.map?.setView([this.lat, this.lng], 11);
    this.updateMapCircle();
  }

  async useMyLocation() {
    try {
      const place = await this.locationService.detectMyLocation();
      this.applyGeoPlace(place);
      this.toast.show(`Pinned at ${place.label}`);
    } catch {
      this.toast.show('Could not access GPS location — click the map directly', 'warning');
    }
  }

  async searchCity() {
    const q = this.citySearch.trim();
    if (!q) return;
    const matches = await this.locationService.searchWorldwide(q);
    if (matches[0]) {
      this.applyGeoPlace(matches[0]);
    } else {
      this.toast.show('Location not found — click the map directly to pin', 'warning');
    }
  }

  publishListing() {
    if (!this.title.trim() || !this.availableDate) {
      this.errorMsg = 'Add a service name and availability date.';
      return;
    }
    if (!this.pinSet) {
      this.errorMsg = 'Click the map or search to set your location.';
      return;
    }
    this.errorMsg = '';
    const fd = new FormData();
    fd.append('title', this.title.trim());
    fd.append('category', this.category);
    fd.append('price', String(this.price || 0));
    fd.append('date', `${this.availableDate}T10:00:00Z`);
    fd.append('description', this.description || 'Wedding service listing');
    if (this.venueId) fd.append('venue', String(this.venueId));
    fd.append('latitude', String(this.lat));
    fd.append('longitude', String(this.lng));
    fd.append('coverage_radius', String(this.radius));

    this.eventService.addEvent(fd).subscribe({
      next: () => {
        this.toast.show('Listing published');
        this.router.navigate(['/client-dashboard']);
      },
      error: (err) => {
        this.errorMsg = err.error?.detail || 'Your subscription needs approval before you can publish.';
      }
    });
  }

  saveVenue() {
    if (!this.venueName.trim() || !this.venueAddress.trim() || !this.venueCapacity) {
      this.toast.show('Add a name, address, and capacity', 'warning');
      return;
    }
    this.eventService.addVenue({
      name: this.venueName.trim(),
      address: this.venueAddress.trim(),
      state: this.venueState.trim() || 'Kerala',
      country: this.venueCountry.trim() || 'India',
      capacity: this.venueCapacity
    }).subscribe(v => {
      this.venues.push(v);
      this.venueId = v.id;
      this.venueName = '';
      this.venueAddress = '';
      this.toast.show('Venue saved');
    });
  }
}
