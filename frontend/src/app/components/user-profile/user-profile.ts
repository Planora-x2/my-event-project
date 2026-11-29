import { Component, OnInit } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { Router } from '@angular/router';
import { AuthService } from '../../services/auth/auth';
import { ToastService } from '../../services/toast/toast';
import { API_BASE } from '../../constants';

@Component({
  selector: 'app-user-profile',
  standalone: true,
  imports: [CommonModule, FormsModule],
  templateUrl: './user-profile.html',
  styleUrl: './user-profile.css'
})
export class UserProfileComponent implements OnInit {
  user: any = null;
  mobileInput = '';
  emailOtp = '';
  mobileOtp = '';
  emailOtpSent = false;
  mobileOtpSent = false;

  mfaSecret = '';
  mfaUri = '';
  mfaCode = '';

  deleteConfirm = '';

  constructor(
    private authService: AuthService,
    private toast: ToastService,
    private router: Router
  ) {}

  ngOnInit() {
    this.authService.currentUser$.subscribe(user => {
      this.user = user;
      if (user && !this.mobileInput) {
        this.mobileInput = user.mobile_number || '';
      }
    });
  }

  getProfilePicUrl(path: string): string {
    if (!path) return '';
    return path.startsWith('http') ? path : `${API_BASE}${path}`;
  }

  sendOtp(channel: 'email' | 'mobile') {
    this.authService.verifyContact('send_otp', channel, { mobile_number: this.mobileInput }).subscribe({
      next: (res) => {
        if (channel === 'email') this.emailOtpSent = true;
        else this.mobileOtpSent = true;
        this.toast.show(`OTP sent (${res.delivery})`);
      },
      error: (err) => this.toast.show(err.error?.error || 'Could not send OTP', 'warning')
    });
  }

  confirmOtp(channel: 'email' | 'mobile') {
    const code = channel === 'email' ? this.emailOtp : this.mobileOtp;
    this.authService.verifyContact('confirm_otp', channel, { code }).subscribe({
      next: () => {
        this.toast.show(`${channel} verified`);
        this.emailOtp = '';
        this.mobileOtp = '';
      },
      error: (err) => this.toast.show(err.error?.error || 'Invalid OTP', 'warning')
    });
  }

  setupMfa() {
    this.authService.mfaAction('setup').subscribe(res => {
      this.mfaSecret = res.secret;
      this.mfaUri = res.otpauth_uri;
    });
  }

  enableMfa() {
    this.authService.mfaAction('enable', this.mfaCode).subscribe({
      next: () => {
        this.mfaCode = '';
        this.mfaSecret = '';
        this.toast.show('Two-factor authentication enabled');
      },
      error: (err) => this.toast.show(err.error?.error || 'Invalid MFA code', 'warning')
    });
  }

  disableMfa() {
    this.authService.mfaAction('disable', this.mfaCode).subscribe({
      next: () => {
        this.mfaCode = '';
        this.toast.show('Two-factor authentication disabled');
      },
      error: (err) => this.toast.show(err.error?.error || 'Invalid MFA code', 'warning')
    });
  }

  toggleConsent(field: string, evt: any) {
    this.authService.updateUserPreferences({ [field]: evt.target.checked }).subscribe(() => {
      this.toast.show('Consent preferences saved');
    });
  }

  exportMyData() {
    this.authService.exportPrivacyData().subscribe(data => {
      const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `eternally-yours-data-${this.user?.username || 'user'}.json`;
      a.click();
      URL.revokeObjectURL(url);
      this.toast.show('Data export downloaded');
    });
  }

  revokeSessions() {
    this.authService.revokeAllSessions().subscribe(() => {
      this.toast.show('All sessions revoked');
      this.router.navigate(['/login']);
    });
  }

  deleteMyAccount() {
    this.authService.deleteAccount(this.deleteConfirm).subscribe({
      next: () => {
        this.toast.show('Account deleted');
        this.router.navigate(['/register']);
      },
      error: (err) => this.toast.show(err.error?.error || 'Could not delete account', 'warning')
    });
  }
}
