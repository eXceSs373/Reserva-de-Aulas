import { HttpClient } from '@angular/common/http';
import { Injectable, computed, signal } from '@angular/core';
import { Router } from '@angular/router';
import { Observable, catchError, tap, throwError } from 'rxjs';
import {
  ConfiguracionSistema,
  LoginResponse,
  RolUsuario,
  Usuario,
} from '../models/reserva.models';

export function getApiBaseUrl(): string {
  if (typeof window !== 'undefined' && window.location?.hostname) {
    return `http://${window.location.hostname}:8000`;
  }
  return 'http://127.0.0.1:8000';
}

@Injectable({
  providedIn: 'root',
})
export class AuthService {
  private readonly TOKEN_KEY = 'ists_reserva_token';
  private readonly USER_KEY = 'ists_reserva_usuario';
  private readonly CONFIG_KEY = 'ists_reserva_config';

  private usuarioSignal = signal<Usuario | null>(this.leerStorage<Usuario>(this.USER_KEY));
  private tokenSignal = signal<string | null>(this.leerStringStorage(this.TOKEN_KEY));
  private configSignal = signal<ConfiguracionSistema | null>(
    this.leerStorage<ConfiguracionSistema>(this.CONFIG_KEY)
  );

  readonly usuarioActual = this.usuarioSignal.asReadonly();
  readonly tokenActual = this.tokenSignal.asReadonly();
  readonly configuracion = this.configSignal.asReadonly();
  readonly estaAutenticado = computed(() => Boolean(this.tokenSignal() && this.usuarioSignal()));
  readonly rolActual = computed(() => this.usuarioSignal()?.rol ?? null);

  get apiUrl(): string {
    return `${getApiBaseUrl()}/api`;
  }

  constructor(
    private http: HttpClient,
    private router: Router
  ) {}

  private leerStorage<T>(key: string): T | null {
    if (typeof localStorage === 'undefined') return null;
    try {
      const raw = localStorage.getItem(key);
      return raw ? (JSON.parse(raw) as T) : null;
    } catch {
      return null;
    }
  }

  private leerStringStorage(key: string): string | null {
    if (typeof localStorage === 'undefined') return null;
    return localStorage.getItem(key);
  }

  login(email: string, password: string): Observable<LoginResponse> {
    return this.http
      .post<LoginResponse>(`${this.apiUrl}/auth/login/`, { email, password })
      .pipe(
        tap((resp) => this.guardarSesion(resp)),
        catchError((err) => {
          const msg = err?.error?.detail || 'No se pudo iniciar sesión. Verifica tus credenciales.';
          return throwError(() => new Error(msg));
        })
      );
  }

  refrescarPerfil(): Observable<{ usuario: Usuario; configuracion: ConfiguracionSistema }> {
    return this.http
      .get<{ usuario: Usuario; configuracion: ConfiguracionSistema }>(`${this.apiUrl}/auth/me/`)
      .pipe(
        tap((resp) => {
          this.usuarioSignal.set(resp.usuario);
          this.configSignal.set(resp.configuracion);
          if (typeof localStorage !== 'undefined') {
            localStorage.setItem(this.USER_KEY, JSON.stringify(resp.usuario));
            localStorage.setItem(this.CONFIG_KEY, JSON.stringify(resp.configuracion));
          }
        })
      );
  }

  actualizarConfiguracionLocal(config: ConfiguracionSistema): void {
    this.configSignal.set(config);
    if (typeof localStorage !== 'undefined') {
      localStorage.setItem(this.CONFIG_KEY, JSON.stringify(config));
    }
  }

  private guardarSesion(resp: LoginResponse): void {
    this.tokenSignal.set(resp.token);
    this.usuarioSignal.set(resp.usuario);
    this.configSignal.set(resp.configuracion);
    if (typeof localStorage !== 'undefined') {
      localStorage.setItem(this.TOKEN_KEY, resp.token);
      localStorage.setItem(this.USER_KEY, JSON.stringify(resp.usuario));
      localStorage.setItem(this.CONFIG_KEY, JSON.stringify(resp.configuracion));
    }
  }

  logout(llamarBackend = true): void {
    const token = this.tokenSignal();
    if (llamarBackend && token) {
      this.http.post(`${this.apiUrl}/auth/logout/`, {}).subscribe({ error: () => {} });
    }
    this.limpiarSesionLocal();
    this.router.navigate(['/login']);
  }

  limpiarSesionLocal(): void {
    this.tokenSignal.set(null);
    this.usuarioSignal.set(null);
    this.configSignal.set(null);
    if (typeof localStorage !== 'undefined') {
      localStorage.removeItem(this.TOKEN_KEY);
      localStorage.removeItem(this.USER_KEY);
      localStorage.removeItem(this.CONFIG_KEY);
    }
  }

  tieneRol(roles: RolUsuario[]): boolean {
    const rol = this.rolActual();
    return rol ? roles.includes(rol) : false;
  }

  obtenerRutaPorDefecto(rol?: RolUsuario | null): string {
    switch (rol) {
      case 'ADMIN':
        return '/mapa';
      case 'ADMINISTRATIVO':
        return '/localizador';
      case 'DOCENTE':
      default:
        return '/mapa';
    }
  }
}
