import { CommonModule } from '@angular/common';
import { Component, EventEmitter, Input, Output } from '@angular/core';
import { Aula } from '../../models/reserva.models';

interface RectBox {
  x: number;
  y: number;
  w: number;
  h: number;
  label?: string;
}

interface SalaSlot {
  svgId: string;
  x: number;
  y: number;
  w: number;
  h: number;
  shortLabel: string;
}

interface PlanoConfig {
  pasillos: RectBox[];
  vacios: RectBox[];
  escaleras: RectBox[];
  noReservables: RectBox[];
  salas: SalaSlot[];
}

const PLANOS: Record<string, PlanoConfig> = {
  'DD-0': {
    pasillos: [
      { x: 175, y: 115, w: 430, h: 40 },
      { x: 175, y: 345, w: 430, h: 45 },
      { x: 175, y: 155, w: 45, h: 190 },
      { x: 560, y: 155, w: 45, h: 190 },
      { x: 320, y: 20, w: 55, h: 95, label: 'SALIDA' },
    ],
    vacios: [{ x: 220, y: 155, w: 340, h: 190, label: 'PATIO INTERIOR' }],
    escaleras: [{ x: 245, y: 390, w: 135, h: 105, label: 'Escaleras' }],
    noReservables: [
      { x: 175, y: 20, w: 145, h: 95, label: 'Marketing' },
      { x: 500, y: 20, w: 130, h: 135, label: 'Sala de Confort' },
      { x: 45, y: 155, w: 130, h: 130, label: 'Secretaría' },
      { x: 45, y: 285, w: 130, h: 105, label: 'Rectorado' },
      { x: 115, y: 390, w: 130, h: 105, label: 'Área Admin.' },
    ],
    salas: [
      { svgId: 'DD-PB-CC', x: 375, y: 20, w: 125, h: 95, shortLabel: 'Centro de Cómputo' },
      { svgId: 'DD-PB-C1', x: 605, y: 155, w: 170, h: 140, shortLabel: 'Lab. Cocina 1' },
      { svgId: 'DD-PB-C3', x: 605, y: 295, w: 170, h: 145, shortLabel: 'Lab. Cocina 3' },
      { svgId: 'DD-PB-C2', x: 380, y: 390, w: 225, h: 105, shortLabel: 'Lab. Cocina 2' },
    ],
  },
  'DD-1': {
    pasillos: [
      { x: 175, y: 115, w: 430, h: 40 },
      { x: 175, y: 335, w: 430, h: 45 },
      { x: 175, y: 155, w: 45, h: 180 },
      { x: 560, y: 155, w: 45, h: 180 },
    ],
    vacios: [{ x: 220, y: 155, w: 340, h: 180, label: 'PATIO / VACÍO' }],
    escaleras: [{ x: 305, y: 380, w: 115, h: 115, label: 'Escaleras' }],
    noReservables: [
      { x: 585, y: 20, w: 145, h: 135, label: 'Sala Profesores' },
      { x: 45, y: 135, w: 130, h: 140, label: 'Colecturía' },
      { x: 45, y: 275, w: 130, h: 140, label: 'Talento Humano' },
      { x: 175, y: 380, w: 130, h: 115, label: 'Bodega' },
    ],
    salas: [
      { svgId: 'DD-P1-A03', x: 115, y: 20, w: 120, h: 95, shortLabel: 'Aula 3' },
      { svgId: 'DD-P1-A04', x: 235, y: 20, w: 115, h: 95, shortLabel: 'Aula 4' },
      { svgId: 'DD-P1-A05', x: 350, y: 20, w: 115, h: 95, shortLabel: 'Aula 5' },
      { svgId: 'DD-P1-A06', x: 465, y: 20, w: 120, h: 95, shortLabel: 'Aula 6' },
      { svgId: 'DD-P1-A07', x: 605, y: 155, w: 150, h: 160, shortLabel: 'Aula 7' },
      { svgId: 'DD-P1-A01', x: 605, y: 315, w: 150, h: 150, shortLabel: 'Aula 1' },
      { svgId: 'DD-P1-A02', x: 420, y: 380, w: 185, h: 115, shortLabel: 'Aula 2' },
    ],
  },
  'DD-2': {
    pasillos: [
      { x: 175, y: 115, w: 430, h: 40 },
      { x: 175, y: 335, w: 430, h: 45 },
      { x: 175, y: 155, w: 45, h: 180 },
      { x: 560, y: 155, w: 45, h: 180 },
    ],
    vacios: [{ x: 220, y: 155, w: 340, h: 180, label: 'PATIO / VACÍO' }],
    escaleras: [{ x: 305, y: 380, w: 115, h: 115, label: 'Escaleras' }],
    noReservables: [],
    salas: [
      { svgId: 'DD-P2-A13', x: 105, y: 20, w: 120, h: 95, shortLabel: 'Aula 13' },
      { svgId: 'DD-P2-A14', x: 225, y: 20, w: 120, h: 95, shortLabel: 'Aula 14' },
      { svgId: 'DD-P2-A15', x: 345, y: 20, w: 120, h: 95, shortLabel: 'Aula 15' },
      { svgId: 'DD-P2-A16', x: 465, y: 20, w: 120, h: 95, shortLabel: 'Aula 16' },
      { svgId: 'DD-P2-A17', x: 585, y: 20, w: 145, h: 135, shortLabel: 'Aula 17' },
      { svgId: 'DD-P2-A18', x: 605, y: 155, w: 150, h: 160, shortLabel: 'Aula 18' },
      { svgId: 'DD-P2-A08', x: 605, y: 315, w: 150, h: 150, shortLabel: 'Aula 8' },
      { svgId: 'DD-P2-A09', x: 420, y: 380, w: 185, h: 115, shortLabel: 'Aula 9' },
      { svgId: 'DD-P2-A10', x: 175, y: 380, w: 130, h: 115, shortLabel: 'Aula 10' },
      { svgId: 'DD-P2-A12', x: 45, y: 135, w: 130, h: 140, shortLabel: 'Aula 12' },
      { svgId: 'DD-P2-A11', x: 45, y: 275, w: 130, h: 140, shortLabel: 'Aula 11' },
    ],
  },
  'DD-3': {
    pasillos: [{ x: 210, y: 305, w: 325, h: 65, label: 'Pasillo' }],
    vacios: [
      { x: 110, y: 20, w: 600, h: 85, label: 'CUBIERTA / TECHO' },
      { x: 315, y: 135, w: 220, h: 170, label: 'ZONA CENTRAL' },
    ],
    escaleras: [{ x: 315, y: 370, w: 105, h: 105, label: 'Escaleras' }],
    noReservables: [
      { x: 195, y: 370, w: 120, h: 105, label: 'Baños M / F' },
      { x: 420, y: 370, w: 115, h: 105, label: 'Bienestar Est.' },
    ],
    salas: [
      { svgId: 'DD-P3-BIB', x: 110, y: 105, w: 205, h: 265, shortLabel: 'Biblioteca (13 cubículos)' },
      { svgId: 'DD-P3-AUD', x: 535, y: 105, w: 175, h: 370, shortLabel: 'Auditorio' },
    ],
  },
  'ST-0': {
    pasillos: [
      { x: 235, y: 220, w: 520, h: 70 },
      { x: 375, y: 290, w: 80, h: 185, label: 'SALIDA' },
    ],
    vacios: [],
    escaleras: [{ x: 165, y: 225, w: 70, h: 65, label: 'Esc.' }],
    noReservables: [
      { x: 505, y: 80, w: 135, h: 140, label: 'Coordinaciones' },
      { x: 640, y: 145, w: 115, h: 75, label: 'Almacén' },
      { x: 120, y: 290, w: 255, h: 170, label: 'Almacén' },
      { x: 455, y: 290, w: 150, h: 170, label: 'Almacén' },
      { x: 605, y: 290, w: 140, h: 170, label: 'Almacén' },
    ],
    salas: [
      { svgId: 'ST-PB-A15', x: 90, y: 75, w: 145, h: 150, shortLabel: 'Aula 15' },
      { svgId: 'ST-PB-A16', x: 235, y: 80, w: 135, h: 140, shortLabel: 'Aula 16' },
      { svgId: 'ST-PB-A17', x: 370, y: 80, w: 135, h: 140, shortLabel: 'Aula 17' },
    ],
  },
  'ST-1': {
    pasillos: [{ x: 185, y: 185, w: 375, h: 140 }],
    vacios: [{ x: 285, y: 228, w: 195, h: 52, label: 'VACÍO CENTRAL' }],
    escaleras: [{ x: 145, y: 220, w: 65, h: 70, label: 'Esc.' }],
    noReservables: [{ x: 360, y: 40, w: 90, h: 35, label: 'Servidor' }],
    salas: [
      { svgId: 'ST-P1-A01', x: 70, y: 40, w: 145, h: 180, shortLabel: 'Aula 1' },
      { svgId: 'ST-P1-PC1', x: 215, y: 75, w: 115, h: 110, shortLabel: 'Lab. PC1' },
      { svgId: 'ST-P1-RED', x: 330, y: 75, w: 115, h: 110, shortLabel: 'Lab. Redes' },
      { svgId: 'ST-P1-PC2', x: 445, y: 75, w: 115, h: 110, shortLabel: 'Lab. PC2' },
      { svgId: 'ST-P1-DG', x: 560, y: 135, w: 170, h: 165, shortLabel: 'Lab. Diseño Gráf.' },
      { svgId: 'ST-P1-MAC', x: 560, y: 300, w: 170, h: 175, shortLabel: 'Lab. MAC' },
      { svgId: 'ST-P1-AV', x: 70, y: 325, w: 145, h: 150, shortLabel: 'Lab. Audiovisual' },
      { svgId: 'ST-P1-A13', x: 215, y: 325, w: 115, h: 150, shortLabel: 'Aula 13' },
      { svgId: 'ST-P1-A02', x: 330, y: 325, w: 115, h: 150, shortLabel: 'Aula 2' },
      { svgId: 'ST-P1-A14', x: 445, y: 325, w: 115, h: 150, shortLabel: 'Aula 14' },
    ],
  },
  'ST-2': {
    pasillos: [{ x: 185, y: 185, w: 375, h: 140 }],
    vacios: [{ x: 285, y: 228, w: 195, h: 52, label: 'VACÍO CENTRAL' }],
    escaleras: [{ x: 145, y: 220, w: 65, h: 70, label: 'Esc.' }],
    noReservables: [],
    salas: [
      { svgId: 'ST-P2-A03', x: 70, y: 40, w: 145, h: 180, shortLabel: 'Aula 3' },
      { svgId: 'ST-P2-A04', x: 215, y: 75, w: 115, h: 110, shortLabel: 'Aula 4' },
      { svgId: 'ST-P2-A05', x: 330, y: 75, w: 115, h: 110, shortLabel: 'Aula 5' },
      { svgId: 'ST-P2-A06', x: 445, y: 75, w: 115, h: 110, shortLabel: 'Aula 6' },
      { svgId: 'ST-P2-A07', x: 560, y: 135, w: 170, h: 165, shortLabel: 'Aula 7' },
      { svgId: 'ST-P2-A08', x: 560, y: 300, w: 170, h: 175, shortLabel: 'Aula 8' },
      { svgId: 'ST-P2-A12', x: 70, y: 325, w: 145, h: 150, shortLabel: 'Aula 12' },
      { svgId: 'ST-P2-A11', x: 215, y: 325, w: 115, h: 150, shortLabel: 'Aula 11' },
      { svgId: 'ST-P2-A10', x: 330, y: 325, w: 115, h: 150, shortLabel: 'Aula 10' },
      { svgId: 'ST-P2-A09', x: 445, y: 325, w: 115, h: 150, shortLabel: 'Aula 9' },
    ],
  },
};

@Component({
  selector: 'app-mapa-svg',
  standalone: true,
  imports: [CommonModule],
  templateUrl: './mapa-svg.html',
  styleUrl: './mapa-svg.scss',
})
export class MapaSvgComponent {
  @Input() edificioCodigo = 'DD';
  @Input() pisoNumero = 0;
  @Input() aulas: Aula[] = [];
  @Input() aulasVisiblesIds: Set<number> | null = null;
  @Input() aulaSeleccionadaId: number | null = null;
  @Output() seleccionarAula = new EventEmitter<Aula>();

  get planoKey(): string {
    return `${this.edificioCodigo}-${this.pisoNumero}`;
  }

  get plano(): PlanoConfig | null {
    return PLANOS[this.planoKey] ?? null;
  }

  aulaPorSvgId(svgId: string): Aula | undefined {
    return this.aulas.find((a) => a.svg_id === svgId);
  }

  get aulasAdicionales(): Aula[] {
    const plan = this.plano;
    const mappedIds = new Set(plan ? plan.salas.map((s) => s.svgId) : []);
    return this.aulas.filter((a) => !a.svg_id || !mappedIds.has(a.svg_id));
  }

  estaFiltradaFuera(aula?: Aula): boolean {
    if (!aula || !this.aulasVisiblesIds) return false;
    return !this.aulasVisiblesIds.has(aula.id);
  }

  claseEstado(aula?: Aula): string {
    if (!aula) return 'NO_RESERVABLE';
    return aula.estado_visual || 'LIBRE';
  }

  textoEstadoCorto(aula?: Aula): string {
    if (!aula) return 'No disponible';
    switch (aula.estado_visual) {
      case 'LIBRE':
        return 'Libre';
      case 'RESERVADA':
        return 'Reservada';
      case 'OCUPADA':
        return 'Ocupada';
      case 'MANTENIMIENTO':
        return 'Mantenimiento';
      default:
        return 'Inactiva';
    }
  }

  onClickSala(aula?: Aula): void {
    if (aula) {
      this.seleccionarAula.emit(aula);
    }
  }
}
