import { Injectable } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';
import { map } from 'rxjs/operators';
import { API_BASE } from '../../constants';
import { WeddingCard, Venue } from '../../models/wedding-card.model';

const unwrap = <T>(res: any): T[] => (Array.isArray(res) ? res : (res?.results ?? []));

@Injectable({
  providedIn: 'root'
})
export class WeddingCardService {
  private apiUrl = `${API_BASE}/api/events/wedding-cards/`;
  private venuesUrl = `${API_BASE}/api/events/venues/`;

  constructor(private http: HttpClient) {}

  getVenues(): Observable<Venue[]> {
    return this.http.get<any>(this.venuesUrl).pipe(map(res => unwrap<Venue>(res)));
  }

  getMyCards(): Observable<WeddingCard[]> {
    return this.http.get<any>(this.apiUrl).pipe(map(res => unwrap<WeddingCard>(res)));
  }

  getCardById(id: string): Observable<WeddingCard> {
    return this.http.get<WeddingCard>(`${this.apiUrl}${id}/`);
  }

  createCard(card: WeddingCard): Observable<WeddingCard> {
    const formData = new FormData();
    Object.keys(card).forEach(key => {
      const value = (card as any)[key];
      if (value !== null && value !== undefined) {
        if (key === 'cover_image' && value instanceof File) {
          formData.append(key, value, value.name);
        } else {
          formData.append(key, value);
        }
      }
    });
    return this.http.post<WeddingCard>(this.apiUrl, formData);
  }

  updateCard(id: string, card: Partial<WeddingCard>): Observable<WeddingCard> {
    return this.http.patch<WeddingCard>(`${this.apiUrl}${id}/`, card);
  }

  deleteCard(id: string): Observable<any> {
    return this.http.delete(`${this.apiUrl}${id}/`);
  }

  submitRSVP(id: string, rsvpData: any): Observable<any> {
    return this.http.post(`${this.apiUrl}${id}/rsvp/`, rsvpData);
  }

  addGuest(id: string, guestName: string, side: string): Observable<any> {
    return this.http.post(`${this.apiUrl}${id}/add_guest/`, { guest_name: guestName, side });
  }

  remindPending(id: string): Observable<any> {
    return this.http.post(`${this.apiUrl}${id}/remind_pending/`, {});
  }

  checkinGuest(id: string, checkInCode: string): Observable<any> {
    return this.http.post(`${this.apiUrl}${id}/checkin/`, { check_in_code: checkInCode });
  }
}
