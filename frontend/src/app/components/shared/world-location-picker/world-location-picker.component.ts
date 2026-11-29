import { Component, EventEmitter, Input, OnDestroy, Output } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { GeoPlace, LocationService } from '../../../services/location/location.service';

@Component({
  selector: 'app-world-location-picker',
  standalone: true,
  imports: [CommonModule, FormsModule],
  templateUrl: './world-location-picker.component.html',
  styleUrl: './world-location-picker.component.css',
})
export class WorldLocationPickerComponent implements OnDestroy {
  @Input() placeholder = 'Search city or country worldwide...';
  @Input() selectedLabel = '';
  @Input() compact = false;
  @Input() initialLat = 20;
  @Input() initialLng = 10;

  @Output() locationSelected = new EventEmitter<GeoPlace>();
  @Output() locationCleared = new EventEmitter<void>();

  query = '';
  suggestions: GeoPlace[] = [];
  dropdownOpen = false;
  locating = false;
  showWorldMap = false;
  gpsError = '';

  private searchTimer: any;
  private map: any = null;
  private marker: any = null;
  readonly mapId = `wlp-map-${Math.random().toString(36).slice(2, 8)}`;

  constructor(private locationService: LocationService) {}

  onFocus() {
    this.dropdownOpen = true;
    this.gpsError = '';
    if (!this.suggestions.length) {
      this.locationService.searchWorldwide(this.query).then((res) => (this.suggestions = res));
    }
  }

  onQueryChange(val: string) {
    this.query = val;
    this.dropdownOpen = true;
    clearTimeout(this.searchTimer);
    this.searchTimer = setTimeout(() => {
      this.locationService.searchWorldwide(val).then((res) => (this.suggestions = res));
    }, 220);
  }

  selectPlace(place: GeoPlace) {
    this.selectedLabel = place.label;
    this.query = place.label;
    this.dropdownOpen = false;
    this.locationSelected.emit(place);
    this.centerMap(place.lat, place.lng);
  }

  async useMyLocation() {
    this.locating = true;
    this.gpsError = '';
    try {
      const place = await this.locationService.detectMyLocation();
      this.selectPlace(place);
    } catch {
      this.gpsError = 'Could not access GPS location — search or pick on map.';
    } finally {
      this.locating = false;
    }
  }

  clearSelection() {
    this.selectedLabel = '';
    this.query = '';
    this.dropdownOpen = false;
    this.locationCleared.emit();
  }

  async toggleWorldMap() {
    this.showWorldMap = !this.showWorldMap;
    if (!this.showWorldMap) {
      this.destroyMap();
      return;
    }
    setTimeout(async () => {
      const el = document.getElementById(this.mapId);
      if (!el) return;
      const L = await import('leaflet');
      this.destroyMap();
      this.map = L.map(el).setView([this.initialLat, this.initialLng], this.initialLat === 20 ? 2 : 9);
      L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
        attribution: '&copy; OpenStreetMap contributors',
      }).addTo(this.map);

      this.map.on('click', async (e: any) => {
        const { lat, lng } = e.latlng;
        this.centerMap(lat, lng, L);
        const place = await this.locationService.reverseGeocode(lat, lng, 'map');
        this.selectPlace(place);
      });
    }, 40);
  }

  private async centerMap(lat: number, lng: number, LMod?: any) {
    if (!this.map) return;
    const L = LMod || (await import('leaflet'));
    this.map.setView([lat, lng], 10);
    if (this.marker) this.marker.remove();
    this.marker = L.circleMarker([lat, lng], {
      radius: 8,
      color: '#6C1628',
      fillColor: '#D4AF37',
      fillOpacity: 0.9,
      weight: 3,
    }).addTo(this.map);
  }

  private destroyMap() {
    if (this.map) {
      this.map.remove();
      this.map = null;
      this.marker = null;
    }
  }

  ngOnDestroy() {
    clearTimeout(this.searchTimer);
    this.destroyMap();
  }
}
