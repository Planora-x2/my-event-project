import { Component, OnInit } from '@angular/core';
import { RouterModule, Router } from '@angular/router';
import { CommonModule } from '@angular/common';
import { Observable } from 'rxjs';
import { AuthService } from '../../services/auth/auth';

@Component({
  selector: 'app-navbar',
  standalone: true,
  imports: [RouterModule, CommonModule],
  templateUrl: './navbar.html',
  styleUrl: './navbar.css',
})
export class NavbarComponent implements OnInit {
  currentUser$: Observable<any>;
  currency$: Observable<'$' | '₹'>;
  notifications: any[] = [];
  unreadCount = 0;
  isNotificationsOpen = false;
  roleLabels: Record<string, string> = {
    USER: 'Couple',
    CLIENT: 'Vendor',
    ADMIN: 'Admin'
  };

  themes = [
    { name: 'rose', color: '#7B5C8E' },
    { name: 'ocean', color: '#2F5A8F' },
    { name: 'emerald', color: '#2E7D5B' },
    { name: 'ruby', color: '#A63A50' },
  ];

  constructor(public authService: AuthService, private router: Router) {
    this.currentUser$ = this.authService.currentUser$;
    this.currency$ = this.authService.currency$;
  }

  ngOnInit() {
    this.currentUser$.subscribe(user => {
      if (user) {
        this.fetchNotifications();
      } else {
        this.notifications = [];
        this.unreadCount = 0;
      }
    });
  }

  fetchNotifications() {
    this.authService.getNotifications().subscribe({
      next: (data) => {
        this.notifications = data;
        this.unreadCount = data.filter(n => !n.is_read).length;
      },
      error: () => {}
    });
  }

  setTheme(themeName: string, user: any) {
    if (user) {
      this.authService.updateThemePreferences(
        themeName,
        !!user.is_dark_mode,
        user.theme_font || 'classic',
        user.theme_look || 'elegant',
        user.background_effect || 'none'
      ).subscribe();
    } else {
      this.authService.applyThemeToDocument(themeName, document.documentElement.dataset['mode'] === 'dark');
    }
  }

  toggleMode(user: any) {
    if (user) {
      this.authService.updateThemePreferences(
        user.theme_color || 'rose',
        !user.is_dark_mode,
        user.theme_font || 'classic',
        user.theme_look || 'elegant',
        user.background_effect || 'none'
      ).subscribe();
    } else {
      const nextDark = document.documentElement.dataset['mode'] !== 'dark';
      this.authService.applyThemeToDocument(document.documentElement.dataset['theme'] || 'rose', nextDark);
    }
  }

  toggleNotifications() {
    this.isNotificationsOpen = !this.isNotificationsOpen;
    if (this.isNotificationsOpen) {
      this.fetchNotifications();
    }
  }

  markAsRead(notif: any) {
    if (!notif.is_read) {
      this.authService.markNotificationAsRead(notif.id).subscribe(() => {
        notif.is_read = true;
        this.unreadCount = Math.max(0, this.unreadCount - 1);
      });
    }
    if (notif.link) {
      this.router.navigateByUrl(notif.link);
      this.isNotificationsOpen = false;
    }
  }

  clearAll() {
    this.authService.clearAllNotifications().subscribe(() => {
      this.notifications = [];
      this.unreadCount = 0;
      this.isNotificationsOpen = false;
    });
  }

  logout() {
    this.authService.logout().subscribe({
      next: () => this.router.navigate(['/login']),
      error: () => this.router.navigate(['/login'])
    });
  }
}
