import { WeddingCard } from './wedding-card.model';
import { formatCardDateParts, getTemplateById } from './wedding-card-templates';

/** Render and download a high-resolution PNG of the customized wedding card. */
export function downloadWeddingCardPng(
  card: Partial<WeddingCard>,
  venueName: string,
  orientation: 'portrait' | 'landscape'
): void {
  const tpl = getTemplateById(card.template_id);
  const fg = card.primary_color || tpl.primaryColor;
  const bg = card.background_color || tpl.backgroundColor;
  const accent = tpl.accentColor;
  const parts = formatCardDateParts(card.date);

  const w = orientation === 'landscape' ? 1600 : 1200;
  const h = orientation === 'landscape' ? 1140 : 1680;
  const canvas = document.createElement('canvas');
  canvas.width = w;
  canvas.height = h;
  const ctx = canvas.getContext('2d');
  if (!ctx) return;

  // Base background + subtle radial glow
  ctx.fillStyle = bg;
  ctx.fillRect(0, 0, w, h);
  const grad = ctx.createRadialGradient(w / 2, h * 0.42, 60, w / 2, h * 0.45, Math.max(w, h) * 0.6);
  grad.addColorStop(0, 'rgba(255,255,255,0.14)');
  grad.addColorStop(1, 'rgba(0,0,0,0.16)');
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, w, h);

  // Outer frame + inner arch
  ctx.strokeStyle = accent;
  ctx.lineWidth = 3;
  ctx.strokeRect(42, 42, w - 84, h - 84);

  ctx.lineWidth = 2;
  ctx.beginPath();
  if (orientation === 'portrait') {
    const pad = 74;
    const archR = (w - pad * 2) / 2;
    ctx.moveTo(pad, h - pad);
    ctx.lineTo(pad, pad + archR);
    ctx.arc(w / 2, pad + archR, archR, Math.PI, 0, false);
    ctx.lineTo(w - pad, h - pad);
    ctx.closePath();
  } else {
    ctx.roundRect(72, 72, w - 144, h - 144, 48);
  }
  ctx.stroke();

  // Subtle decorative hanging lamps or floral dots at top corners
  ctx.fillStyle = accent;
  [w * 0.16, w * 0.84].forEach((x) => {
    ctx.beginPath();
    ctx.moveTo(x, 42);
    ctx.lineTo(x, 145);
    ctx.stroke();
    ctx.beginPath();
    ctx.ellipse(x, 156, 22, 8, 0, 0, Math.PI * 2);
    ctx.fill();
  });

  // Typography
  ctx.fillStyle = fg;
  ctx.textAlign = 'center';

  const eyebrow = card.is_save_the_date
    ? 'SAVE THE DATE'
    : (card.bride_parents?.trim() || tpl.eyebrow).toUpperCase();
  ctx.font = '600 24px Montserrat, sans-serif';
  ctx.fillText(eyebrow, w / 2, h * 0.27);

  const bride = card.bride_name || tpl.sampleBride;
  const groom = card.groom_name || tpl.sampleGroom;
  ctx.font = 'italic 600 96px "Cormorant Garamond", Georgia, serif';
  if (orientation === 'portrait') {
    ctx.fillText(bride, w / 2, h * 0.38);
    ctx.font = 'italic 500 58px "Cormorant Garamond", Georgia, serif';
    ctx.fillText('&', w / 2, h * 0.44);
    ctx.font = 'italic 600 96px "Cormorant Garamond", Georgia, serif';
    ctx.fillText(groom, w / 2, h * 0.51);
  } else {
    ctx.fillText(`${bride} & ${groom}`, w / 2, h * 0.43);
  }

  ctx.font = '400 26px Montserrat, sans-serif';
  const msg = card.message || tpl.defaultMessage;
  ctx.fillText(msg.slice(0, 68), w / 2, h * 0.60);

  // Split Date Block
  ctx.font = '600 28px Montserrat, sans-serif';
  ctx.fillText(parts.weekday, w / 2 - 140, h * 0.69);
  ctx.fillText(parts.month, w / 2 + 140, h * 0.69);
  ctx.font = '700 84px "Cormorant Garamond", Georgia, serif';
  ctx.fillText(parts.day, w / 2, h * 0.705);

  ctx.font = '600 26px Montserrat, sans-serif';
  ctx.fillText(parts.year, w / 2, h * 0.755);
  ctx.fillText(`at ${parts.timeLabel}`, w / 2, h * 0.805);
  ctx.fillText(venueName || tpl.sampleVenue, w / 2, h * 0.855);

  const link = document.createElement('a');
  link.download = `${bride}-${groom}-Wedding-Card.png`.replace(/\s+/g, '-');
  link.href = canvas.toDataURL('image/png');
  link.click();
}
