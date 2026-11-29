import { Component, OnInit, OnDestroy } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, RouterModule } from '@angular/router';
import * as L from 'leaflet';
import { WeddingCardService } from '../../services/wedding-card/wedding-card.service';
import { ToastService } from '../../services/toast/toast';
import { WeddingCard } from '../../models/wedding-card.model';
import { WeddingCardPreviewComponent } from '../shared/wedding-card-preview/wedding-card-preview.component';

@Component({
  selector: 'app-wedding-card-view',
  standalone: true,
  imports: [CommonModule, FormsModule, RouterModule, WeddingCardPreviewComponent],
  templateUrl: './wedding-card-view.component.html',
  styleUrl: './wedding-card-view.component.css'
})
export class WeddingCardViewComponent implements OnInit, OnDestroy {
  private map: L.Map | null = null;
  card: WeddingCard | null = null;
  loading = true;
  guestName = '';
  attending = '1';
  guestCount = 1;
  dietary = '';
  submittedCode = '';

  constructor(
    private route: ActivatedRoute,
    private cardService: WeddingCardService,
    private toast: ToastService
  ) {}

  ngOnInit() {
    const id = this.route.snapshot.paramMap.get('id');
    if (id) {
      this.cardService.getCardById(id).subscribe({
        next: (c) => {
          this.card = c;
          this.loading = false;
          setTimeout(() => this.initMap(), 50);
        },
        error: () => { this.loading = false; }
      });
    }
  }

  ngOnDestroy() {
    this.map?.remove();
  }

  private initMap() {
    const el = document.getElementById('card-leaflet-map');
    if (!el || !this.card) return;
    this.map?.remove();
    const lat = this.card.custom_venue_lat ?? 9.9312;
    const lng = this.card.custom_venue_lng ?? 76.2673;
    this.map = L.map(el).setView([lat, lng], 13);
    L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
      attribution: '&copy; OpenStreetMap contributors'
    }).addTo(this.map);
    L.circleMarker([lat, lng], {
      radius: 8, color: '#7B5C8E', fillColor: '#D4AF37', fillOpacity: 0.9, weight: 3
    }).addTo(this.map).bindPopup(this.card.venue_details?.name || this.card.custom_venue_name || 'Wedding Venue');
  }

  submitRsvp() {
    if (!this.card?.id || !this.guestName.trim()) {
      this.toast.show('Add your name', 'warning');
      return;
    }
    const isAttending = this.attending === '1';
    this.cardService.submitRSVP(this.card.id, {
      guest_name: this.guestName.trim(),
      is_attending: isAttending,
      guest_count: isAttending ? Math.max(1, Number(this.guestCount || 1)) : 0,
      dietary_restrictions: this.dietary.trim()
    }).subscribe((res) => {
      this.submittedCode = res?.check_in_code || 'CONFIRMED';
      this.toast.show('Thanks, your RSVP is in');
      this.guestName = '';
    });
  }
}
