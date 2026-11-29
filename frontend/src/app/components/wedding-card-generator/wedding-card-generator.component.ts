import { Component, OnInit } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { RouterModule } from '@angular/router';
import { WeddingCardService } from '../../services/wedding-card/wedding-card.service';
import { ToastService } from '../../services/toast/toast';
import { WeddingCard, Venue } from '../../models/wedding-card.model';
import {
  COLOR_SWATCHES,
  TEMPLATE_CATEGORIES,
  TemplateCategory,
  WEDDING_CARD_TEMPLATES,
  WeddingTemplate,
  getTemplateById,
} from '../../models/wedding-card-templates';
import { downloadWeddingCardPng } from '../../models/wedding-card-export';
import { WeddingCardPreviewComponent } from '../shared/wedding-card-preview/wedding-card-preview.component';
import { WorldLocationPickerComponent } from '../shared/world-location-picker/world-location-picker.component';
import { GeoPlace } from '../../services/location/location.service';

type StudioTab = 'studio' | 'designs' | 'guests';
type ToolPanel = 'text' | 'venue' | 'colors' | 'elements';

@Component({
  selector: 'app-wedding-card-generator',
  standalone: true,
  imports: [CommonModule, FormsModule, RouterModule, WeddingCardPreviewComponent, WorldLocationPickerComponent],
  templateUrl: './wedding-card-generator.component.html',
  styleUrl: './wedding-card-generator.component.css',
})
export class WeddingCardGeneratorComponent implements OnInit {
  venues: Venue[] = [];
  savedCards: WeddingCard[] = [];
  activeTab: StudioTab = 'studio';
  activeTool: ToolPanel = 'text';

  categories = TEMPLATE_CATEGORIES;
  colorSwatches = COLOR_SWATCHES;
  templates = WEDDING_CARD_TEMPLATES;

  selectedCategory: TemplateCategory = 'All Templates';
  selectedColorHex: string | null = null;
  templateSearch = '';
  premiumOnly = false;
  orientation: 'portrait' | 'landscape' = 'portrait';
  zoom = 100;
  favorites = new Set<string>();

  ceremonyTime = '17:00';
  currentCard: WeddingCard = {
    bride_name: 'Ananya',
    groom_name: 'Arjun',
    bride_parents: 'Together with their families',
    date: '2027-05-24',
    venue: null,
    custom_venue_name: 'Gokulam Convention Centre, Kochi',
    template_id: 'Kerala Temple Lamps',
    message: 'Request the pleasure of your company at their wedding',
    primary_color: '#5B3A1A',
    background_color: '#FAF0DC',
    font_family: 'Cormorant Garamond',
    is_save_the_date: false,
    rsvps: [],
  };

  newGuestName = '';
  newGuestSide = 'Bride';
  checkinCode = '';
  saving = false;

  constructor(private cardService: WeddingCardService, private toast: ToastService) {
    try {
      const stored = JSON.parse(localStorage.getItem('ey_card_favs') || '[]');
      if (Array.isArray(stored)) this.favorites = new Set(stored);
    } catch {
      /* ignore */
    }
  }

  ngOnInit() {
    this.cardService.getVenues().subscribe((v) => {
      this.venues = v;
      if (!this.currentCard.venue && v.length) this.currentCard.venue = v[0].id;
    });
    this.loadMyCards();
  }

  private loadMyCards() {
    this.cardService.getMyCards().subscribe((cards) => {
      this.savedCards = cards;
      if (cards.length > 0 && !this.currentCard.id) {
        this.loadCardIntoEditor(cards[0]);
      }
    });
  }

  loadCardIntoEditor(c: WeddingCard) {
    const dt = String(c.date || '2027-05-24T17:00:00');
    this.ceremonyTime = dt.length >= 16 ? dt.slice(11, 16) : '17:00';
    this.currentCard = {
      ...c,
      date: dt.slice(0, 10),
    };
    this.activeTab = 'studio';
  }

  startBlankCard() {
    const tpl = this.templates[0];
    this.currentCard = {
      bride_name: 'Ananya',
      groom_name: 'Arjun',
      bride_parents: tpl.eyebrow,
      date: '2027-05-24',
      venue: this.venues[0]?.id ?? null,
      custom_venue_name: tpl.sampleVenue,
      template_id: tpl.id,
      message: tpl.defaultMessage,
      primary_color: tpl.primaryColor,
      background_color: tpl.backgroundColor,
      font_family: 'Cormorant Garamond',
      is_save_the_date: false,
      rsvps: [],
    };
    this.ceremonyTime = '17:00';
    this.activeTab = 'studio';
  }

  get filteredTemplates(): WeddingTemplate[] {
    const q = this.templateSearch.trim().toLowerCase();
    return this.templates.filter((t) => {
      const catOk = this.selectedCategory === 'All Templates' || t.category === this.selectedCategory;
      const colOk = !this.selectedColorHex || t.themeColorTag === this.selectedColorHex;
      const premOk = !this.premiumOnly || !!t.isPremium;
      const qOk =
        !q ||
        `${t.name} ${t.category} ${t.isPremium ? 'premium' : ''} ${t.sampleVenue} ${t.sampleBride} ${t.sampleGroom} ${t.defaultMessage}`
          .toLowerCase()
          .includes(q);
      return catOk && colOk && premOk && qOk;
    });
  }

  get premiumCount(): number {
    return this.templates.filter((t) => t.isPremium).length;
  }

  get activeTemplateIsPremium(): boolean {
    return !!getTemplateById(this.currentCard.template_id).isPremium;
  }

  get composedPreviewCard(): WeddingCard {
    return {
      ...this.currentCard,
      date: `${String(this.currentCard.date || '2027-05-24').slice(0, 10)}T${this.ceremonyTime || '17:00'}:00`,
    };
  }

  showcaseCardFor(t: WeddingTemplate): Partial<WeddingCard> {
    return {
      template_id: t.id,
      bride_name: t.sampleBride,
      groom_name: t.sampleGroom,
      bride_parents: t.eyebrow,
      message: t.defaultMessage,
      primary_color: t.primaryColor,
      background_color: t.backgroundColor,
      date: '2027-05-24T17:00:00',
    };
  }

  applyTemplate(t: WeddingTemplate) {
    const prevTpl = getTemplateById(this.currentCard.template_id);
    this.currentCard.template_id = t.id;
    this.currentCard.primary_color = t.primaryColor;
    this.currentCard.background_color = t.backgroundColor;
    if (!this.currentCard.message || this.currentCard.message === prevTpl.defaultMessage) {
      this.currentCard.message = t.defaultMessage;
    }
    if (!this.currentCard.bride_parents || this.currentCard.bride_parents === prevTpl.eyebrow) {
      this.currentCard.bride_parents = t.eyebrow;
    }
    this.toast.show(`Applied "${t.name}" template`);
  }

  toggleFavorite(t: WeddingTemplate, event: Event) {
    event.stopPropagation();
    if (this.favorites.has(t.id)) this.favorites.delete(t.id);
    else this.favorites.add(t.id);
    try {
      localStorage.setItem('ey_card_favs', JSON.stringify([...this.favorites]));
    } catch {
      /* ignore */
    }
  }

  adjustZoom(delta: number) {
    this.zoom = Math.min(115, Math.max(75, this.zoom + delta));
  }

  get selectedVenueName(): string {
    const v = this.venues.find((x) => x.id == this.currentCard.venue);
    return v ? v.name : this.currentCard.custom_venue_name || 'Gokulam Convention Centre, Kochi';
  }

  downloadHd() {
    downloadWeddingCardPng(this.composedPreviewCard, this.selectedVenueName, this.orientation);
    this.toast.show('High-resolution invitation downloaded');
  }

  onWorldVenueSelected(place: GeoPlace) {
    this.currentCard.venue = null;
    this.currentCard.is_custom_venue = true;
    this.currentCard.custom_venue_name = place.city || place.label;
    this.currentCard.custom_venue_address = place.label;
    this.currentCard.custom_venue_lat = place.lat;
    this.currentCard.custom_venue_lng = place.lng;
    this.toast.show(`Venue set to ${place.label}`);
  }

  clearWorldVenue() {
    this.currentCard.is_custom_venue = false;
    this.currentCard.custom_venue_address = '';
    this.currentCard.custom_venue_lat = undefined;
    this.currentCard.custom_venue_lng = undefined;
  }

  saveAndCopyLink() {
    this.saving = true;
    const payload: any = {
      bride_name: this.currentCard.bride_name,
      groom_name: this.currentCard.groom_name,
      bride_parents: this.currentCard.bride_parents || '',
      date: `${String(this.currentCard.date).slice(0, 10)}T${this.ceremonyTime || '17:00'}:00Z`,
      venue: this.currentCard.venue,
      is_custom_venue: !this.currentCard.venue,
      custom_venue_name: this.selectedVenueName,
      custom_venue_address: this.currentCard.custom_venue_address || '',
      custom_venue_lat: this.currentCard.custom_venue_lat ?? null,
      custom_venue_lng: this.currentCard.custom_venue_lng ?? null,
      template_id: this.currentCard.template_id,
      message: this.currentCard.message,
      primary_color: this.currentCard.primary_color,
      background_color: this.currentCard.background_color,
      font_family: this.currentCard.font_family || 'Cormorant Garamond',
      is_save_the_date: !!this.currentCard.is_save_the_date,
    };

    const req$ = this.currentCard.id
      ? this.cardService.updateCard(this.currentCard.id, payload)
      : this.cardService.createCard(payload);

    req$.subscribe({
      next: (saved) => {
        this.saving = false;
        this.loadCardIntoEditor(saved);
        this.loadMyCards();
        const url = `${window.location.origin}/wedding-card/${saved.id}`;
        navigator.clipboard?.writeText(url).catch(() => {});
        this.toast.show('Card saved & share link copied');
      },
      error: () => {
        this.saving = false;
        this.toast.show('Could not save wedding card', 'warning');
      },
    });
  }

  get rsvps(): any[] {
    return this.currentCard.rsvps || [];
  }

  get attendingCount(): number {
    return this.rsvps.filter((r) => r.is_attending).length;
  }

  get totalGuestCount(): number {
    return this.rsvps.filter((r) => r.is_attending).reduce((sum, r) => sum + (r.guest_count || 1), 0);
  }

  get declinedCount(): number {
    return this.rsvps.filter((r) => !r.is_attending && r.response_status !== 'PENDING').length;
  }

  get pendingCount(): number {
    return this.rsvps.filter((r) => r.response_status === 'PENDING').length;
  }

  addGuest() {
    if (!this.newGuestName.trim()) return;
    if (!this.currentCard.id) {
      this.toast.show('Save your card first to manage guests', 'warning');
      return;
    }
    this.cardService.addGuest(this.currentCard.id, this.newGuestName.trim(), this.newGuestSide).subscribe((r) => {
      this.currentCard.rsvps = [...this.rsvps, r];
      this.newGuestName = '';
      this.toast.show('Guest added');
    });
  }

  remindPending() {
    if (!this.currentCard.id) return;
    this.cardService.remindPending(this.currentCard.id).subscribe((res) => this.toast.show(res.message));
  }

  copyCsv() {
    const csv =
      'Guest,Side,Response,Guests,CheckInCode,CheckedIn,Dietary\n' +
      this.rsvps
        .map((r) =>
          [
            r.guest_name,
            r.side || 'Guest',
            r.response_status || (r.is_attending ? 'Attending' : 'Declined'),
            r.guest_count || 0,
            r.check_in_code || '',
            r.checked_in ? 'Yes' : 'No',
            r.dietary_restrictions || '',
          ].join(',')
        )
        .join('\n');
    navigator.clipboard?.writeText(csv).catch(() => {});
    this.toast.show('RSVP list copied as CSV');
  }

  checkinGuest() {
    if (!this.currentCard.id || !this.checkinCode.trim()) return;
    this.cardService.checkinGuest(this.currentCard.id, this.checkinCode.trim()).subscribe({
      next: (updated) => {
        const idx = this.rsvps.findIndex((r) => r.id === updated.id);
        if (idx >= 0) this.rsvps[idx] = updated;
        this.checkinCode = '';
        this.toast.show(`Checked in ${updated.guest_name}`);
      },
      error: (err) => this.toast.show(err.error?.error || 'Invalid check-in code', 'warning'),
    });
  }
}
