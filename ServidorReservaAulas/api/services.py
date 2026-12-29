import os
import re
import uuid
from datetime import datetime, timedelta
from django.core.files.storage import default_storage
from django.db import transaction
from django.utils import timezone
from PIL import Image, UnidentifiedImageError

from .models import Aula, ConfiguracionSistema, Reserva, Usuario

ALLOWED_IMAGE_EXTENSIONS = {'.jpg', '.jpeg', '.png', '.webp'}
ALLOWED_IMAGE_CONTENT_TYPES = {'image/jpeg', 'image/png', 'image/webp'}
MAX_IMAGE_SIZE_BYTES = 5 * 1024 * 1024  # 5 MB

UUID_REGEX = re.compile(
    r'[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}'
)


class ReservaError(Exception):
    def __init__(self, detail: str, status_code: int = 400, code: str = 'reserva_error'):
        super().__init__(detail)
        self.detail = detail
        self.status_code = status_code
        self.code = code


def extraer_uuid_qr(raw_value: str) -> uuid.UUID:
    if not raw_value or not isinstance(raw_value, str):
        raise ReservaError('El código QR está vacío o es inválido.', status_code=400, code='qr_invalido')
    match = UUID_REGEX.search(raw_value.strip())
    if not match:
        raise ReservaError('No se reconoció un identificador QR válido de aula.', status_code=400, code='qr_invalido')
    try:
        return uuid.UUID(match.group(0))
    except ValueError as exc:
        raise ReservaError('El formato del token QR no es válido.', status_code=400, code='qr_invalido') from exc


def make_local_aware(fecha, hora):
    tz = timezone.get_current_timezone()
    naive = datetime.combine(fecha, hora)
    if timezone.is_naive(naive):
        return timezone.make_aware(naive, tz)
    return naive.astimezone(tz)


def sincronizar_estados_reservas():
    """
    Expira reservas en estado RESERVADA que superaron los minutos de tolerancia sin check-in QR,
    y finaliza reservas OCUPADA cuyo horario ya concluyó.
    """
    config = ConfiguracionSistema.get_solo()
    now = timezone.localtime()
    hoy = now.date()
    hora_actual = now.time()

    # 1. Expirar reservas de días pasados
    expiradas_pasadas = Reserva.objects.filter(
        estado='RESERVADA',
        fecha__lt=hoy,
    ).update(estado='EXPIRADA')

    # 2. Expirar reservas de hoy que pasaron su ventana de tolerancia
    pendientes_hoy = list(
        Reserva.objects.filter(estado='RESERVADA', fecha=hoy).only('id', 'fecha', 'hora_inicio')
    )
    ids_expirar = []
    tolerancia = timedelta(minutes=config.minutos_tolerancia_qr)
    for res in pendientes_hoy:
        limite = make_local_aware(res.fecha, res.hora_inicio) + tolerancia
        if now >= limite:
            ids_expirar.append(res.id)

    expiradas_hoy = 0
    if ids_expirar:
        expiradas_hoy = Reserva.objects.filter(id__in=ids_expirar, estado='RESERVADA').update(
            estado='EXPIRADA'
        )

    # 3. Finalizar reservas OCUPADA cuyo horario ya concluyó
    finalizadas_pasadas = Reserva.objects.filter(
        estado='OCUPADA',
        fecha__lt=hoy,
    ).update(estado='FINALIZADA', checkout_en=now)

    finalizadas_hoy = Reserva.objects.filter(
        estado='OCUPADA',
        fecha=hoy,
        hora_fin__lte=hora_actual,
    ).update(estado='FINALIZADA', checkout_en=now)

    return {
        'expiradas': expiradas_pasadas + expiradas_hoy,
        'finalizadas': finalizadas_pasadas + finalizadas_hoy,
    }


def validar_imagen_aula(archivo):
    if archivo is None:
        return
    ext = os.path.splitext(getattr(archivo, 'name', '') or '')[1].lower()
    if ext not in ALLOWED_IMAGE_EXTENSIONS:
        raise ReservaError(
            'Formato de imagen no permitido. Usa únicamente JPG, PNG o WEBP.',
            status_code=400,
        )
    content_type = getattr(archivo, 'content_type', '') or ''
    if content_type and content_type.lower() not in ALLOWED_IMAGE_CONTENT_TYPES:
        raise ReservaError(
            'Tipo de archivo no permitido. Sube una imagen JPG, PNG o WEBP válida.',
            status_code=400,
        )
    if archivo.size > MAX_IMAGE_SIZE_BYTES:
        raise ReservaError(
            'La imagen supera el tamaño máximo permitido de 5 MB.',
            status_code=400,
        )
    try:
        pos = archivo.tell()
        img = Image.open(archivo)
        img.verify()
        archivo.seek(pos)
    except (UnidentifiedImageError, Exception) as exc:
        raise ReservaError(
            'El archivo subido no es una imagen válida o está corrupto.',
            status_code=400,
        ) from exc


def eliminar_archivo_si_existe(file_field):
    if file_field and getattr(file_field, 'name', None):
        name = file_field.name
        if default_storage.exists(name):
            default_storage.delete(name)


def _minutos_desde_medianoche(hora) -> int:
    return hora.hour * 60 + hora.minute


def crear_reserva_segura(
    *,
    docente_id: int,
    aula_id: int,
    hora_inicio,
    hora_fin,
    jornada: str = 'NOCTURNA',
    motivo: str = '',
    fecha=None,
) -> Reserva:
    config = ConfiguracionSistema.get_solo()
    now = timezone.localtime()
    hoy = now.date()

    if fecha is not None and fecha != hoy:
        raise ReservaError(
            'Las reservas solo se pueden realizar para el día de hoy.',
            status_code=400,
            code='fecha_no_permitida',
        )

    jornada = (jornada or 'NOCTURNA').upper()
    if jornada not in ('NOCTURNA', 'MATUTINA'):
        raise ReservaError('Jornada no válida.', status_code=400)

    if jornada == 'MATUTINA' and not config.jornada_matutina_habilitada:
        raise ReservaError(
            'La jornada matutina aún no está habilitada. Solo está disponible la jornada nocturna.',
            status_code=400,
            code='jornada_no_habilitada',
        )

    r_inicio = config.hora_inicio_nocturna if jornada == 'NOCTURNA' else config.hora_inicio_matutina
    r_fin = config.hora_fin_nocturna if jornada == 'NOCTURNA' else config.hora_fin_matutina

    if hora_fin <= hora_inicio:
        raise ReservaError(
            'La hora de fin debe ser posterior a la hora de inicio.',
            status_code=400,
        )

    if hora_inicio < r_inicio or hora_fin > r_fin:
        raise ReservaError(
            f'El horario debe estar dentro de la jornada {jornada.lower()} '
            f'({r_inicio.strftime("%H:%M")} a {r_fin.strftime("%H:%M")}).',
            status_code=400,
            code='fuera_de_horario',
        )

    paso = max(1, config.paso_minutos)
    m_ini = _minutos_desde_medianoche(hora_inicio)
    m_fin = _minutos_desde_medianoche(hora_fin)
    duracion = m_fin - m_ini

    if m_ini % paso != 0 or m_fin % paso != 0:
        raise ReservaError(
            f'Las horas deben seleccionarse en intervalos de {paso} minutos (ej. :00 o :30).',
            status_code=400,
        )

    if duracion < config.duracion_minima_minutos:
        raise ReservaError(
            f'La duración mínima de una reserva es de {config.duracion_minima_minutos} minutos.',
            status_code=400,
        )

    if duracion > 420:
        raise ReservaError(
            'La duración máxima por reserva es de 7 horas.',
            status_code=400,
        )

    inicio_dt = make_local_aware(hoy, hora_inicio)
    limite_checkin = inicio_dt + timedelta(minutes=config.minutos_tolerancia_qr)
    if now >= limite_checkin:
        raise ReservaError(
            'La ventana de check-in para esa hora de inicio ya expiró. Elige una hora posterior.',
            status_code=400,
            code='ventana_expirada',
        )

    with transaction.atomic():
        try:
            aula = Aula.objects.select_for_update().get(pk=aula_id)
        except Aula.DoesNotExist as exc:
            raise ReservaError('El aula seleccionada no existe.', status_code=404) from exc

        try:
            docente = Usuario.objects.select_for_update().get(pk=docente_id)
        except Usuario.DoesNotExist as exc:
            raise ReservaError('El docente no existe.', status_code=404) from exc

        sincronizar_estados_reservas()

        if not docente.is_active or docente.rol != 'DOCENTE':
            raise ReservaError(
                'Solo las cuentas activas con rol Docente pueden reservar aulas.',
                status_code=403,
            )

        if not aula.activa:
            raise ReservaError('Esta aula se encuentra deshabilitada.', status_code=400)
        if not aula.reservable:
            raise ReservaError('Este espacio no está habilitado para reservas.', status_code=400)
        if aula.en_mantenimiento:
            msg = 'Esta aula se encuentra en mantenimiento y no puede reservarse.'
            if aula.motivo_mantenimiento:
                msg = f'{msg} Motivo: {aula.motivo_mantenimiento}'
            raise ReservaError(msg, status_code=400)

        conflicto_aula = (
            Reserva.objects.filter(
                aula=aula,
                fecha=hoy,
                estado__in=['RESERVADA', 'OCUPADA'],
                hora_inicio__lt=hora_fin,
                hora_fin__gt=hora_inicio,
            )
            .select_related('docente')
            .first()
        )
        if conflicto_aula:
            raise ReservaError(
                f'El aula {aula.codigo} ya fue reservada o está ocupada en ese horario '
                f'({conflicto_aula.hora_inicio.strftime("%H:%M")} - '
                f'{conflicto_aula.hora_fin.strftime("%H:%M")}). Por favor elige otra aula u horario.',
                status_code=409,
                code='aula_ya_reservada',
            )

        conflicto_docente = (
            Reserva.objects.filter(
                docente=docente,
                fecha=hoy,
                estado__in=['RESERVADA', 'OCUPADA'],
                hora_inicio__lt=hora_fin,
                hora_fin__gt=hora_inicio,
            )
            .select_related('aula')
            .first()
        )
        if conflicto_docente:
            raise ReservaError(
                f'Ya tienes otra reserva activa que se cruza con ese horario '
                f'({conflicto_docente.aula.codigo} de '
                f'{conflicto_docente.hora_inicio.strftime("%H:%M")} a '
                f'{conflicto_docente.hora_fin.strftime("%H:%M")}).',
                status_code=409,
                code='docente_con_reserva_cruzada',
            )

        reserva = Reserva.objects.create(
            aula=aula,
            docente=docente,
            fecha=hoy,
            hora_inicio=hora_inicio,
            hora_fin=hora_fin,
            jornada=jornada,
            motivo=(motivo or '').strip()[:200],
            estado='RESERVADA',
        )
        return reserva


def realizar_checkin_qr(*, docente: Usuario, raw_qr_token: str):
    token_uuid = extraer_uuid_qr(raw_qr_token)
    config = ConfiguracionSistema.get_solo()
    now = timezone.localtime()
    hoy = now.date()

    with transaction.atomic():
        sincronizar_estados_reservas()

        try:
            aula = Aula.objects.select_for_update().select_related('piso', 'piso__edificio').get(qr_token=token_uuid)
        except Aula.DoesNotExist as exc:
            raise ReservaError(
                'El código QR escaneado no corresponde a ninguna aula registrada.',
                status_code=404,
                code='aula_no_encontrada',
            ) from exc

        if not aula.activa or aula.en_mantenimiento:
            raise ReservaError(
                f'El aula {aula.codigo} no está habilitada actualmente.',
                status_code=400,
            )

        # Idempotencia: si ya esta ocupada por el mismo docente ahora mismo
        ya_ocupada = Reserva.objects.filter(
            aula=aula,
            docente=docente,
            fecha=hoy,
            estado='OCUPADA',
            hora_fin__gt=now.time(),
        ).first()
        if ya_ocupada:
            return ya_ocupada, True, f'El aula {aula.nombre} ya se encuentra ocupada por ti.'

        reservas_docente = list(
            Reserva.objects.filter(
                aula=aula,
                docente=docente,
                fecha=hoy,
                estado='RESERVADA',
            ).order_by('hora_inicio')
        )

        anticipacion = timedelta(minutes=config.minutos_anticipacion_checkin)
        tolerancia = timedelta(minutes=config.minutos_tolerancia_qr)

        for res in reservas_docente:
            inicio_dt = make_local_aware(res.fecha, res.hora_inicio)
            abre_dt = inicio_dt - anticipacion
            expira_dt = inicio_dt + tolerancia
            if abre_dt <= now < expira_dt:
                res.estado = 'OCUPADA'
                res.checkin_en = now
                res.save(update_fields=['estado', 'checkin_en'])
                return res, False, f'Check-in exitoso. El aula {aula.nombre} está ahora ocupada.'

        if reservas_docente:
            proxima = reservas_docente[0]
            abre_dt = make_local_aware(proxima.fecha, proxima.hora_inicio) - anticipacion
            raise ReservaError(
                f'Tu reserva en {aula.nombre} inicia a las {proxima.hora_inicio.strftime("%H:%M")}. '
                f'Podrás escanear el QR desde las {abre_dt.strftime("%H:%M")}.',
                status_code=400,
                code='checkin_temprano',
            )

        expirada_reciente = (
            Reserva.objects.filter(
                aula=aula,
                docente=docente,
                fecha=hoy,
                estado='EXPIRADA',
            )
            .order_by('-hora_inicio')
            .first()
        )
        if expirada_reciente:
            limite = make_local_aware(expirada_reciente.fecha, expirada_reciente.hora_inicio) + tolerancia
            if now - limite <= timedelta(hours=2):
                raise ReservaError(
                    f'El tiempo de espera de {config.minutos_tolerancia_qr} minutos para tu reserva de las '
                    f'{expirada_reciente.hora_inicio.strftime("%H:%M")} expiró y el aula volvió a quedar libre.',
                    status_code=400,
                    code='reserva_expirada',
                )

        # Verificar si pertenece a otro docente en este momento
        otra_vigente = (
            Reserva.objects.filter(
                aula=aula,
                fecha=hoy,
                estado__in=['RESERVADA', 'OCUPADA'],
            )
            .exclude(docente=docente)
            .order_by('hora_inicio')
            .first()
        )
        if otra_vigente:
            inicio_dt = make_local_aware(otra_vigente.fecha, otra_vigente.hora_inicio)
            if (inicio_dt - anticipacion) <= now and otra_vigente.hora_fin > now.time():
                raise ReservaError(
                    f'Esta aula tiene una reserva activa perteneciente a otro docente '
                    f'({otra_vigente.hora_inicio.strftime("%H:%M")} - '
                    f'{otra_vigente.hora_fin.strftime("%H:%M")}).',
                    status_code=403,
                    code='reserva_otro_docente',
                )

        raise ReservaError(
            f'No tienes una reserva vigente para {aula.nombre} en este horario.',
            status_code=404,
            code='sin_reserva',
        )


def calcular_estado_visual_aula(aula: Aula, reservas_hoy_aula: list, now, hora_inicio=None, hora_fin=None):
    """
    Determina el estado visual de un aula (LIBRE, RESERVADA, OCUPADA, MANTENIMIENTO, INACTIVA, NO_RESERVABLE)
    y selecciona la reserva relevante para mostrar en el mapa o ficha.
    """
    if not aula.activa:
        return 'INACTIVA', None
    if aula.en_mantenimiento:
        return 'MANTENIMIENTO', None
    if not aula.reservable:
        return 'NO_RESERVABLE', None

    config = ConfiguracionSistema.get_solo()
    anticipacion = timedelta(minutes=config.minutos_anticipacion_checkin)
    tolerancia = timedelta(minutes=config.minutos_tolerancia_qr)

    # Modo filtro por franja horaria específica
    if hora_inicio is not None and hora_fin is not None:
        solapadas = [
            r for r in reservas_hoy_aula
            if r.estado in ('OCUPADA', 'RESERVADA')
            and r.hora_inicio < hora_fin
            and r.hora_fin > hora_inicio
        ]
        ocupada = next((r for r in solapadas if r.estado == 'OCUPADA'), None)
        if ocupada:
            return 'OCUPADA', ocupada
        reservada = next((r for r in solapadas if r.estado == 'RESERVADA'), None)
        if reservada:
            return 'RESERVADA', reservada
        return 'LIBRE', None

    # Modo en tiempo real ("Ahora")
    hora_actual = now.time()
    ocupada_ahora = next(
        (
            r for r in reservas_hoy_aula
            if r.estado == 'OCUPADA' and r.hora_fin > hora_actual
        ),
        None,
    )
    if ocupada_ahora:
        return 'OCUPADA', ocupada_ahora

    # Reserva esperando check-in o activa en la franja actual
    reservada_vigente = None
    for r in reservas_hoy_aula:
        if r.estado != 'RESERVADA':
            continue
        inicio_dt = make_local_aware(r.fecha, r.hora_inicio)
        if (inicio_dt - anticipacion) <= now < (inicio_dt + tolerancia):
            reservada_vigente = r
            break
        if r.hora_inicio <= hora_actual < r.hora_fin:
            reservada_vigente = r
            break

    if reservada_vigente:
        return 'RESERVADA', reservada_vigente

    # Si tiene reserva futura hoy, el aula ahora mismo está LIBRE hasta que llegue su hora
    proxima = next(
        (
            r for r in reservas_hoy_aula
            if r.estado == 'RESERVADA' and r.hora_inicio > hora_actual
        ),
        None,
    )
    return 'LIBRE', proxima
