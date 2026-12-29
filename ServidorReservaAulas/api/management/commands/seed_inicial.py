from datetime import time
from decimal import Decimal
from django.core.management.base import BaseCommand

from api.models import (
    Aula,
    AulaEquipamiento,
    ConfiguracionSistema,
    Edificio,
    Piso,
    TipoEquipamiento,
    Usuario,
)


class Command(BaseCommand):
    help = 'Carga inicial idempotente de edificios, pisos, aulas reales, equipamientos y usuarios de prueba.'

    def handle(self, *args, **options):
        # 1. Configuracion del sistema
        config = ConfiguracionSistema.get_solo()
        config.hora_inicio_nocturna = time(15, 0)
        config.hora_fin_nocturna = time(22, 0)
        config.minutos_tolerancia_qr = 15
        config.minutos_anticipacion_checkin = 10
        config.save()

        # 2. Catalogo de equipamientos (sin aire acondicionado)
        tipos_data = [
            ('Televisor', 'tv'),
            ('Proyector', 'videocam'),
            ('Cable HDMI', 'settings_input_hdmi'),
            ('Cable VGA', 'settings_input_component'),
            ('Pizarra acrílica', 'draw'),
            ('Computadoras', 'computer'),
            ('Parlantes / Audio', 'speaker'),
            ('Micrófono', 'mic'),
            ('Extensión eléctrica', 'electrical_services'),
            ('Iluminación', 'lightbulb'),
            ('Mesones de cocina', 'countertops'),
            ('Hornos / Estufas', 'outdoor_grill'),
        ]
        tipos = {}
        for nombre, icono in tipos_data:
            obj, _ = TipoEquipamiento.objects.update_or_create(
                nombre=nombre,
                defaults={'icono': icono, 'activo': True},
            )
            tipos[nombre] = obj

        # 3. Edificios y pisos
        dd, _ = Edificio.objects.update_or_create(
            codigo='DD',
            defaults={
                'nombre': 'Edificio Don Daniel',
                'descripcion': 'Sede Don Daniel — Laboratorios de Cocina, Centro de Cómputo, Aulas, Auditorio y Biblioteca.',
                'orden': 1,
                'activo': True,
            },
        )
        st, _ = Edificio.objects.update_or_create(
            codigo='ST',
            defaults={
                'nombre': 'Edificio Status',
                'descripcion': 'Sede Status — Laboratorios de Informática, Diseño, Redes, Audiovisual y Aulas.',
                'orden': 2,
                'activo': True,
            },
        )

        pisos_def = [
            (dd, 0, 'Planta Baja', 'Planta Baja', 0),
            (dd, 1, 'Piso 1', 'Primera Planta Alta', 1),
            (dd, 2, 'Piso 2', 'Segunda Planta Alta', 2),
            (dd, 3, 'Piso 3', 'Tercera Planta Alta', 3),
            (st, 0, 'Planta Baja', 'Planta Baja', 0),
            (st, 1, 'Piso 1', 'Primera Planta Alta', 1),
            (st, 2, 'Piso 2', 'Segunda Planta Alta', 2),
        ]
        pisos = {}
        for edif, num, nombre, sub, orden in pisos_def:
            piso, _ = Piso.objects.update_or_create(
                edificio=edif,
                numero=num,
                defaults={'nombre': nombre, 'subtitulo': sub, 'orden': orden},
            )
            pisos[(edif.codigo, num)] = piso

        # 4. Aulas y espacios reales (sin sobrescribir qr_token)
        aulas_def = [
            # --- Don Daniel: Planta Baja ---
            ('DD', 0, 'DD-LAB-CC', 'Centro de Cómputo', 'LABORATORIO', 30, '53.0', 'DD-PB-CC', 'Laboratorio equipado con estaciones de cómputo.'),
            ('DD', 0, 'DD-LAB-C1', 'Laboratorio de Cocina 1', 'LABORATORIO', 20, '42.0', 'DD-PB-C1', 'Laboratorio práctico de gastronomía y cocina.'),
            ('DD', 0, 'DD-LAB-C2', 'Laboratorio de Cocina 2', 'LABORATORIO', 20, '42.0', 'DD-PB-C2', 'Laboratorio práctico de gastronomía y cocina.'),
            ('DD', 0, 'DD-LAB-C3', 'Laboratorio de Cocina 3', 'LABORATORIO', 18, '38.0', 'DD-PB-C3', 'Laboratorio práctico de cocina y pastelería.'),

            # --- Don Daniel: Piso 1 ---
            ('DD', 1, 'DD-A01', 'Aula 1', 'AULA', 30, '38.0', 'DD-P1-A01', ''),
            ('DD', 1, 'DD-A02', 'Aula 2', 'AULA', 35, '45.0', 'DD-P1-A02', ''),
            ('DD', 1, 'DD-A03', 'Aula 3', 'AULA', 40, '53.0', 'DD-P1-A03', ''),
            ('DD', 1, 'DD-A04', 'Aula 4', 'AULA', 32, '41.0', 'DD-P1-A04', ''),
            ('DD', 1, 'DD-A05', 'Aula 5', 'AULA', 38, '48.0', 'DD-P1-A05', ''),
            ('DD', 1, 'DD-A06', 'Aula 6', 'AULA', 38, '48.0', 'DD-P1-A06', ''),
            ('DD', 1, 'DD-A07', 'Aula 7', 'AULA', 34, '42.0', 'DD-P1-A07', ''),

            # --- Don Daniel: Piso 2 ---
            ('DD', 2, 'DD-A08', 'Aula 8', 'AULA', 30, '38.0', 'DD-P2-A08', ''),
            ('DD', 2, 'DD-A09', 'Aula 9', 'AULA', 35, '45.0', 'DD-P2-A09', ''),
            ('DD', 2, 'DD-A10', 'Aula 10', 'AULA', 35, '45.0', 'DD-P2-A10', ''),
            ('DD', 2, 'DD-A11', 'Aula 11', 'AULA', 28, '36.0', 'DD-P2-A11', ''),
            ('DD', 2, 'DD-A12', 'Aula 12', 'AULA', 32, '40.0', 'DD-P2-A12', ''),
            ('DD', 2, 'DD-A13', 'Aula 13', 'AULA', 40, '53.0', 'DD-P2-A13', ''),
            ('DD', 2, 'DD-A14', 'Aula 14', 'AULA', 32, '41.0', 'DD-P2-A14', ''),
            ('DD', 2, 'DD-A15', 'Aula 15', 'AULA', 38, '48.0', 'DD-P2-A15', ''),
            ('DD', 2, 'DD-A16', 'Aula 16', 'AULA', 38, '48.0', 'DD-P2-A16', ''),
            ('DD', 2, 'DD-A17', 'Aula 17', 'AULA', 45, '60.0', 'DD-P2-A17', ''),
            ('DD', 2, 'DD-A18', 'Aula 18', 'AULA', 34, '42.0', 'DD-P2-A18', ''),

            # --- Don Daniel: Piso 3 ---
            ('DD', 3, 'DD-AUD', 'Auditorio', 'AUDITORIO', 120, '140.0', 'DD-P3-AUD', 'Auditorio institucional para charlas, defensas y eventos.'),
            ('DD', 3, 'DD-BIB', 'Biblioteca', 'BIBLIOTECA', 45, '145.0', 'DD-P3-BIB', 'Biblioteca completa (cuenta con 13 cubículos de estudio).'),

            # --- Status: Planta Baja ---
            ('ST', 0, 'ST-A15', 'Aula 15', 'AULA', 28, '35.0', 'ST-PB-A15', ''),
            ('ST', 0, 'ST-A16', 'Aula 16', 'AULA', 25, '30.0', 'ST-PB-A16', ''),
            ('ST', 0, 'ST-A17', 'Aula 17', 'AULA', 24, '28.0', 'ST-PB-A17', ''),

            # --- Status: Piso 1 ---
            ('ST', 1, 'ST-A01', 'Aula 1', 'AULA', 40, '51.0', 'ST-P1-A01', ''),
            ('ST', 1, 'ST-A02', 'Aula 2', 'AULA', 26, '30.0', 'ST-P1-A02', ''),
            ('ST', 1, 'ST-A13', 'Aula 13', 'AULA', 28, '34.0', 'ST-P1-A13', ''),
            ('ST', 1, 'ST-A14', 'Aula 14', 'AULA', 28, '33.0', 'ST-P1-A14', ''),
            ('ST', 1, 'ST-LAB-PC1', 'Lab. Informática PC1', 'LABORATORIO', 24, '27.0', 'ST-P1-PC1', ''),
            ('ST', 1, 'ST-LAB-RED', 'Lab. de Redes', 'LABORATORIO', 22, '25.0', 'ST-P1-RED', ''),
            ('ST', 1, 'ST-LAB-PC2', 'Lab. Informática PC2', 'LABORATORIO', 24, '29.0', 'ST-P1-PC2', ''),
            ('ST', 1, 'ST-LAB-DG', 'Lab. PC 3 Diseño Gráfico', 'LABORATORIO', 20, '21.0', 'ST-P1-DG', ''),
            ('ST', 1, 'ST-LAB-MAC', 'Lab. MAC', 'LABORATORIO', 25, '36.0', 'ST-P1-MAC', ''),
            ('ST', 1, 'ST-LAB-AV', 'Lab. Audiovisual', 'LABORATORIO', 35, '50.0', 'ST-P1-AV', ''),

            # --- Status: Piso 2 ---
            ('ST', 2, 'ST-A03', 'Aula 3', 'AULA', 42, '61.0', 'ST-P2-A03', ''),
            ('ST', 2, 'ST-A04', 'Aula 4', 'AULA', 24, '27.0', 'ST-P2-A04', ''),
            ('ST', 2, 'ST-A05', 'Aula 5', 'AULA', 22, '25.0', 'ST-P2-A05', ''),
            ('ST', 2, 'ST-A06', 'Aula 6', 'AULA', 25, '29.0', 'ST-P2-A06', ''),
            ('ST', 2, 'ST-A07', 'Aula 7', 'AULA', 20, '21.0', 'ST-P2-A07', ''),
            ('ST', 2, 'ST-A08', 'Aula 8', 'AULA', 28, '36.0', 'ST-P2-A08', ''),
            ('ST', 2, 'ST-A09', 'Aula 9', 'AULA', 28, '33.0', 'ST-P2-A09', ''),
            ('ST', 2, 'ST-A10', 'Aula 10', 'AULA', 26, '30.0', 'ST-P2-A10', ''),
            ('ST', 2, 'ST-A11', 'Aula 11', 'AULA', 28, '34.0', 'ST-P2-A11', ''),
            ('ST', 2, 'ST-A12', 'Aula 12', 'AULA', 36, '50.0', 'ST-P2-A12', ''),
        ]

        aulas_objs = {}
        for ed_cod, piso_num, codigo, nombre, tipo, cap, area, svg_id, obs in aulas_def:
            piso = pisos[(ed_cod, piso_num)]
            aula, created = Aula.objects.get_or_create(
                codigo=codigo,
                defaults={
                    'piso': piso,
                    'nombre': nombre,
                    'tipo': tipo,
                    'capacidad': cap,
                    'area_m2': Decimal(area),
                    'svg_id': svg_id,
                    'observaciones': obs,
                    'reservable': True,
                    'activa': True,
                },
            )
            if not created:
                # Actualizar estructura sin tocar qr_token ni imagen personalizada
                aula.piso = piso
                aula.nombre = nombre
                aula.tipo = tipo
                aula.svg_id = svg_id
                if not aula.area_m2:
                    aula.area_m2 = Decimal(area)
                aula.save()
            aulas_objs[codigo] = aula

        # 5. Asignar equipamiento base inicial si el aula aun no tiene registros
        for codigo, aula in aulas_objs.items():
            if aula.equipamientos.exists():
                continue
            if 'LAB-C' in codigo:
                base = [('Mesones de cocina', 4), ('Hornos / Estufas', 4), ('Pizarra acrílica', 1), ('Iluminación', 6)]
            elif aula.tipo == 'LABORATORIO':
                base = [('Computadoras', 22), ('Proyector', 1), ('Cable HDMI', 1), ('Pizarra acrílica', 1), ('Iluminación', 4)]
            elif aula.tipo == 'AUDITORIO':
                base = [('Proyector', 1), ('Parlantes / Audio', 4), ('Micrófono', 3), ('Cable HDMI', 2), ('Iluminación', 8)]
            elif aula.tipo == 'BIBLIOTECA':
                base = [('Computadoras', 8), ('Iluminación', 8), ('Extensión eléctrica', 4)]
            else:
                base = [('Televisor', 1), ('Cable HDMI', 1), ('Pizarra acrílica', 1), ('Iluminación', 4)]

            for nombre_eq, cant in base:
                AulaEquipamiento.objects.create(
                    aula=aula,
                    tipo_equipamiento=tipos[nombre_eq],
                    cantidad=cant,
                    estado='OPERATIVO',
                )

        # Ejemplo de fallas reportadas para demostracion visual (solo si esta operativo)
        eq_ejemplo = AulaEquipamiento.objects.filter(
            aula__codigo='DD-A02', tipo_equipamiento__nombre='Iluminación', estado='OPERATIVO'
        ).first()
        if eq_ejemplo and not eq_ejemplo.observacion:
            eq_ejemplo.estado = 'FALLA'
            eq_ejemplo.observacion = 'Dos lámparas no encienden'
            eq_ejemplo.save(update_fields=['estado', 'observacion'])

        # 6. Usuarios de prueba
        usuarios_def = [
            ('admin@ists.edu.ec', 'Admin', 'Sistema', 'ADMIN', '0100000001', 'TICs / Administración', True),
            ('docente1@ists.edu.ec', 'María Fernanda', 'López', 'DOCENTE', '0100000002', 'Desarrollo de Software', False),
            ('docente2@ists.edu.ec', 'Carlos Andrés', 'Mendoza', 'DOCENTE', '0100000003', 'Gastronomía', False),
            ('docente3@ists.edu.ec', 'Diana Carolina', 'Paredes', 'DOCENTE', '0100000004', 'Diseño Gráfico', False),
            ('administ@ists.edu.ec', 'Luis Alberto', 'Herrera', 'ADMINISTRATIVO', '0100000005', 'Secretaría Académica', False),
        ]
        for email, nombre, apellido, rol, cedula, depto, is_super in usuarios_def:
            user, created = Usuario.objects.get_or_create(
                email=email,
                defaults={
                    'username': email,
                    'first_name': nombre,
                    'last_name': apellido,
                    'rol': rol,
                    'cedula': cedula,
                    'departamento': depto,
                    'is_staff': is_super,
                    'is_superuser': is_super,
                    'is_active': True,
                },
            )
            if created:
                user.set_password('123456')
                user.save()

        self.stdout.write(
            self.style.SUCCESS(
                f'Seed completado: {Edificio.objects.count()} edificios, '
                f'{Piso.objects.count()} pisos, {Aula.objects.count()} espacios, '
                f'{TipoEquipamiento.objects.count()} tipos de equipamiento, '
                f'{Usuario.objects.count()} usuarios.'
            )
        )
