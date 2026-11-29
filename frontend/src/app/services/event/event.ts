import { Injectable } from '@angular/core';
import { HttpClient, HttpParams } from '@angular/common/http';
import { Observable } from 'rxjs';
import { map } from 'rxjs/operators';
import { API_BASE } from '../../constants';

const unwrap = <T>(res: any): T[] => (Array.isArray(res) ? res : (res?.results ?? []));

@Injectable({
  providedIn: 'root'
})
export class EventService {
  private apiUrl = `${API_BASE}/api/events`;

  constructor(private http: HttpClient) {}

  getEvents(
    location?: string,
    clientId?: string,
    category?: string,
    lat?: number,
    lng?: number,
    radiusKm?: number,
    maxPrice?: number,
    search?: string
  ): Observable<any[]> {
    let params = new HttpParams();
    if (location) params = params.set('location', location);
    if (search) params = params.set('q', search);
    if (clientId) params = params.set('client', clientId);
    if (category && category !== 'ALL') params = params.set('category', category);
    if (maxPrice) params = params.set('max_price', String(maxPrice));
    if (lat !== undefined && lng !== undefined && radiusKm) {
      params = params.set('lat', String(lat)).set('lng', String(lng)).set('radius_km', String(radiusKm));
    }
    return this.http.get<any>(`${this.apiUrl}/events/`, { params }).pipe(map(res => unwrap<any>(res)));
  }

  getEventById(id: string | number): Observable<any> {
    return this.http.get<any>(`${this.apiUrl}/events/${id}/`);
  }

  addEvent(formData: FormData): Observable<any> {
    return this.http.post<any>(`${this.apiUrl}/events/`, formData);
  }

  updateEvent(id: number, formData: FormData): Observable<any> {
    return this.http.patch<any>(`${this.apiUrl}/events/${id}/`, formData);
  }

  deleteEvent(id: number): Observable<any> {
    return this.http.delete<any>(`${this.apiUrl}/events/${id}/`);
  }

  toggleVerifyEvent(id: number): Observable<any> {
    return this.http.post<any>(`${this.apiUrl}/events/${id}/toggle_verify/`, {});
  }

  toggleFlagEvent(id: number): Observable<any> {
    return this.http.post<any>(`${this.apiUrl}/events/${id}/toggle_flag/`, {});
  }

  getVenues(): Observable<any[]> {
    return this.http.get<any>(`${this.apiUrl}/venues/`).pipe(map(res => unwrap<any>(res)));
  }

  addVenue(payload: any): Observable<any> {
    return this.http.post<any>(`${this.apiUrl}/venues/`, payload);
  }

  updateVenue(id: number, payload: any): Observable<any> {
    return this.http.patch<any>(`${this.apiUrl}/venues/${id}/`, payload);
  }

  deleteVenue(id: number): Observable<any> {
    return this.http.delete<any>(`${this.apiUrl}/venues/${id}/`);
  }

  getClientBookings(): Observable<any[]> {
    return this.http.get<any>(`${this.apiUrl}/bookings/`).pipe(map(res => unwrap<any>(res)));
  }

  bookEvent(eventId: number, tickets: number): Observable<any> {
    return this.http.post<any>(`${this.apiUrl}/bookings/`, { event: eventId, tickets });
  }

  uploadGalleryImage(eventId: number, formData: FormData): Observable<any> {
    return this.http.post<any>(`${this.apiUrl}/events/${eventId}/upload_gallery_image/`, formData);
  }

  rateEvent(eventId: number, stars: number): Observable<any> {
    return this.http.post<any>(`${this.apiUrl}/events/${eventId}/rate/`, { stars });
  }

  trackEnquiry(eventId: number, name?: string, mobileNumber?: string, eventDate?: string, packageTier?: string): Observable<any> {
    return this.http.post<any>(`${this.apiUrl}/events/${eventId}/track_enquiry/`, {
      name,
      mobile_number: mobileNumber,
      event_date: eventDate || null,
      package_tier: packageTier || 'Silver'
    });
  }

  getEnquiries(clientId?: string, eventId?: string): Observable<any[]> {
    let params = new HttpParams();
    if (clientId) params = params.set('client', clientId);
    if (eventId) params = params.set('event', eventId);
    return this.http.get<any>(`${this.apiUrl}/enquiries/`, { params }).pipe(map(res => unwrap<any>(res)));
  }

  acceptEnquiry(enquiryId: number): Observable<any> {
    return this.http.post<any>(`${this.apiUrl}/enquiries/${enquiryId}/accept/`, {});
  }

  sendQuote(enquiryId: number, payload?: any): Observable<any> {
    return this.http.post<any>(`${this.apiUrl}/enquiries/${enquiryId}/send_quote/`, payload || {});
  }

  getQuotationPdfUrl(enquiryId: number): string {
    return `${this.apiUrl}/enquiries/${enquiryId}/quotation_pdf/`;
  }

  createPaymentOrder(enquiryId: number, kind: 'DEPOSIT' | 'BALANCE', currency: string): Observable<any> {
    return this.http.post<any>(`${this.apiUrl}/enquiries/${enquiryId}/create_payment_order/`, { kind, currency });
  }

  getDisputes(): Observable<any[]> {
    return this.http.get<any>(`${this.apiUrl}/disputes/`).pipe(map(res => unwrap<any>(res)));
  }

  createDispute(enquiryId: number, reason: string): Observable<any> {
    return this.http.post<any>(`${this.apiUrl}/disputes/`, { enquiry: enquiryId, reason });
  }

  resolveDispute(id: number, status: string, resolutionNotes: string): Observable<any> {
    return this.http.post<any>(`${this.apiUrl}/disputes/${id}/resolve/`, { status, resolution_notes: resolutionNotes });
  }

  payDeposit(enquiryId: number, payload: { method: string; card_number?: string }): Observable<any> {
    return this.http.post<any>(`${this.apiUrl}/enquiries/${enquiryId}/pay_deposit/`, payload);
  }

  payBalance(enquiryId: number, payload: { method: string; card_number?: string }): Observable<any> {
    return this.http.post<any>(`${this.apiUrl}/enquiries/${enquiryId}/pay_balance/`, payload);
  }

  completeEnquiry(enquiryId: number): Observable<any> {
    return this.http.post<any>(`${this.apiUrl}/enquiries/${enquiryId}/complete/`, {});
  }

  requestReschedule(enquiryId: number, rescheduleDate: string): Observable<any> {
    return this.http.post<any>(`${this.apiUrl}/enquiries/${enquiryId}/request_reschedule/`, { reschedule_date: rescheduleDate });
  }

  respondReschedule(enquiryId: number, decision: 'approve' | 'decline'): Observable<any> {
    return this.http.post<any>(`${this.apiUrl}/enquiries/${enquiryId}/respond_reschedule/`, { decision });
  }

  cancelEnquiryBooking(enquiryId: number, reason: string): Observable<any> {
    return this.http.post<any>(`${this.apiUrl}/enquiries/${enquiryId}/cancel_booking/`, { reason });
  }

  reenquire(enquiryId: number): Observable<any> {
    return this.http.post<any>(`${this.apiUrl}/enquiries/${enquiryId}/reenquire/`, {});
  }

  getAvailability(clientId?: string, eventId?: string): Observable<any[]> {
    let params = new HttpParams();
    if (clientId) params = params.set('client', clientId);
    if (eventId) params = params.set('event', eventId);
    return this.http.get<any>(`${this.apiUrl}/availability/`, { params }).pipe(map(res => unwrap<any>(res)));
  }

  toggleAvailabilityDate(date: string): Observable<any> {
    return this.http.post<any>(`${this.apiUrl}/availability/toggle_date/`, { date });
  }

  getPayments(): Observable<any[]> {
    return this.http.get<any>(`${this.apiUrl}/payments/`).pipe(map(res => unwrap<any>(res)));
  }

  getPaymentsSummary(): Observable<any> {
    return this.http.get<any>(`${this.apiUrl}/payments/summary/`);
  }

  issueRefund(paymentId: number, amount: number, reason: string): Observable<any> {
    return this.http.post<any>(`${this.apiUrl}/payments/${paymentId}/issue_refund/`, { amount, reason });
  }

  getPayoutSummary(): Observable<any> {
    return this.http.get<any>(`${this.apiUrl}/payouts/summary/`);
  }

  getPayouts(): Observable<any[]> {
    return this.http.get<any>(`${this.apiUrl}/payouts/`).pipe(map(res => unwrap<any>(res)));
  }

  requestPayout(): Observable<any> {
    return this.http.post<any>(`${this.apiUrl}/payouts/`, {});
  }

  markPayoutPaid(id: number): Observable<any> {
    return this.http.post<any>(`${this.apiUrl}/payouts/${id}/mark_paid/`, {});
  }

  holdPayout(id: number): Observable<any> {
    return this.http.post<any>(`${this.apiUrl}/payouts/${id}/hold/`, {});
  }

  getInvoices(): Observable<any[]> {
    return this.http.get<any>(`${this.apiUrl}/invoices/`).pipe(map(res => unwrap<any>(res)));
  }

  saveInvoice(payload: any): Observable<any> {
    return this.http.post<any>(`${this.apiUrl}/invoices/`, payload);
  }
}
