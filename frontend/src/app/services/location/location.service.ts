import { Injectable } from '@angular/core';

export interface GeoPlace {
  label: string;
  city: string;
  state: string;
  country: string;
  lat: number;
  lng: number;
  source?: 'gps' | 'world' | 'map';
}

export const WORLD_DESTINATIONS: GeoPlace[] = [
  { label: 'Kochi, Kerala, India', city: 'Kochi', state: 'Kerala', country: 'India', lat: 9.9312, lng: 76.2673, source: 'world' },
  { label: 'Alappuzha, Kerala, India', city: 'Alappuzha', state: 'Kerala', country: 'India', lat: 9.4981, lng: 76.3388, source: 'world' },
  { label: 'Kovalam, Kerala, India', city: 'Kovalam', state: 'Kerala', country: 'India', lat: 8.3988, lng: 76.982, source: 'world' },
  { label: 'Udaipur, Rajasthan, India', city: 'Udaipur', state: 'Rajasthan', country: 'India', lat: 24.5854, lng: 73.7125, source: 'world' },
  { label: 'Jaipur, Rajasthan, India', city: 'Jaipur', state: 'Rajasthan', country: 'India', lat: 26.9124, lng: 75.7873, source: 'world' },
  { label: 'Goa, India', city: 'Panaji', state: 'Goa', country: 'India', lat: 15.2993, lng: 74.124, source: 'world' },
  { label: 'Mumbai, Maharashtra, India', city: 'Mumbai', state: 'Maharashtra', country: 'India', lat: 19.076, lng: 72.8777, source: 'world' },
  { label: 'New Delhi, India', city: 'New Delhi', state: 'Delhi', country: 'India', lat: 28.6139, lng: 77.209, source: 'world' },
  { label: 'Bengaluru, Karnataka, India', city: 'Bengaluru', state: 'Karnataka', country: 'India', lat: 12.9716, lng: 77.5946, source: 'world' },
  { label: 'Dubai, UAE', city: 'Dubai', state: 'Dubai', country: 'United Arab Emirates', lat: 25.2048, lng: 55.2708, source: 'world' },
  { label: 'Abu Dhabi, UAE', city: 'Abu Dhabi', state: 'Abu Dhabi', country: 'United Arab Emirates', lat: 24.4539, lng: 54.3773, source: 'world' },
  { label: 'London, United Kingdom', city: 'London', state: 'England', country: 'United Kingdom', lat: 51.5072, lng: -0.1276, source: 'world' },
  { label: 'Paris, France', city: 'Paris', state: 'Île-de-France', country: 'France', lat: 48.8566, lng: 2.3522, source: 'world' },
  { label: 'Lake Como, Italy', city: 'Como', state: 'Lombardy', country: 'Italy', lat: 45.987, lng: 9.2572, source: 'world' },
  { label: 'Santorini, Greece', city: 'Santorini', state: 'South Aegean', country: 'Greece', lat: 36.3932, lng: 25.4615, source: 'world' },
  { label: 'Bali, Indonesia', city: 'Denpasar', state: 'Bali', country: 'Indonesia', lat: -8.4095, lng: 115.1889, source: 'world' },
  { label: 'Phuket, Thailand', city: 'Phuket', state: 'Phuket', country: 'Thailand', lat: 7.8804, lng: 98.3923, source: 'world' },
  { label: 'Singapore', city: 'Singapore', state: 'Central', country: 'Singapore', lat: 1.3521, lng: 103.8198, source: 'world' },
  { label: 'New York, NY, USA', city: 'New York', state: 'New York', country: 'United States', lat: 40.7128, lng: -74.006, source: 'world' },
  { label: 'Beverly Hills, CA, USA', city: 'Beverly Hills', state: 'California', country: 'United States', lat: 34.0736, lng: -118.4004, source: 'world' },
  { label: 'Napa Valley, CA, USA', city: 'Napa', state: 'California', country: 'United States', lat: 38.2975, lng: -122.2869, source: 'world' },
  { label: 'Sydney, Australia', city: 'Sydney', state: 'New South Wales', country: 'Australia', lat: -33.8688, lng: 151.2093, source: 'world' },
  { label: 'Tokyo, Japan', city: 'Tokyo', state: 'Tokyo', country: 'Japan', lat: 35.6762, lng: 139.6503, source: 'world' },
];

@Injectable({ providedIn: 'root' })
export class LocationService {
  readonly presets = WORLD_DESTINATIONS;

  /** Search curated global hubs first, then append live OpenStreetMap Nominatim matches worldwide. */
  async searchWorldwide(query: string): Promise<GeoPlace[]> {
    const q = query.trim().toLowerCase();
    const localMatches = q
      ? this.presets.filter((p) => p.label.toLowerCase().includes(q) || p.country.toLowerCase().includes(q))
      : this.presets.slice(0, 12);

    if (q.length < 2) return localMatches;

    try {
      const url = `https://nominatim.openstreetmap.org/search?format=json&addressdetails=1&limit=6&q=${encodeURIComponent(query.trim())}`;
      const res = await fetch(url);
      if (!res.ok) return localMatches;
      const items: any[] = await res.json();
      const remote: GeoPlace[] = items.map((item) => {
        const addr = item.address || {};
        const city = addr.city || addr.town || addr.village || addr.county || item.name || '';
        const state = addr.state || addr.region || '';
        const country = addr.country || '';
        const parts = [city, state, country].filter(Boolean);
        return {
          label: parts.length ? parts.join(', ') : String(item.display_name || '').split(',').slice(0, 3).join(','),
          city,
          state,
          country,
          lat: parseFloat(item.lat),
          lng: parseFloat(item.lon),
          source: 'world',
        };
      });
      const seen = new Set(localMatches.map((m) => m.label.toLowerCase()));
      return [...localMatches, ...remote.filter((r) => !seen.has(r.label.toLowerCase()))].slice(0, 10);
    } catch {
      return localMatches;
    }
  }

  /** Reverse-geocode latitude/longitude to a readable global place name. */
  async reverseGeocode(lat: number, lng: number, source: 'gps' | 'map' = 'gps'): Promise<GeoPlace> {
    const fallback: GeoPlace = {
      label: `${lat.toFixed(3)}, ${lng.toFixed(3)}`,
      city: '',
      state: '',
      country: '',
      lat,
      lng,
      source,
    };
    try {
      const url = `https://nominatim.openstreetmap.org/reverse?format=json&addressdetails=1&lat=${lat}&lon=${lng}`;
      const res = await fetch(url);
      if (!res.ok) return fallback;
      const data = await res.json();
      const addr = data?.address || {};
      const city = addr.city || addr.town || addr.village || addr.suburb || addr.county || '';
      const state = addr.state || '';
      const country = addr.country || '';
      const parts = [city, state, country].filter(Boolean);
      return {
        label: parts.length ? parts.join(', ') : fallback.label,
        city,
        state,
        country,
        lat,
        lng,
        source,
      };
    } catch {
      return fallback;
    }
  }

  /** Resolve browser GPS coordinates and look up the nearest place name. */
  detectMyLocation(): Promise<GeoPlace> {
    return new Promise((resolve, reject) => {
      if (!navigator.geolocation) {
        reject(new Error('Geolocation not supported in this browser'));
        return;
      }
      navigator.geolocation.getCurrentPosition(
        async (pos) => {
          const place = await this.reverseGeocode(pos.coords.latitude, pos.coords.longitude, 'gps');
          resolve(place);
        },
        (err) => reject(err),
        { enableHighAccuracy: false, timeout: 10000 }
      );
    });
  }
}
