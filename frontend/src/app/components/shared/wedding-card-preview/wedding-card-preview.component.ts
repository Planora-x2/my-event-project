import { Component, Input } from '@angular/core';
import { CommonModule } from '@angular/common';
import { WeddingCard } from '../../../models/wedding-card.model';
import { formatCardDateParts, getTemplateById, WeddingTemplate } from '../../../models/wedding-card-templates';

@Component({
  selector: 'app-wedding-card-preview',
  standalone: true,
  imports: [CommonModule],
  templateUrl: './wedding-card-preview.component.html',
  styleUrl: './wedding-card-preview.component.css',
})
export class WeddingCardPreviewComponent {
  @Input() card: Partial<WeddingCard> = {};
  @Input() venueName = 'Grand Pavilion, Kochi';
  @Input() orientation: 'portrait' | 'landscape' = 'portrait';
  @Input() compact = false;
  @Input() zoom = 100;

  get template(): WeddingTemplate {
    return getTemplateById(this.card?.template_id);
  }

  get fgColor(): string {
    return this.card?.primary_color || this.template.primaryColor;
  }

  get bgColor(): string {
    return this.card?.background_color || this.template.bgGradient || this.template.backgroundColor;
  }

  get initialsPair(): string {
    const b = (this.card?.bride_name || this.template.sampleBride || 'A').trim().charAt(0).toUpperCase();
    const g = (this.card?.groom_name || this.template.sampleGroom || 'A').trim().charAt(0).toUpperCase();
    return `${b} | ${g}`;
  }

  get accentColor(): string {
    return this.template.accentColor;
  }

  get dateParts() {
    return formatCardDateParts(this.card?.date);
  }

  get eyebrowText(): string {
    if (this.card?.is_save_the_date) return 'Save the date';
    return this.card?.bride_parents?.trim() || this.template.eyebrow;
  }
}
