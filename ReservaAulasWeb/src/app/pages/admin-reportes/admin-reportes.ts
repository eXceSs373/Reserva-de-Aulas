import { CommonModule } from '@angular/common';
import {
  Component,
  ElementRef,
  OnDestroy,
  OnInit,
  ViewChild,
  effect,
  inject,
  signal,
} from '@angular/core';
import { FormsModule } from '@angular/forms';
import Chart from 'chart.js/auto';
import { Edificio, ReporteResumen } from '../../models/reserva.models';
import { AulasService } from '../../services/aulas.service';
import { ReservasService } from '../../services/reservas.service';
import { ThemeService } from '../../services/theme.service';

@Component({
  selector: 'app-admin-reportes',
  standalone: true,
  imports: [CommonModule, FormsModule],
  templateUrl: './admin-reportes.html',
  styleUrl: './admin-reportes.scss',
})
export class AdminReportesComponent implements OnInit, OnDestroy {
  private reservasService = inject(ReservasService);
  private aulasService = inject(AulasService);
  private theme = inject(ThemeService);

  @ViewChild('aulasCanvas') aulasCanvas?: ElementRef<HTMLCanvasElement>;
  @ViewChild('horasCanvas') horasCanvas?: ElementRef<HTMLCanvasElement>;

  readonly edificios = signal<Edificio[]>([]);
  readonly fechaInicio = signal('');
  readonly fechaFin = signal('');
  readonly edificioId = signal<number | null>(null);

  readonly resumen = signal<ReporteResumen | null>(null);
  readonly aulasPopulares = signal<any[]>([]);
  readonly horasPico = signal<any[]>([]);
  readonly docentesActividad = signal<any[]>([]);
  readonly cargando = signal(true);

  private chartAulas: Chart | null = null;
  private chartHoras: Chart | null = null;

  constructor() {
    effect(() => {
      // Re-renderizar graficos cuando cambia el tema claro/oscuro
      this.theme.isDark();
      setTimeout(() => this.renderizarGraficos(), 40);
    });
  }

  ngOnInit(): void {
    this.aulasService.getEdificios().subscribe({
      next: (e) => this.edificios.set(e),
    });
    this.cargarReportes();
  }

  ngOnDestroy(): void {
    this.destruirGraficos();
  }

  cargarReportes(): void {
    this.cargando.set(true);
    const filtros = {
      fecha_inicio: this.fechaInicio() || undefined,
      fecha_fin: this.fechaFin() || undefined,
      edificio_id: this.edificioId(),
    };

    this.reservasService.getReporteResumen(filtros).subscribe({
      next: (r) => this.resumen.set(r),
    });

    this.reservasService.getAulasPopulares(filtros).subscribe({
      next: (data) => {
        this.aulasPopulares.set(data);
        setTimeout(() => this.renderizarGraficos(), 50);
      },
    });

    this.reservasService.getHorasPico(filtros).subscribe({
      next: (data) => {
        this.horasPico.set(data);
        setTimeout(() => this.renderizarGraficos(), 50);
      },
    });

    this.reservasService.getReporteDocentes(filtros).subscribe({
      next: (data) => {
        this.docentesActividad.set(data);
        this.cargando.set(false);
      },
      error: () => this.cargando.set(false),
    });
  }

  exportarCsv(): void {
    const filtros = {
      fecha_inicio: this.fechaInicio() || undefined,
      fecha_fin: this.fechaFin() || undefined,
      edificio_id: this.edificioId(),
    };
    this.reservasService.exportarCsv(filtros).subscribe({
      next: (blob) => {
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = 'reporte_reservas_ists.csv';
        a.click();
        URL.revokeObjectURL(url);
      },
    });
  }

  limpiarFiltros(): void {
    this.fechaInicio.set('');
    this.fechaFin.set('');
    this.edificioId.set(null);
    this.cargarReportes();
  }

  private destruirGraficos(): void {
    if (this.chartAulas) {
      this.chartAulas.destroy();
      this.chartAulas = null;
    }
    if (this.chartHoras) {
      this.chartHoras.destroy();
      this.chartHoras = null;
    }
  }

  private renderizarGraficos(): void {
    const isDark = this.theme.isDark();
    const textColor = isDark ? '#cbd5e1' : '#334155';
    const gridColor = isDark ? 'rgba(255,255,255,0.08)' : 'rgba(15,23,42,0.08)';

    if (this.aulasCanvas?.nativeElement) {
      if (this.chartAulas) this.chartAulas.destroy();
      const items = this.aulasPopulares().slice(0, 8);
      this.chartAulas = new Chart(this.aulasCanvas.nativeElement, {
        type: 'bar',
        data: {
          labels: items.map((i) => `${i.codigo}`),
          datasets: [
            {
              label: 'Total reservas',
              data: items.map((i) => i.total_reservas),
              backgroundColor: '#007a7b',
              borderRadius: 6,
            },
            {
              label: 'Confirmadas (QR)',
              data: items.map((i) => i.confirmadas),
              backgroundColor: '#16a34a',
              borderRadius: 6,
            },
          ],
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          plugins: {
            legend: { labels: { color: textColor } },
          },
          scales: {
            x: { ticks: { color: textColor }, grid: { color: gridColor } },
            y: { beginAtZero: true, ticks: { color: textColor, precision: 0 }, grid: { color: gridColor } },
          },
        },
      });
    }

    if (this.horasCanvas?.nativeElement) {
      if (this.chartHoras) this.chartHoras.destroy();
      const horas = this.horasPico();
      this.chartHoras = new Chart(this.horasCanvas.nativeElement, {
        type: 'bar',
        data: {
          labels: horas.map((h) => h.hora),
          datasets: [
            {
              label: 'Reservas activas por hora',
              data: horas.map((h) => h.reservas),
              backgroundColor: '#0d9488',
              borderRadius: 6,
            },
          ],
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          plugins: {
            legend: { labels: { color: textColor } },
          },
          scales: {
            x: { ticks: { color: textColor }, grid: { color: gridColor } },
            y: { beginAtZero: true, ticks: { color: textColor, precision: 0 }, grid: { color: gridColor } },
          },
        },
      });
    }
  }
}
