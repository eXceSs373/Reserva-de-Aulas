import { CommonModule } from '@angular/common';
import { Component, OnDestroy, OnInit, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import {
  Aula,
  ConfiguracionSistema,
  Edificio,
  Piso,
  TipoAula,
  TipoEquipamiento,
} from '../../models/reserva.models';
import { AulasService } from '../../services/aulas.service';
import { AuthService } from '../../services/auth.service';

@Component({
  selector: 'app-admin-aulas',
  standalone: true,
  imports: [CommonModule, FormsModule],
  templateUrl: './admin-aulas.html',
  styleUrl: './admin-aulas.scss',
})
export class AdminAulasComponent implements OnInit, OnDestroy {
  private aulasService = inject(AulasService);
  private auth = inject(AuthService);

  readonly tab = signal<'AULAS' | 'CATALOGO' | 'CONFIG'>('AULAS');
  readonly cargando = signal(true);
  readonly edificios = signal<Edificio[]>([]);
  readonly aulas = signal<Aula[]>([]);
  readonly tiposEquipamiento = signal<TipoEquipamiento[]>([]);
  readonly filtroEdificioId = signal<number | null>(null);
  readonly busqueda = signal('');
  readonly mensaje = signal<string | null>(null);
  readonly errorMsg = signal<string | null>(null);

  // Modal Aula
  readonly modalAulaAbierto = signal(false);
  readonly aulaEditando = signal<Aula | null>(null);
  readonly formPisoId = signal<number | null>(null);
  readonly formCodigo = signal('');
  readonly formNombre = signal('');
  readonly formTipo = signal<TipoAula>('AULA');
  readonly formCapacidad = signal(30);
  readonly formArea = signal('');
  readonly formObservaciones = signal('');
  readonly formReservable = signal(true);
  readonly formActiva = signal(true);
  readonly formMantenimiento = signal(false);
  readonly formMotivoMant = signal('');
  readonly archivoImagen = signal<File | null>(null);
  readonly previewImagenUrl = signal<string | null>(null);
  readonly eliminarImgFlag = signal(false);
  readonly guardandoAula = signal(false);

  // Modal Equipamiento de Aula
  readonly modalEqAula = signal<Aula | null>(null);
  readonly eqTipoId = signal<number | null>(null);
  readonly eqCantidad = signal(1);
  readonly eqEstado = signal<'OPERATIVO' | 'FALLA' | 'MANTENIMIENTO'>('OPERATIVO');
  readonly eqObservacion = signal('');
  readonly guardandoEq = signal(false);

  // Modal QR Inmutable
  readonly modalQrAula = signal<Aula | null>(null);
  readonly qrObjectUrl = signal<string | null>(null);
  readonly cargandoQr = signal(false);

  // Catalogo de Equipamientos
  readonly nuevoEqNombre = signal('');
  readonly nuevoEqIcono = signal('tv');

  // Configuracion Sistema
  readonly configForm = signal<ConfiguracionSistema | null>(null);
  readonly guardandoConfig = signal(false);

  readonly todosPisos = computed<Piso[]>(() =>
    this.edificios().flatMap((e) => e.pisos)
  );

  readonly aulasFiltradas = computed<Aula[]>(() => {
    const q = this.busqueda().trim().toLowerCase();
    const edifId = this.filtroEdificioId();
    return this.aulas().filter((a) => {
      if (edifId && a.edificio_id !== edifId) return false;
      if (!q) return true;
      return (
        a.codigo.toLowerCase().includes(q) ||
        a.nombre.toLowerCase().includes(q) ||
        a.piso_nombre.toLowerCase().includes(q)
      );
    });
  });

  ngOnInit(): void {
    this.cargarDatos();
  }

  ngOnDestroy(): void {
    this.revocarQrUrl();
  }

  cargarDatos(): void {
    this.cargando.set(true);
    this.aulasService.getEdificios().subscribe({
      next: (e) => this.edificios.set(e),
    });
    this.aulasService.getAulas().subscribe({
      next: (a) => {
        this.aulas.set(a);
        const eqOpen = this.modalEqAula();
        if (eqOpen) {
          const updated = a.find((x) => x.id === eqOpen.id);
          if (updated) this.modalEqAula.set(updated);
        }
        this.cargando.set(false);
      },
      error: () => this.cargando.set(false),
    });
    this.aulasService.getTiposEquipamiento().subscribe({
      next: (t) => {
        this.tiposEquipamiento.set(t);
        if (t.length > 0 && !this.eqTipoId()) {
          this.eqTipoId.set(t[0].id);
        }
      },
    });
    this.aulasService.getConfiguracion().subscribe({
      next: (c) => this.configForm.set({ ...c }),
    });
  }

  abrirModalNuevaAula(): void {
    this.aulaEditando.set(null);
    const primerPiso = this.todosPisos()[0];
    this.formPisoId.set(primerPiso ? primerPiso.id : null);
    this.formCodigo.set('');
    this.formNombre.set('');
    this.formTipo.set('AULA');
    this.formCapacidad.set(30);
    this.formArea.set('');
    this.formObservaciones.set('');
    this.formReservable.set(true);
    this.formActiva.set(true);
    this.formMantenimiento.set(false);
    this.formMotivoMant.set('');
    this.archivoImagen.set(null);
    this.previewImagenUrl.set(null);
    this.eliminarImgFlag.set(false);
    this.errorMsg.set(null);
    this.modalAulaAbierto.set(true);
  }

  abrirModalEditarAula(aula: Aula): void {
    this.aulaEditando.set(aula);
    this.formPisoId.set(aula.piso);
    this.formCodigo.set(aula.codigo);
    this.formNombre.set(aula.nombre);
    this.formTipo.set(aula.tipo);
    this.formCapacidad.set(aula.capacidad);
    this.formArea.set(aula.area_m2 || '');
    this.formObservaciones.set(aula.observaciones || '');
    this.formReservable.set(aula.reservable);
    this.formActiva.set(aula.activa);
    this.formMantenimiento.set(aula.en_mantenimiento);
    this.formMotivoMant.set(aula.motivo_mantenimiento || '');
    this.archivoImagen.set(null);
    this.previewImagenUrl.set(aula.imagen_url);
    this.eliminarImgFlag.set(false);
    this.errorMsg.set(null);
    this.modalAulaAbierto.set(true);
  }

  onArchivoSeleccionado(event: Event): void {
    const input = event.target as HTMLInputElement;
    const file = input.files?.[0];
    if (!file) return;

    const validTypes = ['image/jpeg', 'image/png', 'image/webp'];
    if (!validTypes.includes(file.type)) {
      this.errorMsg.set('Formato no permitido. Selecciona una imagen JPG, PNG o WEBP.');
      return;
    }
    if (file.size > 5 * 1024 * 1024) {
      this.errorMsg.set('La imagen supera el máximo permitido de 5 MB.');
      return;
    }

    this.errorMsg.set(null);
    this.archivoImagen.set(file);
    this.eliminarImgFlag.set(false);
    const reader = new FileReader();
    reader.onload = () => this.previewImagenUrl.set(reader.result as string);
    reader.readAsDataURL(file);
  }

  quitarImagenSeleccionada(): void {
    this.archivoImagen.set(null);
    this.previewImagenUrl.set(null);
    this.eliminarImgFlag.set(true);
  }

  guardarAula(): void {
    if (!this.formPisoId() || !this.formCodigo().trim() || !this.formNombre().trim()) {
      this.errorMsg.set('Piso, código y nombre del aula son obligatorios.');
      return;
    }

    const fd = new FormData();
    fd.append('piso', String(this.formPisoId()));
    fd.append('codigo', this.formCodigo().trim().toUpperCase());
    fd.append('nombre', this.formNombre().trim());
    fd.append('tipo', this.formTipo());
    fd.append('capacidad', String(this.formCapacidad() || 1));
    if (this.formArea().trim()) fd.append('area_m2', this.formArea().trim());
    fd.append('observaciones', this.formObservaciones().trim());
    fd.append('reservable', String(this.formReservable()));
    fd.append('activa', String(this.formActiva()));
    fd.append('en_mantenimiento', String(this.formMantenimiento()));
    fd.append('motivo_mantenimiento', this.formMotivoMant().trim());
    if (this.archivoImagen()) {
      fd.append('imagen', this.archivoImagen()!);
    } else if (this.eliminarImgFlag()) {
      fd.append('eliminar_imagen', 'true');
    }

    this.guardandoAula.set(true);
    this.errorMsg.set(null);

    const edit = this.aulaEditando();
    const obs$ = edit
      ? this.aulasService.actualizarAula(edit.id, fd)
      : this.aulasService.crearAula(fd);

    obs$.subscribe({
      next: () => {
        this.guardandoAula.set(false);
        this.modalAulaAbierto.set(false);
        this.mensaje.set(
          edit
            ? 'Aula actualizada correctamente. Su código QR inmutable se mantiene intacto.'
            : 'Aula creada correctamente con su código QR permanente.'
        );
        this.cargarDatos();
      },
      error: (err) => {
        this.guardandoAula.set(false);
        const detail =
          err?.error?.detail ||
          err?.error?.codigo?.[0] ||
          'No se pudo guardar el aula. Verifica los datos.';
        this.errorMsg.set(detail);
      },
    });
  }

  abrirModalEquipamientos(aula: Aula): void {
    this.modalEqAula.set(aula);
    this.eqCantidad.set(1);
    this.eqEstado.set('OPERATIVO');
    this.eqObservacion.set('');
  }

  agregarOActualizarEquipo(): void {
    const aula = this.modalEqAula();
    const tipoId = this.eqTipoId();
    if (!aula || !tipoId || this.guardandoEq()) return;

    this.guardandoEq.set(true);
    this.aulasService
      .guardarAulaEquipamiento(aula.id, {
        tipo_equipamiento: tipoId,
        cantidad: this.eqCantidad(),
        estado: this.eqEstado(),
        observacion: this.eqObservacion().trim(),
      })
      .subscribe({
        next: () => {
          this.guardandoEq.set(false);
          this.eqObservacion.set('');
          this.cargarDatos();
        },
        error: () => this.guardandoEq.set(false),
      });
  }

  quitarEquipoAula(eqId: number): void {
    const aula = this.modalEqAula();
    if (!aula) return;
    this.aulasService.eliminarAulaEquipamiento(aula.id, eqId).subscribe({
      next: () => this.cargarDatos(),
    });
  }

  abrirModalQr(aula: Aula): void {
    this.modalQrAula.set(aula);
    this.revocarQrUrl();
    this.cargandoQr.set(true);

    this.aulasService.getQrBlob(aula.id, false).subscribe({
      next: (blob) => {
        this.qrObjectUrl.set(URL.createObjectURL(blob));
        this.cargandoQr.set(false);
      },
      error: () => this.cargandoQr.set(false),
    });
  }

  descargarQr(): void {
    const aula = this.modalQrAula();
    if (!aula) return;
    this.aulasService.getQrBlob(aula.id, true).subscribe({
      next: (blob) => {
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `QR_${aula.codigo}.png`;
        a.click();
        URL.revokeObjectURL(url);
      },
    });
  }

  imprimirCartelQr(): void {
    window.print();
  }

  cerrarModalQr(): void {
    this.modalQrAula.set(null);
    this.revocarQrUrl();
  }

  private revocarQrUrl(): void {
    const url = this.qrObjectUrl();
    if (url) {
      URL.revokeObjectURL(url);
      this.qrObjectUrl.set(null);
    }
  }

  crearTipoEquipamiento(): void {
    const nombre = this.nuevoEqNombre().trim();
    if (!nombre) return;
    this.aulasService
      .crearTipoEquipamiento({ nombre, icono: this.nuevoEqIcono().trim() || 'devices_other' })
      .subscribe({
        next: () => {
          this.nuevoEqNombre.set('');
          this.mensaje.set('Tipo de equipamiento añadido al catálogo.');
          this.cargarDatos();
        },
      });
  }

  toggleActivoTipoEq(t: TipoEquipamiento): void {
    this.aulasService
      .actualizarTipoEquipamiento(t.id, { activo: !t.activo })
      .subscribe({ next: () => this.cargarDatos() });
  }

  guardarConfiguracion(): void {
    const cfg = this.configForm();
    if (!cfg || this.guardandoConfig()) return;
    this.guardandoConfig.set(true);
    this.aulasService.actualizarConfiguracion(cfg).subscribe({
      next: (updated) => {
        this.guardandoConfig.set(false);
        this.configForm.set({ ...updated });
        this.auth.actualizarConfiguracionLocal(updated);
        this.mensaje.set('Configuración del sistema actualizada.');
      },
      error: () => this.guardandoConfig.set(false),
    });
  }
}
