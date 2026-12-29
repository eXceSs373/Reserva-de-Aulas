import { CommonModule } from '@angular/common';
import { Component, OnDestroy, OnInit, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Router } from '@angular/router';
import { Edificio, Reserva } from '../../models/reserva.models';
import { AulasService } from '../../services/aulas.service';
import { ReservasService } from '../../services/reservas.service';

@Component({
  selector: 'app-localizador-docentes',
  standalone: true,
  imports: [CommonModule, FormsModule],
  templateUrl: './localizador-docentes.html',
  styleUrl: './localizador-docentes.scss',
})
export class LocalizadorDocentesComponent implements OnInit, OnDestroy {
  private reservasService = inject(ReservasService);
  private aulasService = inject(AulasService);
  private router = inject(Router);

  readonly cargando = signal(true);
  readonly edificios = signal<Edificio[]>([]);
  readonly busqueda = signal('');
  readonly edificioId = signal<number | null>(null);
  readonly resultados = signal<Reserva[]>([]);

  private timer: ReturnType<typeof setInterval> | null = null;

  ngOnInit(): void {
    this.aulasService.getEdificios().subscribe({
      next: (e) => this.edificios.set(e),
    });
    this.buscar();
    this.timer = setInterval(() => this.buscar(true), 30000);
  }

  ngOnDestroy(): void {
    if (this.timer) clearInterval(this.timer);
  }

  buscar(silencioso = false): void {
    if (!silencioso) this.cargando.set(true);
    this.reservasService
      .localizarDocentes(this.busqueda().trim(), this.edificioId())
      .subscribe({
        next: (resp) => {
          this.resultados.set(resp.resultados);
          this.cargando.set(false);
        },
        error: () => this.cargando.set(false),
      });
  }

  verEnMapa(r: Reserva): void {
    this.router.navigate(['/mapa'], {
      queryParams: {
        edificio: r.edificio_id,
        piso: r.piso_id,
        aula: r.aula,
      },
    });
  }
}
