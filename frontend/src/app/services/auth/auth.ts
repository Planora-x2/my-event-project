import { Injectable } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { BehaviorSubject, Observable, of } from 'rxjs';
import { tap, catchError, switchMap, shareReplay, map } from 'rxjs/operators';
import { API_BASE } from '../../constants';

const unwrap = <T>(res: any): T[] => (Array.isArray(res) ? res : (res?.results ?? []));

@Injectable({
  providedIn: 'root'
})
export class AuthService {
  private apiUrl = `${API_BASE}/api/auth`;
  private currentUserSubject = new BehaviorSubject<any>(null);
  public currentUser$ = this.currentUserSubject.asObservable();

  private currencySubject = new BehaviorSubject<'$' | '₹'>('$');
  public currency$ = this.currencySubject.asObservable();

  private initialCheck$: Observable<any> | null = null;

  constructor(private http: HttpClient) {
    const savedCur = localStorage.getItem('ey_currency');
    if (savedCur === '₹' || savedCur === '$') {
      this.currencySubject.next(savedCur);
    }
    this.ensureUserLoaded().subscribe();
  }

  getCurrentUser(): any {
    return this.currentUserSubject.getValue();
  }

  getCurrency(): '$' | '₹' {
    return this.currencySubject.getValue();
  }

  toggleCurrency(): void {
    const next: '$' | '₹' = this.getCurrency() === '$' ? '₹' : '$';
    this.currencySubject.next(next);
    localStorage.setItem('ey_currency', next);
    if (this.getCurrentUser()) {
      this.http.patch(`${this.apiUrl}/user/`, { currency: next }).subscribe({ error: () => {} });
    }
  }

  formatMoney(amount: number | string | null | undefined): string {
    const num = Number(amount || 0);
    if (this.getCurrency() === '₹') {
      return '₹' + Math.round(num * 83).toLocaleString('en-IN');
    }
    return '$' + Math.round(num).toLocaleString('en-US');
  }

  getHomeRoute(role?: string): string {
    if (role === 'CLIENT') return '/client-dashboard';
    if (role === 'ADMIN') return '/admin-dashboard';
    return '/';
  }

  ensureUserLoaded(): Observable<any> {
    if (this.currentUserSubject.getValue()) {
      return of(this.currentUserSubject.getValue());
    }
    if (!localStorage.getItem('is_logged_in')) {
      return of(null);
    }
    if (!this.initialCheck$) {
      this.initialCheck$ = this.getUserProfile().pipe(
        catchError(() => {
          localStorage.removeItem('is_logged_in');
          this.currentUserSubject.next(null);
          return of(null);
        }),
        shareReplay(1)
      );
    }
    return this.initialCheck$;
  }

  login(credentials: any): Observable<any> {
    return this.http.post(`${this.apiUrl}/login/`, credentials).pipe(
      tap(() => {
        localStorage.setItem('is_logged_in', 'true');
        this.initialCheck$ = null;
      }),
      switchMap(() => this.getUserProfile())
    );
  }

  register(userData: any): Observable<any> {
    return this.http.post(`${this.apiUrl}/registration/`, userData).pipe(
      tap(() => {
        localStorage.setItem('is_logged_in', 'true');
        this.initialCheck$ = null;
      }),
      switchMap(() => this.getUserProfile())
    );
  }

  logout(): Observable<any> {
    localStorage.removeItem('is_logged_in');
    this.initialCheck$ = null;
    this.currentUserSubject.next(null);
    return this.http.post(`${this.apiUrl}/logout/`, {});
  }

  getUserProfile(): Observable<any> {
    return this.http.get(`${this.apiUrl}/user/`).pipe(
      tap((user: any) => {
        this.currentUserSubject.next(user);
        if (user.currency === '₹' || user.currency === '$') {
          this.currencySubject.next(user.currency);
        }
        if (user.theme_color) {
          this.applyThemeToDocument(
            user.theme_color,
            user.is_dark_mode,
            user.theme_font,
            user.theme_look,
            user.background_effect
          );
        }
      }),
      catchError(err => {
        this.currentUserSubject.next(null);
        throw err;
      })
    );
  }

  updateUserPreferences(payload: any): Observable<any> {
    return this.http.patch(`${this.apiUrl}/user/`, payload).pipe(
      tap((user: any) => this.currentUserSubject.next(user))
    );
  }

  updateProfilePicture(file: File): Observable<any> {
    const formData = new FormData();
    formData.append('profile_picture', file);
    return this.http.patch(`${this.apiUrl}/user/`, formData).pipe(
      tap(user => this.currentUserSubject.next(user))
    );
  }

  updateThemePreferences(themeColor: string, isDarkMode: boolean, themeFont: string, themeLook: string, backgroundEffect: string): Observable<any> {
    const payload = {
      theme_color: themeColor,
      is_dark_mode: isDarkMode,
      theme_font: themeFont,
      theme_look: themeLook,
      background_effect: backgroundEffect
    };
    this.applyThemeToDocument(themeColor, isDarkMode, themeFont, themeLook, backgroundEffect);
    return this.http.patch(`${this.apiUrl}/user/`, payload).pipe(
      tap(user => this.currentUserSubject.next(user))
    );
  }

  applyThemeToDocument(themeColor: string, isDarkMode: boolean, themeFont?: string, themeLook?: string, backgroundEffect?: string) {
    const root = document.documentElement;
    root.dataset['theme'] = themeColor || 'rose';
    root.dataset['mode'] = isDarkMode ? 'dark' : 'light';
    document.body.setAttribute('data-theme', themeColor || 'rose');
    document.body.setAttribute('data-font', themeFont || 'classic');
    document.body.setAttribute('data-look', themeLook || 'elegant');
    document.body.setAttribute('data-effect', backgroundEffect || 'none');
    if (isDarkMode) {
      document.body.setAttribute('data-theme-mode', 'dark');
      document.body.classList.add('dark-mode');
    } else {
      document.body.removeAttribute('data-theme-mode');
      document.body.classList.remove('dark-mode');
    }
  }

  // --- Subscriptions ---
  getSubscriptions(): Observable<any[]> {
    return this.http.get<any>(`${API_BASE}/api/users/subscriptions/`).pipe(map(res => unwrap<any>(res)));
  }

  requestSubscription(period: string): Observable<any> {
    return this.http.post(`${API_BASE}/api/users/subscriptions/`, { period });
  }

  updateSubscriptionStatus(id: number, status: string): Observable<any> {
    return this.http.patch(`${API_BASE}/api/users/subscriptions/${id}/`, { status });
  }

  requestPasswordReset(email: string): Observable<any> {
    return this.http.post(`${this.apiUrl}/password/reset/`, { email });
  }

  confirmPasswordReset(payload: { uid: string; token: string; new_password1: string; new_password2: string }): Observable<any> {
    return this.http.post(`${this.apiUrl}/password/reset/confirm/`, payload);
  }

  verifyContact(action: 'send_otp' | 'confirm_otp', channel: 'email' | 'mobile', extra: any = {}): Observable<any> {
    return this.http.post(`${API_BASE}/api/users/verify-contact/`, { action, channel, ...extra }).pipe(
      tap((res: any) => {
        if (action === 'confirm_otp' && res?.username) {
          this.currentUserSubject.next(res);
        }
      })
    );
  }

  mfaAction(action: 'setup' | 'enable' | 'disable', code: string = ''): Observable<any> {
    return this.http.post(`${API_BASE}/api/users/mfa/`, { action, code }).pipe(
      tap((res: any) => {
        const u = this.getCurrentUser();
        if (u && typeof res?.mfa_enabled === 'boolean') {
          this.currentUserSubject.next({ ...u, mfa_enabled: res.mfa_enabled });
        }
      })
    );
  }

  exportPrivacyData(): Observable<any> {
    return this.http.get(`${API_BASE}/api/users/privacy/`);
  }

  revokeAllSessions(): Observable<any> {
    return this.http.post(`${API_BASE}/api/users/privacy/`, { action: 'revoke_sessions' }).pipe(
      tap(() => {
        localStorage.removeItem('is_logged_in');
        this.currentUserSubject.next(null);
      })
    );
  }

  deleteAccount(confirmUsername: string): Observable<any> {
    return this.http.delete(`${API_BASE}/api/users/privacy/`, { body: { confirm_username: confirmUsername } }).pipe(
      tap(() => {
        localStorage.removeItem('is_logged_in');
        this.currentUserSubject.next(null);
      })
    );
  }

  renewSubscription(id: number, period: string): Observable<any> {
    return this.http.post(`${API_BASE}/api/users/subscriptions/${id}/renew/`, { period });
  }

  // --- Verifications ---
  getVerifications(): Observable<any[]> {
    return this.http.get<any>(`${API_BASE}/api/users/verifications/`).pipe(map(res => unwrap<any>(res)));
  }

  submitVerification(formData: FormData): Observable<any> {
    return this.http.post(`${API_BASE}/api/users/verifications/`, formData);
  }

  approveVerification(id: number): Observable<any> {
    return this.http.post(`${API_BASE}/api/users/verifications/${id}/approve/`, {});
  }

  rejectVerification(id: number, reason: string): Observable<any> {
    return this.http.post(`${API_BASE}/api/users/verifications/${id}/reject/`, { reason });
  }

  // --- Bank Accounts ---
  getBankAccounts(): Observable<any[]> {
    return this.http.get<any>(`${API_BASE}/api/users/bank-accounts/`).pipe(map(res => unwrap<any>(res)));
  }

  saveBankAccount(payload: { account_holder: string; account_number: string; ifsc_code: string }): Observable<any> {
    return this.http.post(`${API_BASE}/api/users/bank-accounts/`, payload);
  }

  // --- Admin Users, Overview & Audit ---
  getAdminOverview(): Observable<any> {
    return this.http.get<any>(`${API_BASE}/api/admin/overview/`);
  }

  getAdminUsers(search?: string, role?: string): Observable<any[]> {
    const params: any = {};
    if (search) params.search = search;
    if (role && role !== 'ALL') params.role = role;
    return this.http.get<any>(`${API_BASE}/api/admin/users/`, { params }).pipe(map(res => unwrap<any>(res)));
  }

  deleteAdminUser(id: number): Observable<any> {
    return this.http.delete(`${API_BASE}/api/admin/users/${id}/`);
  }

  getAuditLogs(): Observable<any[]> {
    return this.http.get<any>(`${API_BASE}/api/admin/audit-logs/`).pipe(map(res => unwrap<any>(res)));
  }

  // --- Notifications ---
  getNotifications(): Observable<any[]> {
    return this.http.get<any>(`${API_BASE}/api/interactions/notifications/`).pipe(map(res => unwrap<any>(res)));
  }

  markNotificationAsRead(id: number): Observable<any> {
    return this.http.patch(`${API_BASE}/api/interactions/notifications/${id}/`, { is_read: true });
  }

  clearAllNotifications(): Observable<any> {
    return this.http.post(`${API_BASE}/api/interactions/notifications/clear_all/`, {});
  }
}
