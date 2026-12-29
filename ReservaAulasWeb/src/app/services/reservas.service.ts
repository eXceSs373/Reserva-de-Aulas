import { HttpClient, HttpParams } from '@angular/common/http';
import { Injectable } from '@angular/core';
import { Observable } from 'rxjs';
import { MisReservasResponse, ReporteResumen, Reserva } from '../models/reserva.models';
import { AuthService } from './auth.service';

@Injectable({
  providedIn: 'root',
})
export class ReservasService {
  constructor(
    private http: HttpClient,
    private auth: AuthService
  ) {}

  private get api(): string {
    return this.auth.apiUrl;
  }

  crearReserva(payload: {
    aula_id: number;
    hora_inicio: string;
    hora_fin: string;
    jornada?: 'NOCTURNA' | 'MATUTINA';
    motivo?: string;
  }): Observable<Reserva> {
    return this.http.post<Reserva>(`${this.api}/reservas/`, payload);
  }

  getMisReservas(): Observable<MisReservasResponse> {
    return this.http.get<MisReservasResponse>(`${this.api}/reservas/mias/`);
  }

  cancelarReserva(id: number): Observable<{ detail: string }> {
    return this.http.post<{ detail: string }>(`${this.api}/reservas/${id}/cancelar/`, {});
  }

  finalizarReserva(id: number): Observable<{ detail: string }> {
    return this.http.post<{ detail: string }>(`${this.api}/reservas/${id}/finalizar/`, {});
  }

  hacerCheckin(qrToken: string): Observable<{
    detail: string;
    ya_estaba_ocupada: boolean;
    server_now: string;
    reserva: Reserva;
  }> {
    return this.http.post<any>(`${this.api}/checkin/`, { qr_token: qrToken });
  }

  localizarDocentes(q = '', edificioId?: number | null): Observable<{ server_now: string; resultados: Reserva[] }> {
    let params = new HttpParams();
    if (q) params = params.set('q', q);
    if (edificioId) params = params.set('edificio_id', edificioId);
    return this.http.get<{ server_now: string; resultados: Reserva[] }>(`${this.api}/docentes/ubicacion/`, { params });
  }

  private buildReporteParams(filtros?: {
    fecha_inicio?: string;
    fecha_fin?: string;
    edificio_id?: number | null;
  }): HttpParams {
    let params = new HttpParams();
    if (filtros?.fecha_inicio) params = params.set('fecha_inicio', filtros.fecha_inicio);
    if (filtros?.fecha_fin) params = params.set('fecha_fin', filtros.fecha_fin);
    if (filtros?.edificio_id) params = params.set('edificio_id', filtros.edificio_id);
    return params;
  }

  getReporteResumen(filtros?: any): Observable<ReporteResumen> {
    return this.http.get<ReporteResumen>(`${this.api}/reportes/resumen/`, {
      params: this.buildReporteParams(filtros),
    });
  }

  getAulasPopulares(filtros?: any): Observable<any[]> {
    return this.http.get<any[]>(`${this.api}/reportes/aulas-populares/`, {
      params: this.buildReporteParams(filtros),
    });
  }

  getHorasPico(filtros?: any): Observable<any[]> {
    return this.http.get<any[]>(`${this.api}/reportes/horas-pico/`, {
      params: this.buildReporteParams(filtros),
    });
  }

  getReporteDocentes(filtros?: any): Observable<any[]> {
    return this.http.get<any[]>(`${this.api}/reportes/docentes/`, {
      params: this.buildReporteParams(filtros),
    });
  }

  exportarCsv(filtros?: any): Observable<Blob> {
    return this.http.get(`${this.api}/reportes/exportar-csv/`, {
      params: this.buildReporteParams(filtros),
      responseType: 'blob',
    });
  }
}
