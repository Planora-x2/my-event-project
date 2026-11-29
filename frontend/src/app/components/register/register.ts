import { Component } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { RouterModule, Router } from '@angular/router';
import { AuthService } from '../../services/auth/auth';
import { ToastService } from '../../services/toast/toast';

@Component({
  selector: 'app-register',
  standalone: true,
  imports: [CommonModule, FormsModule, RouterModule],
  templateUrl: './register.html',
  styleUrl: './register.css'
})
export class RegisterComponent {
  username = '';
  email = '';
  password = '';
  role: 'USER' | 'CLIENT' = 'USER';
  subscriptionPeriod = '1 month';
  errorMessage = '';
  busy = false;

  constructor(
    private authService: AuthService,
    private toast: ToastService,
    private router: Router
  ) {}

  onSubmit() {
    if (!this.username.trim() || !this.email.trim() || !this.password) {
      this.errorMessage = 'Fill in every field.';
      return;
    }
    if (this.password.length < 8) {
      this.errorMessage = 'Password must be at least 8 characters.';
      return;
    }

    this.busy = true;
    this.errorMessage = '';
    const userData = {
      username: this.username.trim(),
      email: this.email.trim(),
      password1: this.password,
      password2: this.password,
      role: this.role,
      subscription_period: this.role === 'CLIENT' ? this.subscriptionPeriod : ''
    };

    this.authService.register(userData).subscribe({
      next: (user) => {
        this.busy = false;
        this.toast.show('Account created');
        this.router.navigate([this.authService.getHomeRoute(user?.role || this.role)]);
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
          this.errorMessage = 'Registration failed. Please check your details.';
        }
      }
    });
  }
}
