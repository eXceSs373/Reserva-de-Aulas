import { HttpClient, HttpParams } from '@angular/common/http';
import { Injectable } from '@angular/core';
import { Observable } from 'rxjs';
import {
  Aula,
  AulaEquipamiento,
  ConfiguracionSistema,
  Edificio,
  MapaEstadoResponse,
  TipoEquipamiento,
  Usuario,
} from '../models/reserva.models';
import { AuthService } from './auth.service';

@Injectable({
  providedIn: 'root',
})
export class AulasService {
  constructor(
    private http: HttpClient,
    private auth: AuthService
  ) {}

  private get api(): string {
    return this.auth.apiUrl;
  }

  getEdificios(): Observable<Edificio[]> {
    return this.http.get<Edificio[]>(`${this.api}/edificios/`);
  }

  getMapaEstado(filtros?: {
    edificio_id?: number | null;
    piso_id?: number | null;
    hora_inicio?: string | null;
    hora_fin?: string | null;
  }): Observable<MapaEstadoResponse> {
    let params = new HttpParams();
    if (filtros?.edificio_id) params = params.set('edificio_id', filtros.edificio_id);
    if (filtros?.piso_id) params = params.set('piso_id', filtros.piso_id);
    if (filtros?.hora_inicio) params = params.set('hora_inicio', filtros.hora_inicio);
    if (filtros?.hora_fin) params = params.set('hora_fin', filtros.hora_fin);
    return this.http.get<MapaEstadoResponse>(`${this.api}/mapa/estado/`, { params });
  }

  getAulas(edificioId?: number | null): Observable<Aula[]> {
    let params = new HttpParams();
    if (edificioId) params = params.set('edificio_id', edificioId);
    return this.http.get<Aula[]>(`${this.api}/aulas/`, { params });
  }

  crearAula(formData: FormData): Observable<Aula> {
    return this.http.post<Aula>(`${this.api}/aulas/`, formData);
  }

  actualizarAula(id: number, formData: FormData): Observable<Aula> {
    return this.http.patch<Aula>(`${this.api}/aulas/${id}/`, formData);
  }

  eliminarAula(id: number): Observable<any> {
    return this.http.delete(`${this.api}/aulas/${id}/`);
  }

  eliminarImagenAula(id: number): Observable<Aula> {
    return this.http.delete<Aula>(`${this.api}/aulas/${id}/imagen/`);
  }

  getQrBlob(aulaId: number, download = false): Observable<Blob> {
    const origin = typeof window !== 'undefined' ? window.location.origin : 'http://localhost:4200';
    let params = new HttpParams().set('origin', origin);
    if (download) params = params.set('download', '1');
    return this.http.get(`${this.api}/aulas/${aulaId}/qr/`, {
      params,
      responseType: 'blob',
    });
  }

  getAulaPorQr(token: string): Observable<any> {
    return this.http.get(`${this.api}/aulas/by-qr/${encodeURIComponent(token)}/`);
  }

  // Equipamientos
  getTiposEquipamiento(): Observable<TipoEquipamiento[]> {
    return this.http.get<TipoEquipamiento[]>(`${this.api}/equipamientos/`);
  }

  crearTipoEquipamiento(data: { nombre: string; icono: string }): Observable<TipoEquipamiento> {
    return this.http.post<TipoEquipamiento>(`${this.api}/equipamientos/`, data);
  }

  actualizarTipoEquipamiento(id: number, data: Partial<TipoEquipamiento>): Observable<TipoEquipamiento> {
    return this.http.patch<TipoEquipamiento>(`${this.api}/equipamientos/${id}/`, data);
  }

  eliminarTipoEquipamiento(id: number): Observable<any> {
    return this.http.delete(`${this.api}/equipamientos/${id}/`);
  }

  guardarAulaEquipamiento(
    aulaId: number,
    data: { tipo_equipamiento: number; cantidad: number; estado: string; observacion: string }
  ): Observable<AulaEquipamiento> {
    return this.http.post<AulaEquipamiento>(`${this.api}/aulas/${aulaId}/equipamientos/`, data);
  }

  eliminarAulaEquipamiento(aulaId: number, eqId: number): Observable<any> {
    return this.http.delete(`${this.api}/aulas/${aulaId}/equipamientos/${eqId}/`);
  }

  reportarFalla(aulaId: number, eqId: number, observacion: string): Observable<AulaEquipamiento> {
    return this.http.post<AulaEquipamiento>(
      `${this.api}/aulas/${aulaId}/equipamientos/${eqId}/reportar-falla/`,
      { observacion }
    );
  }

  // Configuracion
  getConfiguracion(): Observable<ConfiguracionSistema> {
    return this.http.get<ConfiguracionSistema>(`${this.api}/configuracion/`);
  }

  actualizarConfiguracion(data: Partial<ConfiguracionSistema>): Observable<ConfiguracionSistema> {
    return this.http.patch<ConfiguracionSistema>(`${this.api}/configuracion/`, data);
  }

  // Usuarios (Admin)
  getUsuarios(rol?: string): Observable<Usuario[]> {
    let params = new HttpParams();
    if (rol) params = params.set('rol', rol);
    return this.http.get<Usuario[]>(`${this.api}/usuarios/`, { params });
  }

  crearUsuario(data: any): Observable<Usuario> {
    return this.http.post<Usuario>(`${this.api}/usuarios/`, data);
  }

  actualizarUsuario(id: number, data: any): Observable<Usuario> {
    return this.http.patch<Usuario>(`${this.api}/usuarios/${id}/`, data);
  }

  eliminarUsuario(id: number): Observable<any> {
    return this.http.delete(`${this.api}/usuarios/${id}/`);
  }
}
