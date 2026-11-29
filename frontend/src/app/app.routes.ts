import { Routes } from '@angular/router';
import { authGuard, roleGuard } from './guards/auth.guard';

export const routes: Routes = [
  {
    path: '',
    title: 'Discover Wedding Vendors — Eternally Yours',
    loadComponent: () => import('./components/event-list/event-list').then(m => m.EventListComponent)
  },
  {
    path: 'login',
    title: 'Sign In — Eternally Yours',
    loadComponent: () => import('./components/login/login').then(m => m.LoginComponent)
  },
  {
    path: 'register',
    title: 'Create Account — Eternally Yours',
    loadComponent: () => import('./components/register/register').then(m => m.RegisterComponent)
  },
  {
    path: 'event/:id',
    title: 'Vendor Details — Eternally Yours',
    loadComponent: () => import('./components/event-detail/event-detail').then(m => m.EventDetailComponent)
  },
  {
    path: 'saved',
    title: 'Saved Vendors — Eternally Yours',
    loadComponent: () => import('./components/saved-vendors/saved-vendors').then(m => m.SavedVendorsComponent)
  },
  {
    path: 'inspiration',
    title: 'Inspiration Gallery — Eternally Yours',
    loadComponent: () => import('./components/inspiration-gallery/inspiration-gallery').then(m => m.InspirationGalleryComponent)
  },
  {
    path: 'ai-assistant',
    title: 'AI Planning Agent — Eternally Yours',
    loadComponent: () => import('./components/ai-assistant/ai-assistant').then(m => m.AiAssistantComponent)
  },
  {
    path: 'pilgrimage',
    title: 'Pilgrimage Tours — Eternally Yours',
    loadComponent: () => import('./components/pilgrimage/pilgrimage').then(m => m.PilgrimageComponent)
  },
  {
    path: 'wedding-card/generate',
    title: 'Wedding Card Studio — Eternally Yours',
    canActivate: [authGuard],
    loadComponent: () => import('./components/wedding-card-generator/wedding-card-generator.component').then(m => m.WeddingCardGeneratorComponent)
  },
  {
    path: 'wedding-card/:id',
    title: 'Wedding Invitation & RSVP — Eternally Yours',
    loadComponent: () => import('./components/wedding-card-view/wedding-card-view.component').then(m => m.WeddingCardViewComponent)
  },

  // Couple (USER) routes
  {
    path: 'planning',
    title: 'Wedding Planning — Eternally Yours',
    canActivate: [roleGuard(['USER', 'ADMIN'])],
    loadComponent: () => import('./components/planning-dashboard/planning-dashboard').then(m => m.PlanningDashboardComponent)
  },
  {
    path: 'budget',
    title: 'Wedding Budget & Payments — Eternally Yours',
    canActivate: [roleGuard(['USER', 'ADMIN'])],
    loadComponent: () => import('./components/budget/budget').then(m => m.BudgetComponent)
  },
  {
    path: 'seating',
    title: 'Seating Planner — Eternally Yours',
    canActivate: [roleGuard(['USER', 'ADMIN'])],
    loadComponent: () => import('./components/seating/seating').then(m => m.SeatingComponent)
  },
  {
    path: 'mood-boards',
    title: 'Mood Boards — Eternally Yours',
    canActivate: [roleGuard(['USER', 'ADMIN'])],
    loadComponent: () => import('./components/mood-boards/mood-boards').then(m => m.MoodBoardsComponent)
  },

  // Shared authenticated routes
  {
    path: 'profile',
    title: 'Profile & Security — Eternally Yours',
    canActivate: [authGuard],
    loadComponent: () => import('./components/user-profile/user-profile').then(m => m.UserProfileComponent)
  },
  {
    path: 'messages',
    title: 'Messages — Eternally Yours',
    canActivate: [authGuard],
    loadComponent: () => import('./components/messages-inbox/messages-inbox').then(m => m.MessagesInboxComponent)
  },
  {
    path: 'support',
    title: 'Support — Eternally Yours',
    canActivate: [authGuard],
    loadComponent: () => import('./components/support-chat/support-chat').then(m => m.SupportChatComponent)
  },

  // Vendor (CLIENT) routes
  {
    path: 'client-dashboard',
    title: 'Vendor Workspace — Eternally Yours',
    canActivate: [roleGuard(['CLIENT', 'ADMIN'])],
    loadComponent: () => import('./components/client-dashboard/client-dashboard').then(m => m.ClientDashboardComponent)
  },
  {
    path: 'vendor/new',
    title: 'Add Listing or Venue — Eternally Yours',
    canActivate: [roleGuard(['CLIENT', 'ADMIN'])],
    loadComponent: () => import('./components/vendor-listing-form/vendor-listing-form').then(m => m.VendorListingFormComponent)
  },
  {
    path: 'enquiry-analytics',
    title: 'Vendor Enquiries — Eternally Yours',
    canActivate: [roleGuard(['CLIENT', 'ADMIN'])],
    loadComponent: () => import('./components/enquiry-analytics/enquiry-analytics').then(m => m.EnquiryAnalyticsComponent)
  },
  {
    path: 'vendor/availability',
    title: 'Availability Calendar — Eternally Yours',
    canActivate: [roleGuard(['CLIENT', 'ADMIN'])],
    loadComponent: () => import('./components/vendor-availability/vendor-availability').then(m => m.VendorAvailabilityComponent)
  },
  {
    path: 'client-analytics',
    title: 'Vendor Analytics & Bookings — Eternally Yours',
    canActivate: [roleGuard(['CLIENT', 'ADMIN'])],
    loadComponent: () => import('./components/client-analytics/client-analytics').then(m => m.ClientAnalyticsComponent)
  },
  {
    path: 'vendor/payouts',
    title: 'Vendor Payouts — Eternally Yours',
    canActivate: [roleGuard(['CLIENT', 'ADMIN'])],
    loadComponent: () => import('./components/vendor-payouts/vendor-payouts').then(m => m.VendorPayoutsComponent)
  },

  // Admin (ADMIN) routes
  {
    path: 'admin-dashboard',
    title: 'Admin Overview — Eternally Yours',
    canActivate: [roleGuard(['ADMIN'])],
    loadComponent: () => import('./components/admin-dashboard/admin-dashboard').then(m => m.AdminDashboardComponent)
  },
  {
    path: 'admin/users',
    title: 'Admin Users — Eternally Yours',
    canActivate: [roleGuard(['ADMIN'])],
    loadComponent: () => import('./components/admin-users/admin-users').then(m => m.AdminUsersComponent)
  },
  {
    path: 'admin/subscriptions',
    title: 'Admin Subscriptions — Eternally Yours',
    canActivate: [roleGuard(['ADMIN'])],
    loadComponent: () => import('./components/admin-subscriptions/admin-subscriptions').then(m => m.AdminSubscriptionsComponent)
  },
  {
    path: 'admin/finance',
    title: 'Admin Finance — Eternally Yours',
    canActivate: [roleGuard(['ADMIN'])],
    loadComponent: () => import('./components/admin-finance/admin-finance').then(m => m.AdminFinanceComponent)
  },
  {
    path: 'admin/moderation',
    title: 'Admin Verification & Audit — Eternally Yours',
    canActivate: [roleGuard(['ADMIN'])],
    loadComponent: () => import('./components/admin-moderation/admin-moderation').then(m => m.AdminModerationComponent)
  },

  { path: '**', redirectTo: '' }
];
