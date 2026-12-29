import { inject } from '@angular/core';
import { CanActivateFn, Router } from '@angular/router';
import { RolUsuario } from '../models/reserva.models';
import { AuthService } from '../services/auth.service';

export const roleGuard: CanActivateFn = (route, state) => {
  const auth = inject(AuthService);
  const router = inject(Router);

  if (!auth.estaAutenticado()) {
    return router.createUrlTree(['/login'], {
      queryParams: { returnUrl: state.url },
    });
  }

  const roles = (route.data?.['roles'] as RolUsuario[]) || [];
  if (roles.length === 0 || auth.tieneRol(roles)) {
    return true;
  }

  return router.createUrlTree([auth.obtenerRutaPorDefecto(auth.rolActual())]);
};
