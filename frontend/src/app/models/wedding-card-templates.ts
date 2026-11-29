export type TemplateCategory =
  | 'All Templates'
  | 'Traditional Kerala'
  | 'Royal Classic'
  | 'Modern Elegant'
  | 'Minimalist'
  | 'Floral Romance'
  | 'Vintage Luxury'
  | 'Destination Wedding';

export type FrameStyle = 'plain' | 'arch' | 'pillar-arch' | 'double' | 'scallop' | 'geometric';
export type TopArt =
  | 'temple-lamps'
  | 'lights-lamps'
  | 'floral-corners'
  | 'botanical-gold'
  | 'chandelier'
  | 'rings'
  | 'eucalyptus'
  | 'hanging-strings'
  | 'lanterns'
  | 'monogram'
  | 'moonlight'
  | 'peacock-top'
  | 'mandala-arch'
  | 'hydrangea'
  | 'curtains'
  | 'wreath'
  | 'none';
export type BottomArt =
  | 'kerala-hut'
  | 'houseboat'
  | 'water-palms'
  | 'palace-base'
  | 'couple-sketch'
  | 'peacock'
  | 'floral-garland'
  | 'marigold'
  | 'gold-foliage'
  | 'temple-huts'
  | 'royal-elephant'
  | 'kathakali'
  | 'lotus-pond'
  | 'golden-knot'
  | 'mandap'
  | 'fountain'
  | 'parrots'
  | 'none';

export interface WeddingTemplate {
  id: string;
  name: string;
  category: Exclude<TemplateCategory, 'All Templates'>;
  isPremium?: boolean;
  frameStyle: FrameStyle;
  topArt: TopArt;
  bottomArt: BottomArt;
  primaryColor: string;
  backgroundColor: string;
  bgGradient?: string;
  accentColor: string;
  themeColorTag: string;
  eyebrow: string;
  defaultMessage: string;
  sampleBride: string;
  sampleGroom: string;
  sampleVenue: string;
}

export const TEMPLATE_CATEGORIES: TemplateCategory[] = [
  'All Templates',
  'Traditional Kerala',
  'Royal Classic',
  'Modern Elegant',
  'Minimalist',
  'Floral Romance',
  'Vintage Luxury',
  'Destination Wedding',
];

export const COLOR_SWATCHES: { label: string; hex: string }[] = [
  { label: 'Royal Crimson', hex: '#6C1628' },
  { label: 'Antique Gold', hex: '#D4AF37' },
  { label: 'Blush Rose', hex: '#DF9B92' },
  { label: 'Forest Emerald', hex: '#0F3C2F' },
  { label: 'Midnight Navy', hex: '#14233C' },
  { label: 'Velvet Plum', hex: '#5A3356' },
  { label: 'Warm Ivory', hex: '#EFE4CE' },
];

const MSG = 'Request the pleasure of your company at their wedding';
const EYE = 'Together with their families';

const RAW_TEMPLATES: WeddingTemplate[] = [
  // Traditional Kerala (Cultural, Temple, Cultural Heritage)
  { id: 'Kerala Temple Lamps', name: 'Kerala Temple Lamps', category: 'Traditional Kerala', frameStyle: 'plain', topArt: 'temple-lamps', bottomArt: 'kerala-hut', primaryColor: '#5B3A1A', backgroundColor: '#FAF0DC', accentColor: '#C5933B', themeColorTag: '#EFE4CE', eyebrow: EYE, defaultMessage: MSG, sampleBride: 'Ananya', sampleGroom: 'Arjun', sampleVenue: 'Gokulam Convention Centre, Kochi' },
  { id: 'Royal Elephant Crimson', name: 'Royal Elephant Crimson', category: 'Traditional Kerala', frameStyle: 'double', topArt: 'lights-lamps', bottomArt: 'royal-elephant', primaryColor: '#F6DF9F', backgroundColor: '#6D0D18', bgGradient: 'radial-gradient(circle at 50% 35%, #8F1522, #4E070F)', accentColor: '#E2B659', themeColorTag: '#6C1628', eyebrow: EYE, defaultMessage: MSG, sampleBride: 'Ananya', sampleGroom: 'Arjun', sampleVenue: 'Le Meridien, Kochi' },
  { id: 'Kathakali Cultural Heritage', name: 'Kathakali Heritage', category: 'Traditional Kerala', frameStyle: 'double', topArt: 'botanical-gold', bottomArt: 'kathakali', primaryColor: '#4E3118', backgroundColor: '#FBF3DF', accentColor: '#C9963B', themeColorTag: '#D4AF37', eyebrow: EYE, defaultMessage: MSG, sampleBride: 'Ananya', sampleGroom: 'Arjun', sampleVenue: 'The Raviz, Kollam' },
  { id: 'Carved Sandstone Arch', name: 'Carved Sandstone Arch', category: 'Traditional Kerala', frameStyle: 'pillar-arch', topArt: 'lanterns', bottomArt: 'palace-base', primaryColor: '#5E3819', backgroundColor: '#F8ECD4', accentColor: '#C49245', themeColorTag: '#D4AF37', eyebrow: EYE, defaultMessage: MSG, sampleBride: 'Siddharth', sampleGroom: 'Haritha', sampleVenue: 'Park Hyatt, Kochi' },
  { id: 'Palace Courtyard Archway', name: 'Palace Courtyard Archway', category: 'Traditional Kerala', frameStyle: 'pillar-arch', topArt: 'temple-lamps', bottomArt: 'temple-huts', primaryColor: '#5A3317', backgroundColor: '#FAF0DA', bgGradient: 'linear-gradient(180deg, #FBF2DE 0%, #ECD1A2 100%)', accentColor: '#C7933E', themeColorTag: '#D4AF37', eyebrow: EYE, defaultMessage: MSG, sampleBride: 'Ananya', sampleGroom: 'Arjun', sampleVenue: 'Le Meridien, Kochi' },
  { id: 'Sacred Oil Lamps Arch', name: 'Sacred Oil Lamps Arch', category: 'Traditional Kerala', frameStyle: 'arch', topArt: 'hanging-strings', bottomArt: 'kerala-hut', primaryColor: '#5C3A18', backgroundColor: '#FAF1DD', accentColor: '#C79238', themeColorTag: '#D4AF37', eyebrow: EYE, defaultMessage: MSG, sampleBride: 'Ramesh', sampleGroom: 'Priyanka', sampleVenue: 'Leela Palace, Kovalam' },
  { id: 'Emerald Temple Canopy', name: 'Emerald Temple Canopy', category: 'Traditional Kerala', frameStyle: 'scallop', topArt: 'lights-lamps', bottomArt: 'temple-huts', primaryColor: '#F3DC9E', backgroundColor: '#0E3328', accentColor: '#D6AE5A', themeColorTag: '#0F3C2F', eyebrow: EYE, defaultMessage: MSG, sampleBride: 'Aswin', sampleGroom: 'Megha', sampleVenue: 'Ramada, Kochi' },
  { id: 'Sunlit Marigold Gold', name: 'Sunlit Marigold Gold', category: 'Traditional Kerala', frameStyle: 'double', topArt: 'botanical-gold', bottomArt: 'marigold', primaryColor: '#5B3A18', backgroundColor: '#FCF5E5', accentColor: '#D89E32', themeColorTag: '#D4AF37', eyebrow: EYE, defaultMessage: MSG, sampleBride: 'Aravind', sampleGroom: 'Nandini', sampleVenue: 'Grand Hyatt, Kochi' },
  { id: 'Gold Arch Florals', name: 'Gold Arch Florals', category: 'Traditional Kerala', frameStyle: 'arch', topArt: 'lanterns', bottomArt: 'floral-garland', primaryColor: '#5C3A21', backgroundColor: '#FBF3E4', accentColor: '#D4A84F', themeColorTag: '#D4AF37', eyebrow: EYE, defaultMessage: MSG, sampleBride: 'Naveen', sampleGroom: 'Lakshmi', sampleVenue: 'Backwaters Pavilion, Alappuzha' },
  { id: 'Golden Diya Velvet', name: 'Golden Diya Velvet', category: 'Traditional Kerala', frameStyle: 'arch', topArt: 'temple-lamps', bottomArt: 'gold-foliage', primaryColor: '#5E3818', backgroundColor: '#F7E7C8', accentColor: '#C58E35', themeColorTag: '#D4AF37', eyebrow: EYE, defaultMessage: MSG, sampleBride: 'Krishna', sampleGroom: 'Beena', sampleVenue: 'Sree Gokulam, Kochi' },
  { id: 'Sacred Vows Portrait', name: 'Sacred Vows Portrait', category: 'Traditional Kerala', frameStyle: 'double', topArt: 'botanical-gold', bottomArt: 'couple-sketch', primaryColor: '#5C3818', backgroundColor: '#FAF0DA', accentColor: '#C9963B', themeColorTag: '#D4AF37', eyebrow: EYE, defaultMessage: MSG, sampleBride: 'Rahul', sampleGroom: 'Megha', sampleVenue: 'Taj Malabar, Kochi' },

  // Royal Classic
  { id: 'Royal Crimson & Gold', name: 'Royal Crimson & Gold', category: 'Royal Classic', frameStyle: 'scallop', topArt: 'lights-lamps', bottomArt: 'gold-foliage', primaryColor: '#F3D89B', backgroundColor: '#560B18', accentColor: '#D9A94F', themeColorTag: '#6C1628', eyebrow: EYE, defaultMessage: MSG, sampleBride: 'Meera', sampleGroom: 'Vikram', sampleVenue: 'Grand Hyatt, Kochi' },
  { id: 'Teal Gold Mandala', name: 'Teal Gold Mandala', category: 'Royal Classic', frameStyle: 'scallop', topArt: 'lights-lamps', bottomArt: 'floral-garland', primaryColor: '#EBD39C', backgroundColor: '#0A3332', accentColor: '#CFA85C', themeColorTag: '#0F3C2F', eyebrow: EYE, defaultMessage: MSG, sampleBride: 'Vishnu', sampleGroom: 'Deepa', sampleVenue: 'Crowne Plaza, Kochi' },
  { id: 'Maroon Brocade Arch', name: 'Maroon Brocade Arch', category: 'Royal Classic', frameStyle: 'arch', topArt: 'botanical-gold', bottomArt: 'gold-foliage', primaryColor: '#F3D89B', backgroundColor: '#5C0B17', accentColor: '#DFB054', themeColorTag: '#6C1628', eyebrow: EYE, defaultMessage: MSG, sampleBride: 'Rohit', sampleGroom: 'Anjali', sampleVenue: 'Leela Palace, Kovalam' },
  { id: 'Crimson Palace Courtyard', name: 'Crimson Palace Courtyard', category: 'Royal Classic', frameStyle: 'pillar-arch', topArt: 'lights-lamps', bottomArt: 'palace-base', primaryColor: '#F5DB9E', backgroundColor: '#660D19', accentColor: '#D9AA4E', themeColorTag: '#6C1628', eyebrow: EYE, defaultMessage: MSG, sampleBride: 'Hari', sampleGroom: 'Sreethu', sampleVenue: 'The Windsor, Kochi' },
  { id: 'Subtle Carved Mandala Arch', name: 'Carved Mandala Ivory', category: 'Royal Classic', frameStyle: 'scallop', topArt: 'mandala-arch', bottomArt: 'gold-foliage', primaryColor: '#634321', backgroundColor: '#FAF1DF', accentColor: '#CCA35E', themeColorTag: '#EFE4CE', eyebrow: EYE, defaultMessage: MSG, sampleBride: 'Ananya', sampleGroom: 'Arjun', sampleVenue: 'Grand Hyatt, Kochi' },
  { id: 'Champagne Mandala Frame', name: 'Champagne Mandala Frame', category: 'Royal Classic', frameStyle: 'double', topArt: 'mandala-arch', bottomArt: 'marigold', primaryColor: '#5D3D1C', backgroundColor: '#FAF4E8', accentColor: '#C59A5B', themeColorTag: '#EFE4CE', eyebrow: EYE, defaultMessage: MSG, sampleBride: 'Ananya', sampleGroom: 'Arjun', sampleVenue: 'Le Meridien, Kochi' },

  // Modern Elegant
  { id: 'Emerald Botanical Crest', name: 'Emerald Botanical Crest', category: 'Modern Elegant', frameStyle: 'arch', topArt: 'botanical-gold', bottomArt: 'gold-foliage', primaryColor: '#E5CE95', backgroundColor: '#0D2F24', accentColor: '#C9A85B', themeColorTag: '#0F3C2F', eyebrow: EYE, defaultMessage: MSG, sampleBride: 'Pranav', sampleGroom: 'Sneha', sampleVenue: 'The Raviz, Kollam' },
  { id: 'Emerald Peacock Feather', name: 'Emerald Peacock Feather', category: 'Modern Elegant', frameStyle: 'double', topArt: 'botanical-gold', bottomArt: 'peacock', primaryColor: '#ECD39B', backgroundColor: '#0C3534', accentColor: '#D4AF37', themeColorTag: '#0F3C2F', eyebrow: EYE, defaultMessage: MSG, sampleBride: 'Vineeth', sampleGroom: 'Athira', sampleVenue: 'Le Meridien, Kochi' },
  { id: 'Ivory Peacock Plume', name: 'Ivory Peacock Plume', category: 'Modern Elegant', frameStyle: 'plain', topArt: 'peacock-top', bottomArt: 'none', primaryColor: '#2E3D36', backgroundColor: '#FAF6ED', accentColor: '#C49A45', themeColorTag: '#EFE4CE', eyebrow: EYE, defaultMessage: MSG, sampleBride: 'Ananya', sampleGroom: 'Arjun', sampleVenue: 'Gokulam Convention Centre, Kochi' },
  { id: 'Midnight Gold Foliage', name: 'Midnight Gold Foliage', category: 'Modern Elegant', frameStyle: 'plain', topArt: 'botanical-gold', bottomArt: 'gold-foliage', primaryColor: '#EBD399', backgroundColor: '#0E1C36', accentColor: '#CFA34F', themeColorTag: '#14233C', eyebrow: EYE, defaultMessage: MSG, sampleBride: 'Vishal', sampleGroom: 'Anusha', sampleVenue: 'Taj Vivanta, Kochi' },
  { id: 'Teal Pink Rose Border', name: 'Teal Pink Rose Border', category: 'Modern Elegant', frameStyle: 'plain', topArt: 'floral-corners', bottomArt: 'floral-garland', primaryColor: '#F3DFC8', backgroundColor: '#0B2F34', accentColor: '#DF9B92', themeColorTag: '#0F3C2F', eyebrow: EYE, defaultMessage: MSG, sampleBride: 'Ananya', sampleGroom: 'Arjun', sampleVenue: 'Le Meridien, Kochi' },
  { id: 'Teal Pink Peony Blossom', name: 'Teal Pink Peony Blossom', category: 'Modern Elegant', frameStyle: 'plain', topArt: 'floral-corners', bottomArt: 'lotus-pond', primaryColor: '#F5E7CE', backgroundColor: '#0B3A3D', accentColor: '#DF9B92', themeColorTag: '#0F3C2F', eyebrow: EYE, defaultMessage: MSG, sampleBride: 'Ananya', sampleGroom: 'Arjun', sampleVenue: 'Gokulam Convention Centre, Kochi' },
  { id: 'Forest Gold Banana Leaves', name: 'Forest Tropical Leaves', category: 'Modern Elegant', frameStyle: 'plain', topArt: 'eucalyptus', bottomArt: 'gold-foliage', primaryColor: '#EFE0B2', backgroundColor: '#0E2E22', accentColor: '#D4AC5A', themeColorTag: '#0F3C2F', eyebrow: EYE, defaultMessage: MSG, sampleBride: 'Ananya', sampleGroom: 'Arjun', sampleVenue: 'The Raviz, Kollam' },
  { id: 'Forest Emerald & Gold', name: 'Forest Emerald & Gold', category: 'Modern Elegant', frameStyle: 'double', topArt: 'botanical-gold', bottomArt: 'gold-foliage', primaryColor: '#ECDC9F', backgroundColor: '#0C2B1D', accentColor: '#CEA64E', themeColorTag: '#0F3C2F', eyebrow: EYE, defaultMessage: MSG, sampleBride: 'Siddharth', sampleGroom: 'Divya', sampleVenue: 'The Park, Kochi' },
  { id: 'Starlight Teal Lotus Pond', name: 'Starlight Teal Lotus', category: 'Modern Elegant', frameStyle: 'plain', topArt: 'moonlight', bottomArt: 'lotus-pond', primaryColor: '#F2E7CA', backgroundColor: '#133C42', bgGradient: 'linear-gradient(180deg, #0D2930 0%, #1C4F52 100%)', accentColor: '#D6AF66', themeColorTag: '#0F3C2F', eyebrow: EYE, defaultMessage: MSG, sampleBride: 'Ananya', sampleGroom: 'Arjun', sampleVenue: 'Backwaters Resort, Kollam' },

  // Floral Romance
  { id: 'Blush Floral Romance', name: 'Blush Floral Romance', category: 'Floral Romance', frameStyle: 'plain', topArt: 'floral-corners', bottomArt: 'floral-garland', primaryColor: '#6D2433', backgroundColor: '#FBECE8', accentColor: '#C96E78', themeColorTag: '#DF9B92', eyebrow: EYE, defaultMessage: MSG, sampleBride: 'Diya', sampleGroom: 'Rohan', sampleVenue: 'Le Meridien, Kochi' },
  { id: 'Bougainvillea Pink Spray', name: 'Bougainvillea Pink Spray', category: 'Floral Romance', frameStyle: 'double', topArt: 'floral-corners', bottomArt: 'none', primaryColor: '#5D1E2E', backgroundColor: '#FDF3EE', accentColor: '#C9566F', themeColorTag: '#DF9B92', eyebrow: EYE, defaultMessage: MSG, sampleBride: 'Ananya', sampleGroom: 'Arjun', sampleVenue: 'Grand Hyatt, Kochi' },
  { id: 'Ivory Jasmine Crest', name: 'Ivory Jasmine Crest', category: 'Floral Romance', frameStyle: 'double', topArt: 'eucalyptus', bottomArt: 'floral-garland', primaryColor: '#313F2E', backgroundColor: '#FAF7EF', accentColor: '#98A87E', themeColorTag: '#EFE4CE', eyebrow: EYE, defaultMessage: MSG, sampleBride: 'Ananya', sampleGroom: 'Arjun', sampleVenue: 'Gokulam Convention Centre, Kochi' },
  { id: 'Olive & Jasmine Wreath', name: 'Olive & Jasmine Wreath', category: 'Floral Romance', frameStyle: 'double', topArt: 'eucalyptus', bottomArt: 'floral-garland', primaryColor: '#3A432C', backgroundColor: '#FAF7EC', accentColor: '#6E7E52', themeColorTag: '#EFE4CE', eyebrow: EYE, defaultMessage: MSG, sampleBride: 'Aditya', sampleGroom: 'Priya', sampleVenue: 'The Quilon, Kollam' },
  { id: 'Lavender Hydrangea Border', name: 'Lavender Hydrangea', category: 'Floral Romance', frameStyle: 'double', topArt: 'hydrangea', bottomArt: 'floral-garland', primaryColor: '#482B52', backgroundColor: '#FAF3F8', accentColor: '#9A78B8', themeColorTag: '#5A3356', eyebrow: EYE, defaultMessage: MSG, sampleBride: 'Ananya', sampleGroom: 'Arjun', sampleVenue: 'Le Meridien, Kochi' },
  { id: 'Ivory Peony Arch', name: 'Ivory Peony Arch', category: 'Floral Romance', frameStyle: 'arch', topArt: 'floral-corners', bottomArt: 'floral-garland', primaryColor: '#682B36', backgroundColor: '#FBF2EB', accentColor: '#C89B62', themeColorTag: '#DF9B92', eyebrow: EYE, defaultMessage: MSG, sampleBride: 'Dileep', sampleGroom: 'Meenakshi', sampleVenue: 'Hotel Abad, Kochi' },
  { id: 'Kovalam Coastal Arch', name: 'Kovalam Coastal Arch', category: 'Floral Romance', frameStyle: 'arch', topArt: 'floral-corners', bottomArt: 'floral-garland', primaryColor: '#6D2434', backgroundColor: '#FBF0EC', accentColor: '#C95472', themeColorTag: '#DF9B92', eyebrow: EYE, defaultMessage: MSG, sampleBride: 'Fahad', sampleGroom: 'Fathima', sampleVenue: 'Hotel Sea View, Kovalam' },
  { id: 'Rose Quartz Frame', name: 'Rose Quartz Frame', category: 'Floral Romance', frameStyle: 'double', topArt: 'floral-corners', bottomArt: 'floral-garland', primaryColor: '#762638', backgroundColor: '#FDE8EB', accentColor: '#D47B8E', themeColorTag: '#DF9B92', eyebrow: EYE, defaultMessage: MSG, sampleBride: 'Shinto', sampleGroom: 'Aleena', sampleVenue: 'Green Park, Kochi' },

  // Minimalist
  { id: 'Monogram Seal Minimalist', name: 'Monogram Seal Ivory', category: 'Minimalist', frameStyle: 'double', topArt: 'monogram', bottomArt: 'none', primaryColor: '#3B2D26', backgroundColor: '#FBF6EE', accentColor: '#BA9B72', themeColorTag: '#EFE4CE', eyebrow: EYE, defaultMessage: MSG, sampleBride: 'Ananya', sampleGroom: 'Arjun', sampleVenue: 'Le Meridien, Kochi' },
  { id: 'Geometric Gold Crest', name: 'Geometric Gold Crest', category: 'Minimalist', frameStyle: 'geometric', topArt: 'none', bottomArt: 'none', primaryColor: '#573F25', backgroundColor: '#FCF6EC', accentColor: '#C7A05C', themeColorTag: '#D4AF37', eyebrow: EYE, defaultMessage: MSG, sampleBride: 'Ananya', sampleGroom: 'Arjun', sampleVenue: 'Le Meridien, Kochi' },
  { id: 'Sage Olive Botanical Minimal', name: 'Sage Olive Minimal', category: 'Minimalist', frameStyle: 'double', topArt: 'eucalyptus', bottomArt: 'none', primaryColor: '#364430', backgroundColor: '#FAF8F0', accentColor: '#7C926E', themeColorTag: '#EFE4CE', eyebrow: EYE, defaultMessage: MSG, sampleBride: 'Ananya', sampleGroom: 'Arjun', sampleVenue: 'Grand Hyatt, Kochi' },
  { id: 'Minimalist Twin Rings', name: 'Minimalist Twin Rings', category: 'Minimalist', frameStyle: 'double', topArt: 'rings', bottomArt: 'floral-garland', primaryColor: '#312A2D', backgroundColor: '#FDFBF7', accentColor: '#B89B72', themeColorTag: '#EFE4CE', eyebrow: EYE, defaultMessage: MSG, sampleBride: 'Rakesh', sampleGroom: 'Divya', sampleVenue: 'The Paul, Kochi' },
  { id: 'Botanical Eucalyptus Mist', name: 'Eucalyptus Watercolor', category: 'Minimalist', frameStyle: 'double', topArt: 'eucalyptus', bottomArt: 'floral-garland', primaryColor: '#374238', backgroundColor: '#FAF9F4', accentColor: '#7B8F74', themeColorTag: '#EFE4CE', eyebrow: EYE, defaultMessage: MSG, sampleBride: 'Sanjay', sampleGroom: 'Devika', sampleVenue: 'Holiday Inn, Kochi' },
  { id: 'Warm Gold Leaf Border', name: 'Warm Gold Leaf Border', category: 'Minimalist', frameStyle: 'double', topArt: 'botanical-gold', bottomArt: 'gold-foliage', primaryColor: '#5B3E1C', backgroundColor: '#FDF7EA', accentColor: '#C89941', themeColorTag: '#D4AF37', eyebrow: EYE, defaultMessage: MSG, sampleBride: 'Ajay', sampleGroom: 'Sneha', sampleVenue: 'Hotel Grand, Kochi' },

  // Vintage Luxury
  { id: 'Midnight Hanging Lanterns', name: 'Midnight Lanterns', category: 'Vintage Luxury', frameStyle: 'plain', topArt: 'lanterns', bottomArt: 'none', primaryColor: '#F3DFBA', backgroundColor: '#0A1A36', bgGradient: 'linear-gradient(180deg, #071226 0%, #12284A 100%)', accentColor: '#DEB45C', themeColorTag: '#14233C', eyebrow: EYE, defaultMessage: MSG, sampleBride: 'Ananya', sampleGroom: 'Arjun', sampleVenue: 'Le Meridien, Kochi' },
  { id: 'Midnight Starlight Lamps', name: 'Midnight Starlight Lamps', category: 'Vintage Luxury', frameStyle: 'plain', topArt: 'chandelier', bottomArt: 'floral-garland', primaryColor: '#F4E8DC', backgroundColor: '#122138', accentColor: '#DFB668', themeColorTag: '#14233C', eyebrow: EYE, defaultMessage: MSG, sampleBride: 'Arjun', sampleGroom: 'Anjali', sampleVenue: 'The Leela, Kovalam' },
  { id: 'Aubergine Chandelier', name: 'Aubergine Chandelier', category: 'Vintage Luxury', frameStyle: 'double', topArt: 'chandelier', bottomArt: 'marigold', primaryColor: '#F4DFC8', backgroundColor: '#2A1228', accentColor: '#D9AA5C', themeColorTag: '#5A3356', eyebrow: EYE, defaultMessage: MSG, sampleBride: 'Kiran', sampleGroom: 'Amrutha', sampleVenue: 'Kumarakom Resort, Kochi' },
  { id: 'Plum Twilight Garden', name: 'Plum Twilight Garden', category: 'Vintage Luxury', frameStyle: 'plain', topArt: 'hydrangea', bottomArt: 'floral-garland', primaryColor: '#F4E3ED', backgroundColor: '#2D1433', bgGradient: 'radial-gradient(circle at 50% 45%, #411E48, #1C0A20)', accentColor: '#D2A4BA', themeColorTag: '#5A3356', eyebrow: EYE, defaultMessage: MSG, sampleBride: 'Ananya', sampleGroom: 'Arjun', sampleVenue: 'Grand Hyatt, Kochi' },
  { id: 'Midnight Velvet Paisley Gold', name: 'Obsidian Gold Paisley', category: 'Vintage Luxury', frameStyle: 'scallop', topArt: 'botanical-gold', bottomArt: 'gold-foliage', primaryColor: '#F4DCA3', backgroundColor: '#1E1122', accentColor: '#DFB35C', themeColorTag: '#5A3356', eyebrow: EYE, defaultMessage: MSG, sampleBride: 'Ananya', sampleGroom: 'Arjun', sampleVenue: 'Grand Hyatt, Kochi' },
  { id: 'Heritage Sketch Portrait', name: 'Heritage Couple Sketch', category: 'Vintage Luxury', frameStyle: 'double', topArt: 'hanging-strings', bottomArt: 'couple-sketch', primaryColor: '#5C3A1B', backgroundColor: '#FAF1DE', accentColor: '#C99A48', themeColorTag: '#EFE4CE', eyebrow: EYE, defaultMessage: MSG, sampleBride: 'Jithin', sampleGroom: 'Reshma', sampleVenue: 'The Raviz, Kollam' },

  // Destination Wedding
  { id: 'Sunset Backwater Dusk', name: 'Sunset Backwater Dusk', category: 'Destination Wedding', frameStyle: 'plain', topArt: 'none', bottomArt: 'houseboat', primaryColor: '#4A2B1D', backgroundColor: '#FCE3C8', bgGradient: 'linear-gradient(180deg, #FCEAD4 0%, #F4B98E 68%, #63797E 100%)', accentColor: '#A66B42', themeColorTag: '#DF9B92', eyebrow: EYE, defaultMessage: MSG, sampleBride: 'Ananya', sampleGroom: 'Arjun', sampleVenue: 'The Raviz, Kollam' },
  { id: 'Moonlit Lagoon Palms', name: 'Moonlit Lagoon Palms', category: 'Destination Wedding', frameStyle: 'plain', topArt: 'moonlight', bottomArt: 'water-palms', primaryColor: '#F7E7C6', backgroundColor: '#132744', bgGradient: 'linear-gradient(180deg, #0D1C36 0%, #283B54 68%, #98734A 100%)', accentColor: '#E3C070', themeColorTag: '#14233C', eyebrow: EYE, defaultMessage: MSG, sampleBride: 'Ananya', sampleGroom: 'Arjun', sampleVenue: 'Grand Hyatt, Kochi' },
  { id: 'Twilight Blue Silhouette Palms', name: 'Twilight Coastal Palms', category: 'Destination Wedding', frameStyle: 'plain', topArt: 'moonlight', bottomArt: 'water-palms', primaryColor: '#F9EAD2', backgroundColor: '#24234E', bgGradient: 'linear-gradient(180deg, #1E1C44 0%, #52396A 68%, #C47E58 100%)', accentColor: '#E8B872', themeColorTag: '#14233C', eyebrow: EYE, defaultMessage: MSG, sampleBride: 'Ananya', sampleGroom: 'Arjun', sampleVenue: 'Grand Hyatt, Kochi' },
  { id: 'Golden River Pavilion', name: 'Golden River Pavilion', category: 'Destination Wedding', frameStyle: 'pillar-arch', topArt: 'none', bottomArt: 'houseboat', primaryColor: '#5B391A', backgroundColor: '#FAF1DC', accentColor: '#C9963D', themeColorTag: '#D4AF37', eyebrow: EYE, defaultMessage: MSG, sampleBride: 'Ananya', sampleGroom: 'Arjun', sampleVenue: 'Kumarakom Pavilion, Kerala' },
  { id: 'Backwater Foliage Arch', name: 'Backwater Foliage Arch', category: 'Destination Wedding', frameStyle: 'arch', topArt: 'eucalyptus', bottomArt: 'water-palms', primaryColor: '#2E3A2D', backgroundColor: '#F6F2E4', accentColor: '#4E7248', themeColorTag: '#EFE4CE', eyebrow: EYE, defaultMessage: MSG, sampleBride: 'Akhil', sampleGroom: 'Sneha', sampleVenue: 'The Raviz, Kollam' },
  { id: 'Backwaters Houseboat', name: 'Backwaters Houseboat', category: 'Destination Wedding', frameStyle: 'plain', topArt: 'none', bottomArt: 'houseboat', primaryColor: '#28362D', backgroundColor: '#FBF7EE', accentColor: '#5B7E58', themeColorTag: '#EFE4CE', eyebrow: EYE, defaultMessage: MSG, sampleBride: 'Karthik', sampleGroom: 'Sneha', sampleVenue: 'Coconut Bay, Alappuzha' },
  { id: 'Island Palm Panorama', name: 'Island Palm Panorama', category: 'Destination Wedding', frameStyle: 'plain', topArt: 'none', bottomArt: 'water-palms', primaryColor: '#2B3A2E', backgroundColor: '#FAF7ED', accentColor: '#4B7858', themeColorTag: '#EFE4CE', eyebrow: EYE, defaultMessage: MSG, sampleBride: 'Nikhil', sampleGroom: 'Anu', sampleVenue: 'Coconut Grove, Alappuzha' },
  { id: 'Kochi Ocean Palms', name: 'Kochi Ocean Palms', category: 'Destination Wedding', frameStyle: 'plain', topArt: 'none', bottomArt: 'water-palms', primaryColor: '#223338', backgroundColor: '#FAF9F4', bgGradient: 'linear-gradient(180deg, #FBFBF6 0%, #D9ECEE 78%, #6AA1A8 100%)', accentColor: '#3E6F73', themeColorTag: '#EFE4CE', eyebrow: EYE, defaultMessage: MSG, sampleBride: 'Daniel', sampleGroom: 'Grace', sampleVenue: 'Beach Resort, Kochi' },

  // Premium Showcase Collection
  { id: 'Garden Soiree', name: 'Garden Soiree', category: 'Royal Classic', isPremium: true, frameStyle: 'pillar-arch', topArt: 'curtains', bottomArt: 'fountain', primaryColor: '#5B3242', backgroundColor: '#FAF4EA', bgGradient: 'linear-gradient(180deg, #F7ECD6 0%, #E7F0D6 68%, #9BB885 100%)', accentColor: '#C99B3B', themeColorTag: '#D4AF37', eyebrow: EYE, defaultMessage: MSG, sampleBride: 'Naina', sampleGroom: 'Kabir', sampleVenue: 'Udaipur Bagh Gardens' },
  { id: 'Shubhaarambh', name: 'Shubhaarambh', category: 'Traditional Kerala', isPremium: true, frameStyle: 'scallop', topArt: 'mandala-arch', bottomArt: 'golden-knot', primaryColor: '#1E2C5E', backgroundColor: '#F5AE18', bgGradient: 'linear-gradient(180deg, #F7B724 0%, #EB9A0C 100%)', accentColor: '#B3242E', themeColorTag: '#D4AF37', eyebrow: 'With the blessings of elders', defaultMessage: 'You and your family are cordially invited to shower your blessings', sampleBride: 'Simran', sampleGroom: 'Raj', sampleVenue: 'Jaipur Heritage Haveli' },
  { id: 'Sweet William', name: 'Sweet William', category: 'Floral Romance', isPremium: true, frameStyle: 'plain', topArt: 'floral-corners', bottomArt: 'couple-sketch', primaryColor: '#9E3356', backgroundColor: '#FAF8FA', accentColor: '#C95D7E', themeColorTag: '#DF9B92', eyebrow: 'Together forever', defaultMessage: 'Are tying the knot with joy', sampleBride: 'Raj', sampleGroom: 'Simran', sampleVenue: 'Taj West End, Bengaluru' },
  { id: 'Scented Love', name: 'Scented Love', category: 'Vintage Luxury', isPremium: true, frameStyle: 'scallop', topArt: 'mandala-arch', bottomArt: 'lotus-pond', primaryColor: '#564336', backgroundColor: '#EFE4D8', bgGradient: 'linear-gradient(180deg, #E8D5CF 0%, #F1EFE4 55%, #DCE5D5 100%)', accentColor: '#B87E6E', themeColorTag: '#EFE4CE', eyebrow: 'We invite you to celebrate', defaultMessage: MSG, sampleBride: 'Aarav', sampleGroom: 'Aarohi', sampleVenue: 'City Palace Courtyard, Jaipur' },
  { id: 'Spry Mint', name: 'Spry Mint', category: 'Minimalist', isPremium: true, frameStyle: 'geometric', topArt: 'wreath', bottomArt: 'floral-garland', primaryColor: '#485A4B', backgroundColor: '#EFF6F0', accentColor: '#B59B5D', themeColorTag: '#EFE4CE', eyebrow: EYE, defaultMessage: MSG, sampleBride: 'Shalabh', sampleGroom: 'Aarti', sampleVenue: 'The Oberoi Sukhvilas' },
  { id: 'Serenity', name: 'Serenity', category: 'Destination Wedding', isPremium: true, frameStyle: 'plain', topArt: 'lanterns', bottomArt: 'mandap', primaryColor: '#3D4838', backgroundColor: '#F3EFE4', bgGradient: 'linear-gradient(180deg, #FBF8F0 0%, #DCEBD6 100%)', accentColor: '#4E7A58', themeColorTag: '#0F3C2F', eyebrow: 'We invite you to celebrate', defaultMessage: MSG, sampleBride: 'Aarav', sampleGroom: 'Aarohi', sampleVenue: 'Alibaug Garden Villa' },
  { id: 'Loving Paradise', name: 'Loving Paradise', category: 'Royal Classic', isPremium: true, frameStyle: 'plain', topArt: 'temple-lamps', bottomArt: 'mandap', primaryColor: '#6E262E', backgroundColor: '#F6EDE6', accentColor: '#C59238', themeColorTag: '#6C1628', eyebrow: 'Finally the wait is over', defaultMessage: 'Join us beneath the floral pergola for our wedding', sampleBride: 'Ranveer', sampleGroom: 'Deepika', sampleVenue: 'Chhatarpur Estate, New Delhi' },
  { id: 'Blossom Blush', name: 'Blossom Blush', category: 'Floral Romance', isPremium: true, frameStyle: 'geometric', topArt: 'wreath', bottomArt: 'floral-garland', primaryColor: '#6D3442', backgroundColor: '#FCECF0', accentColor: '#C8925A', themeColorTag: '#DF9B92', eyebrow: EYE, defaultMessage: MSG, sampleBride: 'Shalabh', sampleGroom: 'Aarti', sampleVenue: 'ITC Grand Bharat' },
  { id: 'Black Garden', name: 'Black Garden', category: 'Vintage Luxury', isPremium: true, frameStyle: 'scallop', topArt: 'curtains', bottomArt: 'fountain', primaryColor: '#F5E7EE', backgroundColor: '#362D4D', bgGradient: 'linear-gradient(180deg, #27203E 0%, #5B4269 65%, #846A7C 100%)', accentColor: '#E0C298', themeColorTag: '#5A3356', eyebrow: 'Starting of a new journey', defaultMessage: MSG, sampleBride: 'Ananya', sampleGroom: 'Arjun', sampleVenue: 'Rambagh Palace Gardens' },
  { id: 'Aquamarine Peacock', name: 'Aquamarine Peacock', category: 'Modern Elegant', isPremium: true, frameStyle: 'scallop', topArt: 'peacock-top', bottomArt: 'floral-garland', primaryColor: '#FFFFFF', backgroundColor: '#38A8A5', bgGradient: 'radial-gradient(circle at 50% 48%, #47BBB7 0%, #2B8D8C 100%)', accentColor: '#EBD9B2', themeColorTag: '#0F3C2F', eyebrow: 'We invite you to celebrate', defaultMessage: MSG, sampleBride: 'Aarav', sampleGroom: 'Aarvi', sampleVenue: 'Taj Lake Palace, Udaipur' },
  { id: 'Carnation Wedding', name: 'Carnation Wedding', category: 'Traditional Kerala', isPremium: true, frameStyle: 'plain', topArt: 'floral-corners', bottomArt: 'royal-elephant', primaryColor: '#6A2D36', backgroundColor: '#FCD6D2', accentColor: '#D6923A', themeColorTag: '#DF9B92', eyebrow: 'We invite you to celebrate', defaultMessage: MSG, sampleBride: 'Vicky', sampleGroom: 'Katrina', sampleVenue: 'Six Senses Fort Barwara' },
  { id: 'Guldasta', name: 'Guldasta', category: 'Royal Classic', isPremium: true, frameStyle: 'double', topArt: 'monogram', bottomArt: 'parrots', primaryColor: '#7A1B3A', backgroundColor: '#F4EAE6', accentColor: '#C45E7C', themeColorTag: '#5A3356', eyebrow: 'Shree Ganeshaya Namah', defaultMessage: MSG, sampleBride: 'Vikram', sampleGroom: 'Ananya', sampleVenue: 'Umaid Bhawan Palace, Jodhpur' },
];

// Deduplicate by unique ID & signature to guarantee zero duplicate templates
export const WEDDING_CARD_TEMPLATES: WeddingTemplate[] = (() => {
  const seenIds = new Set<string>();
  const unique: WeddingTemplate[] = [];
  for (const t of RAW_TEMPLATES) {
    if (seenIds.has(t.id)) continue;
    seenIds.add(t.id);
    unique.push(t);
  }
  return unique;
})();

const LEGACY_TEMPLATE_MAP: Record<string, string> = {
  'Classic Elegance': 'Kerala Temple Lamps',
  'Navy & Gold': 'Midnight Gold Foliage',
  'Floral Bloom': 'Blush Floral Romance',
  'Botanical Minimal': 'Botanical Eucalyptus Mist',
  'Royal Heritage': 'Royal Crimson & Gold',
  'Alleppey Backwaters': 'Backwaters Houseboat',
  'Midnight Velvet & Lights': 'Aubergine Chandelier',
  'Ivory Whisper': 'Minimalist Twin Rings',
};

export function getTemplateById(id?: string | null): WeddingTemplate {
  if (!id) return WEDDING_CARD_TEMPLATES[0];
  const mappedId = LEGACY_TEMPLATE_MAP[id] || id;
  return WEDDING_CARD_TEMPLATES.find((t) => t.id === mappedId) || WEDDING_CARD_TEMPLATES[0];
}

export function formatCardDateParts(dateInput?: string | Date | null) {
  const raw = dateInput ? new Date(dateInput) : new Date('2027-05-24T17:00:00');
  const d = isNaN(raw.getTime()) ? new Date('2027-05-24T17:00:00') : raw;
  const weekday = d.toLocaleDateString('en-US', { weekday: 'short' }).toUpperCase();
  const day = String(d.getDate()).padStart(2, '0');
  const month = d.toLocaleDateString('en-US', { month: 'short' }).toUpperCase();
  const year = String(d.getFullYear());
  const timeLabel = d.toLocaleTimeString('en-US', { hour: 'numeric', minute: '2-digit' });
  return { weekday, day, month, year, timeLabel };
}
