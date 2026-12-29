import { HttpInterceptorFn } from '@angular/common/http';
import { inject } from '@angular/core';
import { Router } from '@angular/router';
import { catchError, throwError } from 'rxjs';
import { AuthService } from '../services/auth.service';

export const authInterceptor: HttpInterceptorFn = (req, next) => {
  const auth = inject(AuthService);
  const router = inject(Router);
  const token = auth.tokenActual();

  const authReq = token
    ? req.clone({
        setHeaders: {
          Authorization: `Token ${token}`,
        },
      })
    : req;

  return next(authReq).pipe(
    catchError((err) => {
      if (err.status === 401 && !req.url.includes('/auth/login/')) {
        auth.limpiarSesionLocal();
        router.navigate(['/login']);
      }
      return throwError(() => err);
    })
  );
};
