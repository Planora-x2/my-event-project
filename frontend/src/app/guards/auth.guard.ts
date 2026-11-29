import { inject } from '@angular/core';
import { CanActivateFn, Router } from '@angular/router';
import { map } from 'rxjs/operators';
import { AuthService } from '../services/auth/auth';

export const authGuard: CanActivateFn = () => {
  const auth = inject(AuthService);
  const router = inject(Router);
  return auth.ensureUserLoaded().pipe(
    map((user) => (user ? true : router.createUrlTree(['/login'])))
  );
};

export const roleGuard = (allowedRoles: string[]): CanActivateFn => {
  return () => {
    const auth = inject(AuthService);
    const router = inject(Router);
    return auth.ensureUserLoaded().pipe(
      map((user) => {
        if (!user) return router.createUrlTree(['/login']);
        if (allowedRoles.includes(user.role)) return true;
        return router.createUrlTree([auth.getHomeRoute(user.role)]);
      })
    );
  };
};
