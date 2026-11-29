import { Injectable } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';
import { API_BASE } from '../../constants';

@Injectable({ providedIn: 'root' })
export class PaymentService {
  private v1 = `${API_BASE}/api/v1`;

  constructor(private http: HttpClient) {}

  // Couple APIs
  getBookingPaymentSummary(enquiryId: number): Observable<any> {
    return this.http.get(`${this.v1}/bookings/${enquiryId}/payment-summary/`);
  }

  acceptQuoteTerms(enquiryId: number): Observable<any> {
    return this.http.post(`${this.v1}/bookings/${enquiryId}/accept-quote/`, {});
  }

  checkoutMilestone(milestoneId: number, idempotencyKey?: string): Observable<any> {
    return this.http.post(`${this.v1}/milestones/${milestoneId}/checkout/`, { idempotency_key: idempotencyKey });
  }

  requestBookingRefund(enquiryId: number, reason: string, amountPaise?: number): Observable<any> {
    return this.http.post(`${this.v1}/bookings/${enquiryId}/refund-requests/`, { reason, amount_paise: amountPaise });
  }

  getPaymentReceipt(paymentTxId: number): Observable<any> {
    return this.http.get(`${this.v1}/payments/${paymentTxId}/receipt/`);
  }

  // Vendor APIs
  getVendorAccount(): Observable<any> {
    return this.http.get(`${this.v1}/vendor/payment-account/`);
  }

  submitVendorOnboarding(payload: any): Observable<any> {
    return this.http.post(`${this.v1}/vendor/payment-onboarding/`, payload);
  }

  getVendorCommissionSummary(): Observable<any> {
    return this.http.get(`${this.v1}/vendor/commission-summary/`);
  }

  getVendorSettlements(): Observable<any[]> {
    return this.http.get<any[]>(`${this.v1}/vendor/settlements/`);
  }

  getVendorRefunds(): Observable<any[]> {
    return this.http.get<any[]>(`${this.v1}/vendor/refunds/`);
  }

  // Admin Ops APIs
  getAdminPaymentsMonitor(): Observable<any> {
    return this.http.get(`${this.v1}/admin/payments/`);
  }

  approveVendorOnboarding(vendorId: number, onboardingStatus: string): Observable<any> {
    return this.http.post(`${this.v1}/admin/vendors/${vendorId}/approve-onboarding/`, { onboarding_status: onboardingStatus });
  }

  approveRefund(refundId: number): Observable<any> {
    return this.http.post(`${this.v1}/admin/refunds/${refundId}/approve/`, {});
  }

  getReconciliations(): Observable<any[]> {
    return this.http.get<any[]>(`${this.v1}/admin/reconciliation/`);
  }

  runReconciliation(provider = 'RAZORPAY_ROUTE'): Observable<any> {
    return this.http.post(`${this.v1}/admin/reconciliation/`, { provider });
  }

  getLedgerTransactions(): Observable<any[]> {
    return this.http.get<any[]>(`${this.v1}/admin/ledger/`);
  }
}
