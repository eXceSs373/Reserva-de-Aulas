import { CommonModule } from '@angular/common';
import { Component, OnDestroy, OnInit, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute } from '@angular/router';
import { BannerContadorReservaComponent } from '../../components/banner-contador-reserva/banner-contador-reserva';
import { MapaSvgComponent } from '../../components/mapa-svg/mapa-svg';
import {
  Aula,
  AulaEquipamiento,
  ConfiguracionSistema,
  Edificio,
  MapaResumen,
  Piso,
  Reserva,
} from '../../models/reserva.models';
import { AulasService } from '../../services/aulas.service';
import { AuthService, getApiBaseUrl } from '../../services/auth.service';
import { ReservasService } from '../../services/reservas.service';

@Component({
  selector: 'app-mapa-aulas',
  standalone: true,
  imports: [CommonModule, FormsModule, BannerContadorReservaComponent, MapaSvgComponent],
  templateUrl: './mapa-aulas.html',
  styleUrl: './mapa-aulas.scss',
})
export class MapaAulasComponent implements OnInit, OnDestroy {
  private aulasService = inject(AulasService);
  private reservasService = inject(ReservasService);
  readonly auth = inject(AuthService);
  private route = inject(ActivatedRoute);

  readonly cargando = signal(true);
  readonly edificios = signal<Edificio[]>([]);
  readonly edificioSeleccionadoId = signal<number | null>(null);
  readonly pisoSeleccionadoId = signal<number | null>(null);
  readonly aulas = signal<Aula[]>([]);
  readonly resumen = signal<MapaResumen>({
    total: 0,
    libres: 0,
    reservadas: 0,
    ocupadas: 0,
    mantenimiento: 0,
    con_fallas: 0,
  });
  readonly configuracion = signal<ConfiguracionSistema | null>(null);
  readonly serverNow = signal<string | null>(null);

  // Banner docente
  readonly reservaPendiente = signal<Reserva | null>(null);
  readonly reservaOcupada = signal<Reserva | null>(null);

  // Filtros
  readonly vistaModo = signal<'MAPA' | 'LISTA'>('MAPA');
  readonly busqueda = signal('');
  readonly filtroTipo = signal<'TODAS' | 'AULA' | 'LABORATORIO' | 'ESPECIALES'>('TODAS');
  readonly jornadaSeleccionada = signal<'NOCTURNA' | 'MATUTINA'>('NOCTURNA');
  readonly consultarFranja = signal(false);
  readonly filtroHoraInicio = signal('15:00');
  readonly filtroHoraFin = signal('16:30');

  // Detalle de aula + reserva
  readonly aulaSeleccionada = signal<Aula | null>(null);
  readonly imagenAmpliadaUrl = signal<string | null>(null);
  readonly resHoraInicio = signal('15:00');
  readonly resHoraFin = signal('16:30');
  readonly resMotivo = signal('');
  readonly reservando = signal(false);
  readonly reservaError = signal<string | null>(null);
  readonly reservaExito = signal<string | null>(null);

  // Reportar falla de equipo
  readonly equipoFallaObjetivo = signal<AulaEquipamiento | null>(null);
  readonly obsFalla = signal('');
  readonly enviandoFalla = signal(false);

  private refreshTimer: ReturnType<typeof setInterval> | null = null;
  private deepLinkAulaId: number | null = null;

  readonly edificioActual = computed(() => {
    const id = this.edificioSeleccionadoId();
    return this.edificios().find((e) => e.id === id) || null;
  });

  readonly pisosActuales = computed<Piso[]>(() => this.edificioActual()?.pisos || []);

  readonly pisoActual = computed<Piso | null>(() => {
    const id = this.pisoSeleccionadoId();
    return this.pisosActuales().find((p) => p.id === id) || null;
  });

  readonly aulasPisoActual = computed<Aula[]>(() => {
    const pisoId = this.pisoSeleccionadoId();
    if (!pisoId) return [];
    return this.aulas().filter((a) => a.piso === pisoId);
  });

  readonly aulasFiltradasPiso = computed<Aula[]>(() => {
    const q = this.busqueda().trim().toLowerCase();
    const tipo = this.filtroTipo();

    return this.aulasPisoActual().filter((aula) => {
      if (tipo === 'AULA' && aula.tipo !== 'AULA') return false;
      if (tipo === 'LABORATORIO' && aula.tipo !== 'LABORATORIO') return false;
      if (tipo === 'ESPECIALES' && aula.tipo !== 'AUDITORIO' && aula.tipo !== 'BIBLIOTECA') {
        return false;
      }
      if (!q) return true;
      const eqMatch = aula.equipamientos.some((e) => e.nombre.toLowerCase().includes(q));
      return (
        aula.codigo.toLowerCase().includes(q) ||
        aula.nombre.toLowerCase().includes(q) ||
        eqMatch
      );
    });
  });

  readonly aulasVisiblesIds = computed<Set<number> | null>(() => {
    if (!this.busqueda().trim() && this.filtroTipo() === 'TODAS') {
      return null;
    }
    return new Set(this.aulasFiltradasPiso().map((a) => a.id));
  });

  readonly rangoTardeNocheTexto = computed<string>(() => {
    const cfg = this.configuracion();
    const ini = (cfg?.hora_inicio_nocturna || '15:00').slice(0, 5);
    const fin = (cfg?.hora_fin_nocturna || '22:00').slice(0, 5);
    return `${ini} – ${fin}`;
  });

  readonly horasInicioOpciones = computed<string[]>(() => {
    const cfg = this.configuracion();
    const jornada = this.jornadaSeleccionada();
    const iniStr =
      jornada === 'MATUTINA'
        ? cfg?.hora_inicio_matutina || '07:00'
        : cfg?.hora_inicio_nocturna || '15:00';
    const finStr =
      jornada === 'MATUTINA'
        ? cfg?.hora_fin_matutina || '13:00'
        : cfg?.hora_fin_nocturna || '22:00';

    const paso = cfg?.paso_minutos || 30;
    const iniMin = this.toMinutes(iniStr);
    const finMin = this.toMinutes(finStr);
    const out: string[] = [];
    for (let m = iniMin; m < finMin; m += paso) {
      out.push(this.fromMinutes(m));
    }
    return out;
  });

  readonly horasFinOpciones = computed<string[]>(() => {
    const cfg = this.configuracion();
    const jornada = this.jornadaSeleccionada();
    const finStr =
      jornada === 'MATUTINA'
        ? cfg?.hora_fin_matutina || '13:00'
        : cfg?.hora_fin_nocturna || '22:00';
    const paso = cfg?.paso_minutos || 30;
    const iniMin = this.toMinutes(this.resHoraInicio()) + paso;
    const maxMin = Math.min(this.toMinutes(finStr), this.toMinutes(this.resHoraInicio()) + 420);
    const out: string[] = [];
    for (let m = iniMin; m <= maxMin; m += paso) {
      out.push(this.fromMinutes(m));
    }
    return out;
  });

  readonly horasFinFiltroOpciones = computed<string[]>(() => {
    const cfg = this.configuracion();
    const finStr =
      this.jornadaSeleccionada() === 'MATUTINA'
        ? cfg?.hora_fin_matutina || '13:00'
        : cfg?.hora_fin_nocturna || '22:00';
    const paso = cfg?.paso_minutos || 30;
    const iniMin = this.toMinutes(this.filtroHoraInicio()) + paso;
    const finMin = this.toMinutes(finStr);
    const out: string[] = [];
    for (let m = iniMin; m <= finMin; m += paso) {
      out.push(this.fromMinutes(m));
    }
    return out;
  });

  ngOnInit(): void {
    const qp = this.route.snapshot.queryParamMap;
    const edifParam = Number(qp.get('edificio'));
    const pisoParam = Number(qp.get('piso'));
    const aulaParam = Number(qp.get('aula'));
    if (aulaParam) this.deepLinkAulaId = aulaParam;

    this.aulasService.getEdificios().subscribe({
      next: (lista) => {
        this.edificios.set(lista);
        if (lista.length > 0) {
          const edif =
            (edifParam && lista.find((e) => e.id === edifParam)) || lista[0];
          this.edificioSeleccionadoId.set(edif.id);
          const piso =
            (pisoParam && edif.pisos.find((p) => p.id === pisoParam)) ||
            edif.pisos[0] ||
            null;
          this.pisoSeleccionadoId.set(piso ? piso.id : null);
        }
        this.cargarTodo();
      },
      error: () => {
        this.cargando.set(false);
      },
    });

    this.refreshTimer = setInterval(() => this.cargarTodo(true), 30000);
  }

  ngOnDestroy(): void {
    if (this.refreshTimer) {
      clearInterval(this.refreshTimer);
      this.refreshTimer = null;
    }
  }

  cargarTodo(silencioso = false): void {
    if (!silencioso) this.cargando.set(true);

    const edificioId = this.edificioSeleccionadoId();
    const usarFranja = this.consultarFranja();

    this.aulasService
      .getMapaEstado({
        edificio_id: edificioId,
        hora_inicio: usarFranja ? this.filtroHoraInicio() : null,
        hora_fin: usarFranja ? this.filtroHoraFin() : null,
      })
      .subscribe({
        next: (resp) => {
          this.aulas.set(resp.aulas);
          this.resumen.set(resp.resumen);
          this.configuracion.set(resp.configuracion);
          this.serverNow.set(resp.server_now);
          this.auth.actualizarConfiguracionLocal(resp.configuracion);
          this.sincronizarHorasDefecto();

          // Mantener sincronizada el aula abierta en el drawer
          const sel = this.aulaSeleccionada();
          if (sel) {
            const actualizada = resp.aulas.find((a) => a.id === sel.id);
            if (actualizada) this.aulaSeleccionada.set(actualizada);
          } else if (this.deepLinkAulaId) {
            const target = resp.aulas.find((a) => a.id === this.deepLinkAulaId);
            if (target) this.seleccionarAula(target);
            this.deepLinkAulaId = null;
          }

          this.cargando.set(false);
        },
        error: () => this.cargando.set(false),
      });

    if (this.auth.rolActual() === 'DOCENTE') {
      this.reservasService.getMisReservas().subscribe({
        next: (mis) => {
          this.reservaPendiente.set(mis.reserva_pendiente_checkin);
          this.reservaOcupada.set(mis.reserva_ocupada_actual);
          this.serverNow.set(mis.server_now);
        },
      });
    }
  }

  private sincronizarHorasDefecto(): void {
    const inicios = this.horasInicioOpciones();
    if (inicios.length > 0 && !inicios.includes(this.resHoraInicio())) {
      this.resHoraInicio.set(inicios[0]);
    }
    const fines = this.horasFinOpciones();
    if (fines.length > 0 && !fines.includes(this.resHoraFin())) {
      this.resHoraFin.set(fines[Math.min(2, fines.length - 1)]);
    }
  }

  seleccionarEdificio(edificio: Edificio): void {
    this.edificioSeleccionadoId.set(edificio.id);
    const primerPiso = edificio.pisos[0] || null;
    this.pisoSeleccionadoId.set(primerPiso ? primerPiso.id : null);
    this.aulaSeleccionada.set(null);
    this.cargarTodo();
  }

  seleccionarPiso(piso: Piso): void {
    this.pisoSeleccionadoId.set(piso.id);
    this.aulaSeleccionada.set(null);
  }

  seleccionarAula(aula: Aula): void {
    this.aulaSeleccionada.set(aula);
    this.reservaError.set(null);
    this.reservaExito.set(null);
    this.equipoFallaObjetivo.set(null);
  }

  cerrarDetalle(): void {
    this.aulaSeleccionada.set(null);
    this.reservaError.set(null);
    this.reservaExito.set(null);
  }

  toggleFranjaConsulta(): void {
    this.consultarFranja.set(!this.consultarFranja());
    this.cargarTodo();
  }

  onCambioFiltroHoraInicio(val: string): void {
    this.filtroHoraInicio.set(val);
    const opts = this.horasFinFiltroOpciones();
    if (opts.length > 0 && !opts.includes(this.filtroHoraFin())) {
      this.filtroHoraFin.set(opts[0]);
    }
    if (this.consultarFranja()) this.cargarTodo();
  }

  onCambioFiltroHoraFin(val: string): void {
    this.filtroHoraFin.set(val);
    if (this.consultarFranja()) this.cargarTodo();
  }

  onCambioResHoraInicio(val: string): void {
    this.resHoraInicio.set(val);
    const opts = this.horasFinOpciones();
    if (opts.length > 0 && !opts.includes(this.resHoraFin())) {
      this.resHoraFin.set(opts[Math.min(1, opts.length - 1)]);
    }
  }

  aplicarDuracionRapida(minutos: number): void {
    const ini = this.toMinutes(this.resHoraInicio());
    const objetivo = this.fromMinutes(ini + minutos);
    const opts = this.horasFinOpciones();
    if (opts.includes(objetivo)) {
      this.resHoraFin.set(objetivo);
    } else if (opts.length > 0) {
      this.resHoraFin.set(opts[opts.length - 1]);
    }
  }

  duracionTexto(): string {
    const diff = this.toMinutes(this.resHoraFin()) - this.toMinutes(this.resHoraInicio());
    if (diff <= 0) return '—';
    const h = Math.floor(diff / 60);
    const m = diff % 60;
    if (h > 0 && m > 0) return `${h} h ${m} min`;
    if (h > 0) return `${h} h`;
    return `${m} min`;
  }

  confirmarReserva(): void {
    const aula = this.aulaSeleccionada();
    if (!aula || this.reservando()) return;

    this.reservando.set(true);
    this.reservaError.set(null);
    this.reservaExito.set(null);

    this.reservasService
      .crearReserva({
        aula_id: aula.id,
        hora_inicio: this.resHoraInicio(),
        hora_fin: this.resHoraFin(),
        jornada: this.jornadaSeleccionada(),
        motivo: this.resMotivo(),
      })
      .subscribe({
        next: (res) => {
          this.reservando.set(false);
          this.resMotivo.set('');
          this.reservaExito.set(
            `Reserva creada para ${res.aula_nombre} (${res.hora_inicio_str} - ${res.hora_fin_str}). Recuerda escanear el QR de la puerta dentro de los primeros 15 minutos.`
          );
          this.cargarTodo(true);
        },
        error: (err) => {
          this.reservando.set(false);
          const msg =
            err?.error?.detail ||
            'No se pudo completar la reserva. Verifica el horario seleccionado.';
          this.reservaError.set(msg);
          this.cargarTodo(true);
        },
      });
  }

  abrirReporteFalla(eq: AulaEquipamiento): void {
    this.equipoFallaObjetivo.set(eq);
    this.obsFalla.set('');
  }

  enviarReporteFalla(): void {
    const aula = this.aulaSeleccionada();
    const eq = this.equipoFallaObjetivo();
    const obs = this.obsFalla().trim();
    if (!aula || !eq || !obs || this.enviandoFalla()) return;

    this.enviandoFalla.set(true);
    this.aulasService.reportarFalla(aula.id, eq.id, obs).subscribe({
      next: () => {
        this.enviandoFalla.set(false);
        this.equipoFallaObjetivo.set(null);
        this.obsFalla.set('');
        this.cargarTodo(true);
      },
      error: () => {
        this.enviandoFalla.set(false);
      },
    });
  }

  fechaHoyTexto(): string {
    return new Date().toLocaleDateString('es-EC', {
      weekday: 'long',
      day: 'numeric',
      month: 'long',
      year: 'numeric',
    });
  }

  imagenUrl(aula: Aula): string | null {
    const raw = aula.imagen_url || aula.imagen;
    if (!raw) return null;
    if (/^https?:\/\//i.test(raw)) return raw;
    const base = getApiBaseUrl().replace(/\/$/, '');
    return raw.startsWith('/') ? `${base}${raw}` : `${base}/media/${raw}`;
  }

  etiquetaEstado(estado?: string): string {
    switch (estado) {
      case 'LIBRE':
        return 'Libre';
      case 'RESERVADA':
        return 'Reservada';
      case 'OCUPADA':
        return 'Ocupada';
      case 'MANTENIMIENTO':
        return 'En mantenimiento';
      default:
        return 'No disponible';
    }
  }

  private toMinutes(hhmm: string): number {
    const [h, m] = hhmm.split(':').map((n) => parseInt(n, 10) || 0);
    return h * 60 + m;
  }

  private fromMinutes(total: number): string {
    const h = Math.floor(total / 60);
    const m = total % 60;
    return `${String(h).padStart(2, '0')}:${String(m).padStart(2, '0')}`;
  }
}
