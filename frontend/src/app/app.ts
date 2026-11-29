import { Component, OnInit, inject } from '@angular/core';
import { CommonModule } from '@angular/common';
import { RouterOutlet, Router, NavigationEnd, RouterModule } from '@angular/router';
import { NavbarComponent } from './components/navbar/navbar';
import { ToastComponent } from './components/toast/toast';
import { AuthService } from './services/auth/auth';
import { EventService } from './services/event/event';
import { filter } from 'rxjs/operators';

interface NavItem {
  route: string;
  label: string;
  badgeKey?: 'venq' | 'subs' | 'fin';
}

@Component({
  selector: 'app-root',
  standalone: true,
  imports: [CommonModule, RouterOutlet, RouterModule, NavbarComponent, ToastComponent],
  templateUrl: './app.html',
  styleUrl: './app.css'
})
export class App implements OnInit {
  private router = inject(Router);
  public authService = inject(AuthService);
  private eventService = inject(EventService);

  isAuthRoute = false;
  isPilgrimRoute = false;
  currentUser: any = null;
  badges: Record<string, number> = { venq: 0, subs: 0, fin: 0 };

  navByRole: Record<string, NavItem[]> = {
    USER: [
      { route: '/', label: 'Discover' },
      { route: '/saved', label: 'Saved' },
      { route: '/planning', label: 'Planning' },
      { route: '/budget', label: 'Budget' },
      { route: '/wedding-card/generate', label: 'Guests & card' },
      { route: '/seating', label: 'Seating' },
      { route: '/mood-boards', label: 'Mood boards' },
      { route: '/messages', label: 'Messages' },
      { route: '/ai-assistant', label: 'Assistant' },
    ],
    CLIENT: [
      { route: '/client-dashboard', label: 'Workspace' },
      { route: '/vendor/new', label: 'Add listing or venue' },
      { route: '/enquiry-analytics', label: 'Enquiries', badgeKey: 'venq' },
      { route: '/vendor/availability', label: 'Availability' },
      { route: '/client-analytics', label: 'Analytics & bookings' },
      { route: '/vendor/payouts', label: 'Payouts' },
      { route: '/messages', label: 'Messages' },
      { route: '/ai-assistant', label: 'AI Agent' },
    ],
    ADMIN: [
      { route: '/admin-dashboard', label: 'Overview' },
      { route: '/admin/users', label: 'Users' },
      { route: '/admin/subscriptions', label: 'Subscriptions', badgeKey: 'subs' },
      { route: '/admin/finance', label: 'Payments & payouts', badgeKey: 'fin' },
      { route: '/admin/moderation', label: 'Verification & audit' },
      { route: '/messages', label: 'Messages' },
      { route: '/ai-assistant', label: 'AI Agent' },
    ]
  };

  ngOnInit() {
    this.updateRouteFlags(this.router.url);
    this.router.events.pipe(filter(e => e instanceof NavigationEnd)).subscribe((e: any) => {
      this.updateRouteFlags(e.urlAfterRedirects || e.url);
      if (this.currentUser) {
        this.refreshBadges();
      }
    });

    this.authService.currentUser$.subscribe(user => {
      this.currentUser = user;
      if (user) {
        this.refreshBadges();
      }
    });
  }

  private updateRouteFlags(url: string) {
    this.isAuthRoute = url.startsWith('/login') || url.startsWith('/register');
    this.isPilgrimRoute = url.startsWith('/pilgrimage');
  }

  get navItems(): NavItem[] {
    if (!this.currentUser) return [];
    return this.navByRole[this.currentUser.role] || this.navByRole['USER'];
  }

  refreshBadges() {
    if (!this.currentUser) return;
    if (this.currentUser.role === 'CLIENT') {
      this.eventService.getEnquiries().subscribe({
        next: (list) => {
          this.badges['venq'] = list.filter(e => e.status === 'PENDING' && !e.is_cancelled).length;
        },
        error: () => {}
      });
    } else if (this.currentUser.role === 'ADMIN') {
      this.authService.getSubscriptions().subscribe({
        next: (list) => {
          this.badges['subs'] = list.filter(s => s.status === 'PENDING').length;
        },
        error: () => {}
      });
      this.eventService.getPayouts().subscribe({
        next: (list) => {
          this.badges['fin'] = list.filter(p => p.status === 'REQUESTED').length;
        },
        error: () => {}
      });
    }
  }
}
