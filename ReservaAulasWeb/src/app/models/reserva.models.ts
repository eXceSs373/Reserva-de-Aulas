export type RolUsuario = 'ADMIN' | 'DOCENTE' | 'ADMINISTRATIVO';

export type EstadoVisualAula =
  | 'LIBRE'
  | 'RESERVADA'
  | 'OCUPADA'
  | 'MANTENIMIENTO'
  | 'INACTIVA'
  | 'NO_RESERVABLE';

export type TipoAula = 'AULA' | 'LABORATORIO' | 'AUDITORIO' | 'BIBLIOTECA';

export type EstadoEquipamiento = 'OPERATIVO' | 'FALLA' | 'MANTENIMIENTO';

export type EstadoReserva = 'RESERVADA' | 'OCUPADA' | 'FINALIZADA' | 'CANCELADA' | 'EXPIRADA';

export interface Usuario {
  id: number;
  email: string;
  first_name: string;
  last_name: string;
  nombre_completo: string;
  iniciales: string;
  rol: RolUsuario;
  rol_display: string;
  cedula?: string | null;
  departamento: string;
  telefono: string;
  auth_provider: 'LOCAL' | 'MICROSOFT';
  is_active: boolean;
  date_joined?: string;
}

export interface ConfiguracionSistema {
  hora_inicio_nocturna: string;
  hora_fin_nocturna: string;
  jornada_matutina_habilitada: boolean;
  hora_inicio_matutina: string;
  hora_fin_matutina: string;
  minutos_tolerancia_qr: number;
  minutos_anticipacion_checkin: number;
  duracion_minima_minutos: number;
  paso_minutos: number;
  microsoft_sso_habilitado: boolean;
}

export interface LoginResponse {
  token: string;
  usuario: Usuario;
  configuracion: ConfiguracionSistema;
  server_now: string;
}

export interface Piso {
  id: number;
  edificio: number;
  edificio_nombre: string;
  edificio_codigo: string;
  numero: number;
  nombre: string;
  subtitulo: string;
  orden: number;
}

export interface Edificio {
  id: number;
  codigo: string;
  nombre: string;
  descripcion: string;
  orden: number;
  activo: boolean;
  pisos: Piso[];
}

export interface TipoEquipamiento {
  id: number;
  nombre: string;
  icono: string;
  activo: boolean;
}

export interface AulaEquipamiento {
  id: number;
  tipo_equipamiento: number;
  nombre: string;
  icono: string;
  cantidad: number;
  estado: EstadoEquipamiento;
  estado_display: string;
  observacion: string;
}

export interface ReservaResumenAula {
  id: number;
  estado: EstadoReserva;
  hora_inicio: string;
  hora_fin: string;
  motivo: string;
  es_mia: boolean;
  docente_nombre: string;
  docente_email: string;
}

export interface Aula {
  id: number;
  piso: number;
  piso_nombre: string;
  piso_numero: number;
  edificio_id: number;
  edificio_nombre: string;
  edificio_codigo: string;
  codigo: string;
  nombre: string;
  tipo: TipoAula;
  tipo_display: string;
  capacidad: number;
  area_m2: string | null;
  qr_token: string;
  imagen: string | null;
  imagen_url: string | null;
  reservable: boolean;
  activa: boolean;
  en_mantenimiento: boolean;
  motivo_mantenimiento: string;
  observaciones: string;
  svg_id: string;
  equipamientos: AulaEquipamiento[];
  fallas_count: number;
  estado_visual?: EstadoVisualAula;
  reserva_actual?: ReservaResumenAula | null;
  reservas_hoy?: ReservaResumenAula[];
}

export interface MapaResumen {
  total: number;
  libres: number;
  reservadas: number;
  ocupadas: number;
  mantenimiento: number;
  con_fallas: number;
}

export interface MapaEstadoResponse {
  server_now: string;
  configuracion: ConfiguracionSistema;
  resumen: MapaResumen;
  aulas: Aula[];
}

export interface Reserva {
  id: number;
  aula: number;
  aula_codigo: string;
  aula_nombre: string;
  aula_tipo: TipoAula;
  piso_id: number;
  piso_nombre: string;
  edificio_id: number;
  edificio_nombre: string;
  docente: number;
  docente_nombre: string;
  docente_email: string;
  fecha: string;
  hora_inicio: string;
  hora_fin: string;
  hora_inicio_str: string;
  hora_fin_str: string;
  jornada: 'NOCTURNA' | 'MATUTINA';
  motivo: string;
  estado: EstadoReserva;
  estado_display: string;
  checkin_en: string | null;
  checkout_en: string | null;
  cancelado_en: string | null;
  creado_en: string;
  expires_at_iso: string | null;
  checkin_opens_at_iso: string | null;
  segundos_restantes_checkin: number | null;
  en_ventana_checkin: boolean;
  en_conteo_espera: boolean;
}

export interface MisReservasResponse {
  server_now: string;
  configuracion: ConfiguracionSistema;
  reserva_pendiente_checkin: Reserva | null;
  reserva_ocupada_actual: Reserva | null;
  activas: Reserva[];
  historial: Reserva[];
}

export interface ReporteResumen {
  total_reservas: number;
  confirmadas: number;
  pendientes: number;
  expiradas: number;
  canceladas: number;
  tasa_confirmacion: number;
  total_aulas_activas: number;
  aulas_mantenimiento: number;
  equipos_con_falla: number;
}
