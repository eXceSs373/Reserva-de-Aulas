import { CommonModule } from '@angular/common';
import { Component, OnDestroy, OnInit, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { Html5Qrcode } from 'html5-qrcode';
import { Aula, Reserva } from '../../models/reserva.models';
import { AulasService } from '../../services/aulas.service';
import { ReservasService } from '../../services/reservas.service';

@Component({
  selector: 'app-checkin-qr',
  standalone: true,
  imports: [CommonModule, FormsModule, RouterLink],
  templateUrl: './checkin-qr.html',
  styleUrl: './checkin-qr.scss',
})
export class CheckinQrComponent implements OnInit, OnDestroy {
  private route = inject(ActivatedRoute);
  private aulasService = inject(AulasService);
  private reservasService = inject(ReservasService);

  readonly tokenManual = signal('');
  readonly procesando = signal(false);
  readonly aulaInfo = signal<Aula | null>(null);
  readonly reservaConfirmada = signal<Reserva | null>(null);
  readonly mensajeExito = signal<string | null>(null);
  readonly mensajeError = signal<string | null>(null);

  readonly camaraActiva = signal(false);
  readonly errorCamara = signal<string | null>(null);

  private scanner: Html5Qrcode | null = null;
  private readonly readerId = 'qr-reader-container';
  private readonly uuidRegex =
    /[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}/;

  private extraerUuid(raw: string): string | null {
    const match = raw.trim().match(this.uuidRegex);
    return match ? match[0] : null;
  }

  ngOnInit(): void {
    const token = this.route.snapshot.paramMap.get('token');
    if (token) {
      this.tokenManual.set(token);
      this.procesarToken(token);
    }
  }

  ngOnDestroy(): void {
    this.detenerCamara();
  }

  async iniciarCamara(): Promise<void> {
    this.errorCamara.set(null);
    this.mensajeError.set(null);
    this.camaraActiva.set(true);

    setTimeout(async () => {
      try {
        this.scanner = new Html5Qrcode(this.readerId);
        await this.scanner.start(
          { facingMode: 'environment' },
          { fps: 10, qrbox: { width: 240, height: 240 } },
          (decodedText) => {
            this.detenerCamara();
            this.tokenManual.set(decodedText);
            this.procesarToken(decodedText);
          },
          () => {}
        );
      } catch (err: any) {
        this.camaraActiva.set(false);
        this.errorCamara.set(
          'No se pudo acceder a la cámara. En teléfonos por red local (HTTP sin HTTPS), usa la cámara nativa del celular para abrir el enlace QR o pega el código abajo.'
        );
      }
    }, 80);
  }

  async detenerCamara(): Promise<void> {
    this.camaraActiva.set(false);
    if (this.scanner) {
      try {
        await this.scanner.stop();
      } catch {
        // Ignorar si ya estaba detenido
      }
      try {
        this.scanner.clear();
      } catch {
        // Ignorar
      }
      this.scanner = null;
    }
  }

  async escanearDesdeFoto(event: Event): Promise<void> {
    const input = event.target as HTMLInputElement;
    const file = input.files?.[0];
    if (!file) return;

    this.errorCamara.set(null);
    this.mensajeError.set(null);
    this.procesando.set(true);

    try {
      const fileScanner = new Html5Qrcode('qr-file-temp');
      const decodedText = await fileScanner.scanFile(file, false);
      fileScanner.clear();
      this.tokenManual.set(decodedText);
      this.procesarToken(decodedText);
    } catch {
      this.procesando.set(false);
      this.mensajeError.set(
        'No se pudo leer un código QR claro en la foto. Intenta acercarte más o con mejor iluminación.'
      );
    } finally {
      input.value = '';
    }
  }

  procesarManual(): void {
    const val = this.tokenManual().trim();
    if (!val) return;
    this.procesarToken(val);
  }

  procesarToken(rawToken: string): void {
    const uuid = this.extraerUuid(rawToken);
    if (!uuid) {
      this.procesando.set(false);
      this.aulaInfo.set(null);
      this.mensajeError.set('No se reconoció un identificador QR válido de aula.');
      return;
    }

    this.procesando.set(true);
    this.mensajeExito.set(null);
    this.mensajeError.set(null);

    this.aulasService.getAulaPorQr(uuid).subscribe({
      next: (info) => {
        this.aulaInfo.set(info.aula);
        this.ejecutarCheckin(uuid);
      },
      error: (err) => {
        this.procesando.set(false);
        this.aulaInfo.set(null);
        this.mensajeError.set(
          err?.error?.detail || 'El código QR no corresponde a un aula válida.'
        );
      },
    });
  }

  private ejecutarCheckin(rawToken: string): void {
    this.reservasService.hacerCheckin(rawToken).subscribe({
      next: (resp) => {
        this.procesando.set(false);
        this.reservaConfirmada.set(resp.reserva);
        this.mensajeExito.set(resp.detail);
      },
      error: (err) => {
        this.procesando.set(false);
        this.reservaConfirmada.set(null);
        this.mensajeError.set(
          err?.error?.detail || 'No se pudo validar el check-in para esta aula.'
        );
      },
    });
  }
}
