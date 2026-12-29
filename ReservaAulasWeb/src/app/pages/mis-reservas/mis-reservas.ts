import { CommonModule } from '@angular/common';
import { Component, OnInit, inject, signal } from '@angular/core';
import { RouterLink } from '@angular/router';
import { BannerContadorReservaComponent } from '../../components/banner-contador-reserva/banner-contador-reserva';
import { Reserva } from '../../models/reserva.models';
import { ReservasService } from '../../services/reservas.service';

@Component({
  selector: 'app-mis-reservas',
  standalone: true,
  imports: [CommonModule, RouterLink, BannerContadorReservaComponent],
  templateUrl: './mis-reservas.html',
  styleUrl: './mis-reservas.scss',
})
export class MisReservasComponent implements OnInit {
  private reservasService = inject(ReservasService);

  readonly cargando = signal(true);
  readonly tab = signal<'ACTIVAS' | 'HISTORIAL'>('ACTIVAS');
  readonly serverNow = signal<string | null>(null);
  readonly pendiente = signal<Reserva | null>(null);
  readonly ocupada = signal<Reserva | null>(null);
  readonly activas = signal<Reserva[]>([]);
  readonly historial = signal<Reserva[]>([]);
  readonly feedback = signal<string | null>(null);

  ngOnInit(): void {
    this.cargar();
  }

  cargar(): void {
    this.cargando.set(true);
    this.reservasService.getMisReservas().subscribe({
      next: (resp) => {
        this.serverNow.set(resp.server_now);
        this.pendiente.set(resp.reserva_pendiente_checkin);
        this.ocupada.set(resp.reserva_ocupada_actual);
        this.activas.set(resp.activas);
        this.historial.set(resp.historial);
        this.cargando.set(false);
      },
      error: () => this.cargando.set(false),
    });
  }

  cancelar(id: number): void {
    this.reservasService.cancelarReserva(id).subscribe({
      next: (r) => {
        this.feedback.set(r.detail);
        this.cargar();
      },
    });
  }

  finalizar(id: number): void {
    this.reservasService.finalizarReserva(id).subscribe({
      next: (r) => {
        this.feedback.set(r.detail);
        this.cargar();
      },
    });
  }
}
