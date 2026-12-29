import { CommonModule } from '@angular/common';
import {
  Component,
  EventEmitter,
  Input,
  OnChanges,
  OnDestroy,
  Output,
  SimpleChanges,
  inject,
  signal,
} from '@angular/core';
import { RouterLink } from '@angular/router';
import { Reserva } from '../../models/reserva.models';
import { ReservasService } from '../../services/reservas.service';

@Component({
  selector: 'app-banner-contador-reserva',
  standalone: true,
  imports: [CommonModule, RouterLink],
  templateUrl: './banner-contador-reserva.html',
  styleUrl: './banner-contador-reserva.scss',
})
export class BannerContadorReservaComponent implements OnChanges, OnDestroy {
  private reservasService = inject(ReservasService);

  @Input() reservaPendiente: Reserva | null = null;
  @Input() reservaOcupada: Reserva | null = null;
  @Input() serverNowIso: string | null = null;
  @Output() actualizado = new EventEmitter<void>();

  readonly tiempoFormateado = signal<string>('00:00');
  readonly nivelUrgencia = signal<'normal' | 'alerta' | 'critico'>('normal');
  readonly enConteo = signal<boolean>(false);
  readonly procesando = signal<boolean>(false);

  private offsetMs = 0;
  private timerId: ReturnType<typeof setInterval> | null = null;
  private expiroNotificado = false;

  ngOnChanges(changes: SimpleChanges): void {
    if (changes['serverNowIso'] && this.serverNowIso) {
      this.offsetMs = new Date(this.serverNowIso).getTime() - Date.now();
    }
    this.expiroNotificado = false;
    this.reiniciarTicker();
  }

  ngOnDestroy(): void {
    this.detenerTicker();
  }

  private detenerTicker(): void {
    if (this.timerId) {
      clearInterval(this.timerId);
      this.timerId = null;
    }
  }

  private reiniciarTicker(): void {
    this.detenerTicker();
    this.actualizarCuenta();
    if (this.reservaPendiente) {
      this.timerId = setInterval(() => this.actualizarCuenta(), 1000);
    }
  }

  private actualizarCuenta(): void {
    const res = this.reservaPendiente;
    if (!res || !res.expires_at_iso) {
      this.enConteo.set(false);
      return;
    }

    const ahoraMs = Date.now() + this.offsetMs;
    const inicioMs = new Date(`${res.fecha}T${res.hora_inicio}`).getTime();
    const expiraMs = new Date(res.expires_at_iso).getTime();

    const yaInicio = !Number.isNaN(inicioMs) ? ahoraMs >= inicioMs : res.en_conteo_espera;
    this.enConteo.set(yaInicio);

    const diffSeg = Math.max(0, Math.floor((expiraMs - ahoraMs) / 1000));
    const min = Math.floor(diffSeg / 60);
    const seg = diffSeg % 60;
    this.tiempoFormateado.set(
      `${String(min).padStart(2, '0')}:${String(seg).padStart(2, '0')}`
    );

    if (diffSeg <= 120) {
      this.nivelUrgencia.set('critico');
    } else if (diffSeg <= 300) {
      this.nivelUrgencia.set('alerta');
    } else {
      this.nivelUrgencia.set('normal');
    }

    if (diffSeg === 0 && !this.expiroNotificado) {
      this.expiroNotificado = true;
      this.detenerTicker();
      this.actualizado.emit();
    }
  }

  liberarPendiente(): void {
    if (!this.reservaPendiente || this.procesando()) return;
    this.procesando.set(true);
    this.reservasService.cancelarReserva(this.reservaPendiente.id).subscribe({
      next: () => {
        this.procesando.set(false);
        this.actualizado.emit();
      },
      error: () => {
        this.procesando.set(false);
        this.actualizado.emit();
      },
    });
  }

  finalizarOcupada(): void {
    if (!this.reservaOcupada || this.procesando()) return;
    this.procesando.set(true);
    this.reservasService.finalizarReserva(this.reservaOcupada.id).subscribe({
      next: () => {
        this.procesando.set(false);
        this.actualizado.emit();
      },
      error: () => {
        this.procesando.set(false);
        this.actualizado.emit();
      },
    });
  }
}
