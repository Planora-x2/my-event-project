import { Component } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { RouterModule, Router } from '@angular/router';
import { AuthService } from '../../services/auth/auth';
import { ToastService } from '../../services/toast/toast';

@Component({
  selector: 'app-login',
  standalone: true,
  imports: [CommonModule, FormsModule, RouterModule],
  templateUrl: './login.html',
  styleUrl: './login.css'
})
export class LoginComponent {
  username = '';
  password = '';
  mfaCode = '';
  mfaRequired = false;
  errorMessage = '';
  busy = false;

  // Password reset mode
  forgotMode = false;
  resetEmail = '';
  resetStatus = '';

  demoAccounts = [
    { label: 'Couple (demo_user)', username: 'demo_user' },
    { label: 'Vendor (wedding_planner)', username: 'wedding_planner' },
    { label: 'Admin (admin)', username: 'admin' }
  ];

  constructor(private authService: AuthService, private router: Router, private toast: ToastService) {}

  fillDemo(username: string) {
    this.username = username;
    this.errorMessage = '';
    this.mfaRequired = false;
  }

  onSubmit() {
    if (!this.username.trim() || !this.password) {
      this.errorMessage = 'Enter your username and password.';
      return;
    }
    this.busy = true;
    this.errorMessage = '';
    const payload: any = { username: this.username.trim(), password: this.password };
    if (this.mfaRequired && this.mfaCode.trim()) {
      payload.mfa_code = this.mfaCode.trim();
    }

    this.authService.login(payload).subscribe({
      next: (resOrUser) => {
        this.busy = false;
        if (resOrUser?.mfa_required) {
          this.mfaRequired = true;
          return;
        }
        this.router.navigate([this.authService.getHomeRoute(resOrUser?.role)]);
      },
      error: (err) => {
        this.busy = false;
        this.errorMessage = '';
        if (err.error && typeof err.error === 'object') {
          for (const key of Object.keys(err.error)) {
            const val = err.error[key];
            this.errorMessage += Array.isArray(val) ? val.join(' ') + ' ' : String(val) + ' ';
          }
        }
        if (!this.errorMessage.trim()) {
          this.errorMessage = 'Invalid credentials. Please try again.';
        }
      }
    });
  }

  sendPasswordReset() {
    if (!this.resetEmail.trim()) {
      this.resetStatus = 'Enter your account email address.';
      return;
    }
    this.authService.requestPasswordReset(this.resetEmail.trim()).subscribe({
      next: () => {
        this.resetStatus = 'If an account matches that email, a password reset link has been sent.';
        this.toast.show('Password reset email dispatched');
      },
      error: () => {
        this.resetStatus = 'Could not process reset request.';
      }
    });
  }
}
