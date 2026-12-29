import csv
import io
import socket
from datetime import date, datetime, time, timedelta
from urllib.parse import urlparse, urlunparse
import qrcode
from django.db.models import Count, Prefetch, Q
from django.http import HttpResponse
from django.utils import timezone
from rest_framework import generics, status
from rest_framework.authtoken.models import Token
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import (
    Aula,
    AulaEquipamiento,
    ConfiguracionSistema,
    Edificio,
    Piso,
    Reserva,
    TipoEquipamiento,
    Usuario,
)
from .permissions import (
    EsAdmin,
    EsAdminOAdministrativo,
    EsAdminODocente,
    EsDocente,
    SoloAdminEscribe,
)
from .serializers import (
    AulaEquipamientoSerializer,
    AulaSerializer,
    ConfiguracionSistemaSerializer,
    EdificioSerializer,
    ReservaSerializer,
    TipoEquipamientoSerializer,
    UsuarioAdminWriteSerializer,
    UsuarioSerializer,
)
from .services import (
    ReservaError,
    calcular_estado_visual_aula,
    crear_reserva_segura,
    eliminar_archivo_si_existe,
    extraer_uuid_qr,
    realizar_checkin_qr,
    sincronizar_estados_reservas,
    validar_imagen_aula,
)


def _parse_time_str(val: str):
    if not val:
        return None
    for fmt in ('%H:%M', '%H:%M:%S'):
        try:
            return datetime.strptime(val.strip(), fmt).time()
        except ValueError:
            continue
    raise ReservaError(f'Formato de hora inválido: "{val}". Usa HH:MM.', status_code=400)


def _parse_date_str(val: str):
    if not val:
        return None
    try:
        return datetime.strptime(val.strip(), '%Y-%m-%d').date()
    except ValueError as exc:
        raise ReservaError(f'Formato de fecha inválido: "{val}". Usa YYYY-MM-DD.', status_code=400) from exc


# =============================================================================
# AUTENTICACIÓN Y CONFIGURACIÓN
# =============================================================================

class AuthLoginView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        email = (request.data.get('email') or '').strip().lower()
        password = request.data.get('password') or ''

        if not email or not password:
            return Response(
                {'detail': 'Ingresa tu correo institucional y contraseña.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        user = Usuario.objects.filter(email=email).first()
        if not user or not user.check_password(password):
            return Response(
                {'detail': 'Correo o contraseña incorrectos.'},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        if not user.is_active:
            return Response(
                {'detail': 'Tu cuenta está desactivada. Contacta al administrador.'},
                status=status.HTTP_403_FORBIDDEN,
            )

        token, _ = Token.objects.get_or_create(user=user)
        config = ConfiguracionSistema.get_solo()
        return Response({
            'token': token.key,
            'usuario': UsuarioSerializer(user).data,
            'configuracion': ConfiguracionSistemaSerializer(config).data,
            'server_now': timezone.localtime().isoformat(),
        })


class AuthLogoutView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        if request.auth:
            request.auth.delete()
        return Response({'detail': 'Sesión cerrada correctamente.'})


class AuthMeView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        config = ConfiguracionSistema.get_solo()
        return Response({
            'usuario': UsuarioSerializer(request.user).data,
            'configuracion': ConfiguracionSistemaSerializer(config).data,
            'server_now': timezone.localtime().isoformat(),
        })


class AuthMicrosoftPlaceholderView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        return Response(
            {
                'enabled': False,
                'detail': 'El inicio de sesión con Microsoft Entra ID se habilitará próximamente.',
            },
            status=status.HTTP_501_NOT_IMPLEMENTED,
        )


class ConfiguracionView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        config = ConfiguracionSistema.get_solo()
        return Response(ConfiguracionSistemaSerializer(config).data)

    def patch(self, request):
        if request.user.rol != 'ADMIN':
            return Response(
                {'detail': 'Solo el administrador puede cambiar la configuración.'},
                status=status.HTTP_403_FORBIDDEN,
            )
        config = ConfiguracionSistema.get_solo()
        serializer = ConfiguracionSistemaSerializer(config, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


# =============================================================================
# EDIFICIOS, PISOS Y MAPA EN TIEMPO REAL
# =============================================================================

class EdificioListView(generics.ListAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = EdificioSerializer

    def get_queryset(self):
        return Edificio.objects.filter(activo=True).prefetch_related('pisos')


class MapaEstadoView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        sincronizar_estados_reservas()
        config = ConfiguracionSistema.get_solo()
        now = timezone.localtime()
        hoy = now.date()

        edificio_id = request.query_params.get('edificio_id')
        piso_id = request.query_params.get('piso_id')
        hora_inicio_str = request.query_params.get('hora_inicio')
        hora_fin_str = request.query_params.get('hora_fin')

        try:
            hora_inicio = _parse_time_str(hora_inicio_str) if hora_inicio_str else None
            hora_fin = _parse_time_str(hora_fin_str) if hora_fin_str else None
        except ReservaError as err:
            return Response({'detail': err.detail}, status=err.status_code)

        if (hora_inicio and not hora_fin) or (hora_fin and not hora_inicio):
            return Response(
                {'detail': 'Debes indicar tanto hora_inicio como hora_fin para filtrar por horario.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if hora_inicio and hora_fin and hora_fin <= hora_inicio:
            return Response(
                {'detail': 'hora_fin debe ser mayor que hora_inicio.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        aulas_qs = (
            Aula.objects.filter(activa=True, piso__edificio__activo=True)
            .select_related('piso', 'piso__edificio')
            .prefetch_related(
                'equipamientos__tipo_equipamiento',
                Prefetch(
                    'reservas',
                    queryset=Reserva.objects.filter(
                        fecha=hoy, estado__in=['RESERVADA', 'OCUPADA']
                    )
                    .select_related('docente')
                    .order_by('hora_inicio'),
                    to_attr='reservas_activas_hoy',
                ),
            )
        )
        if edificio_id:
            aulas_qs = aulas_qs.filter(piso__edificio_id=edificio_id)
        if piso_id:
            aulas_qs = aulas_qs.filter(piso_id=piso_id)

        puede_ver_docente = request.user.rol in ('ADMIN', 'ADMINISTRATIVO')
        serializer_ctx = {'request': request, 'now': now, 'config': config}

        aulas_data = []
        resumen = {
            'total': 0,
            'libres': 0,
            'reservadas': 0,
            'ocupadas': 0,
            'mantenimiento': 0,
            'con_fallas': 0,
        }

        for aula in aulas_qs:
            reservas_hoy = getattr(aula, 'reservas_activas_hoy', [])
            estado_visual, reserva_relevante = calcular_estado_visual_aula(
                aula, reservas_hoy, now, hora_inicio=hora_inicio, hora_fin=hora_fin
            )

            aula_dict = AulaSerializer(aula, context=serializer_ctx).data
            aula_dict['estado_visual'] = estado_visual

            def _serialize_res_resumen(res):
                es_mia = res.docente_id == request.user.id
                item = {
                    'id': res.id,
                    'estado': res.estado,
                    'hora_inicio': res.hora_inicio.strftime('%H:%M'),
                    'hora_fin': res.hora_fin.strftime('%H:%M'),
                    'motivo': res.motivo if (puede_ver_docente or es_mia) else '',
                    'es_mia': es_mia,
                    'docente_nombre': res.docente.nombre_completo if (puede_ver_docente or es_mia) else 'Docente asignado',
                    'docente_email': res.docente.email if (puede_ver_docente or es_mia) else '',
                }
                return item

            aula_dict['reserva_actual'] = _serialize_res_resumen(reserva_relevante) if reserva_relevante else None
            aula_dict['reservas_hoy'] = [_serialize_res_resumen(r) for r in reservas_hoy]
            aulas_data.append(aula_dict)

            if aula.reservable:
                resumen['total'] += 1
                if estado_visual == 'LIBRE':
                    resumen['libres'] += 1
                elif estado_visual == 'RESERVADA':
                    resumen['reservadas'] += 1
                elif estado_visual == 'OCUPADA':
                    resumen['ocupadas'] += 1
                elif estado_visual == 'MANTENIMIENTO':
                    resumen['mantenimiento'] += 1
            if aula_dict['fallas_count'] > 0:
                resumen['con_fallas'] += 1

        return Response({
            'server_now': now.isoformat(),
            'configuracion': ConfiguracionSistemaSerializer(config).data,
            'resumen': resumen,
            'aulas': aulas_data,
        })


# =============================================================================
# GESTIÓN DE AULAS Y QR INMUTABLE
# =============================================================================

class AulaListCreateView(generics.ListCreateAPIView):
    permission_classes = [SoloAdminEscribe]
    serializer_class = AulaSerializer
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def get_queryset(self):
        qs = Aula.objects.select_related('piso', 'piso__edificio').prefetch_related('equipamientos__tipo_equipamiento')
        if self.request.user.rol != 'ADMIN':
            qs = qs.filter(activa=True)
        edificio_id = self.request.query_params.get('edificio_id')
        piso_id = self.request.query_params.get('piso_id')
        if edificio_id:
            qs = qs.filter(piso__edificio_id=edificio_id)
        if piso_id:
            qs = qs.filter(piso_id=piso_id)
        return qs

    def create(self, request, *args, **kwargs):
        imagen = request.FILES.get('imagen')
        try:
            validar_imagen_aula(imagen)
        except ReservaError as err:
            return Response({'detail': err.detail}, status=err.status_code)
        return super().create(request, *args, **kwargs)


class AulaDetailView(generics.RetrieveUpdateDestroyAPIView):
    permission_classes = [SoloAdminEscribe]
    serializer_class = AulaSerializer
    parser_classes = [MultiPartParser, FormParser, JSONParser]
    queryset = Aula.objects.select_related('piso', 'piso__edificio').prefetch_related('equipamientos__tipo_equipamiento')

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop('partial', False)
        instance = self.get_object()
        old_image = instance.imagen if instance.imagen else None
        new_image = request.FILES.get('imagen')

        if new_image:
            try:
                validar_imagen_aula(new_image)
            except ReservaError as err:
                return Response({'detail': err.detail}, status=err.status_code)

        eliminar_img = str(request.data.get('eliminar_imagen', '')).lower() in ('1', 'true', 'yes')
        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        aula = serializer.save()

        if new_image and old_image and old_image.name != aula.imagen.name:
            eliminar_archivo_si_existe(old_image)
        elif eliminar_img and not new_image and aula.imagen:
            eliminar_archivo_si_existe(aula.imagen)
            aula.imagen = None
            aula.save(update_fields=['imagen'])

        return Response(self.get_serializer(aula).data)

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        if instance.reservas.exists():
            instance.activa = False
            instance.save(update_fields=['activa'])
            return Response(
                {'detail': 'El aula tiene historial de reservas, por lo que fue desactivada.', 'desactivada': True},
                status=status.HTTP_200_OK,
            )
        if instance.imagen:
            eliminar_archivo_si_existe(instance.imagen)
        instance.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class AulaEliminarImagenView(APIView):
    permission_classes = [EsAdmin]

    def delete(self, request, pk):
        aula = generics.get_object_or_404(Aula, pk=pk)
        if aula.imagen:
            eliminar_archivo_si_existe(aula.imagen)
            aula.imagen = None
            aula.save(update_fields=['imagen'])
        return Response(AulaSerializer(aula, context={'request': request}).data)


def _obtener_ip_lan() -> str:
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.connect(('10.255.255.255', 1))
        ip = sock.getsockname()[0]
        sock.close()
        if ip and not ip.startswith('127.'):
            return ip
    except Exception:
        pass
    try:
        ip = socket.gethostbyname(socket.gethostname())
        if ip and not ip.startswith('127.'):
            return ip
    except Exception:
        pass
    return '127.0.0.1'


class AulaQrPngView(APIView):
    permission_classes = [EsAdmin]

    def get(self, request, pk):
        aula = generics.get_object_or_404(Aula, pk=pk)
        origin = (request.query_params.get('origin') or 'http://localhost:4200').rstrip('/')
        parsed = urlparse(origin)
        if parsed.hostname in ('localhost', '127.0.0.1', None):
            lan_ip = _obtener_ip_lan()
            if lan_ip != '127.0.0.1':
                port = f':{parsed.port}' if parsed.port else ''
                scheme = parsed.scheme or 'http'
                origin = urlunparse((scheme, f'{lan_ip}{port}', '', '', '', '')).rstrip('/')
        qr_url = f'{origin}/checkin/{aula.qr_token}'

        qr = qrcode.QRCode(
            version=None,
            error_correction=qrcode.constants.ERROR_CORRECT_H,
            box_size=10,
            border=2,
        )
        qr.add_data(qr_url)
        qr.make(fit=True)
        img = qr.make_image(fill_color='#0b4f52', back_color='white')

        buffer = io.BytesIO()
        img.save(buffer, format='PNG')
        buffer.seek(0)

        response = HttpResponse(buffer.getvalue(), content_type='image/png')
        if request.query_params.get('download') in ('1', 'true'):
            response['Content-Disposition'] = f'attachment; filename="QR_{aula.codigo}.png"'
        return response


class AulaByQrTokenView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, token):
        sincronizar_estados_reservas()
        try:
            token_uuid = extraer_uuid_qr(token)
        except ReservaError as err:
            return Response({'detail': err.detail}, status=err.status_code)

        aula = Aula.objects.select_related('piso', 'piso__edificio').prefetch_related(
            'equipamientos__tipo_equipamiento'
        ).filter(qr_token=token_uuid).first()

        if not aula:
            return Response(
                {'detail': 'No existe ningún aula asociada a ese código QR.'},
                status=status.HTTP_404_NOT_FOUND,
            )

        now = timezone.localtime()
        hoy = now.date()
        config = ConfiguracionSistema.get_solo()
        reservas_hoy = list(
            Reserva.objects.filter(aula=aula, fecha=hoy, estado__in=['RESERVADA', 'OCUPADA'])
            .select_related('docente')
            .order_by('hora_inicio')
        )
        estado_visual, _ = calcular_estado_visual_aula(aula, reservas_hoy, now)

        reserva_usuario = next(
            (r for r in reservas_hoy if r.docente_id == request.user.id),
            None,
        )
        ctx = {'request': request, 'now': now, 'config': config}
        return Response({
            'server_now': now.isoformat(),
            'estado_visual': estado_visual,
            'aula': AulaSerializer(aula, context=ctx).data,
            'reserva_usuario': ReservaSerializer(reserva_usuario, context=ctx).data if reserva_usuario else None,
        })


# =============================================================================
# EQUIPAMIENTOS
# =============================================================================

class TipoEquipamientoListCreateView(generics.ListCreateAPIView):
    permission_classes = [SoloAdminEscribe]
    serializer_class = TipoEquipamientoSerializer

    def get_queryset(self):
        qs = TipoEquipamiento.objects.all()
        if self.request.user.rol != 'ADMIN':
            qs = qs.filter(activo=True)
        return qs


class TipoEquipamientoDetailView(generics.RetrieveUpdateDestroyAPIView):
    permission_classes = [SoloAdminEscribe]
    serializer_class = TipoEquipamientoSerializer
    queryset = TipoEquipamiento.objects.all()

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        if AulaEquipamiento.objects.filter(tipo_equipamiento=instance).exists():
            instance.activo = False
            instance.save(update_fields=['activo'])
            return Response({'detail': 'Equipamiento en uso; se marcó como inactivo.'})
        instance.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class AulaEquipamientoCreateView(APIView):
    permission_classes = [EsAdmin]

    def post(self, request, aula_id):
        aula = generics.get_object_or_404(Aula, pk=aula_id)
        tipo_id = request.data.get('tipo_equipamiento')
        cantidad = request.data.get('cantidad', 1)
        estado = request.data.get('estado', 'OPERATIVO')
        observacion = (request.data.get('observacion') or '').strip()

        tipo = generics.get_object_or_404(TipoEquipamiento, pk=tipo_id)
        obj, created = AulaEquipamiento.objects.update_or_create(
            aula=aula,
            tipo_equipamiento=tipo,
            defaults={
                'cantidad': max(1, int(cantidad or 1)),
                'estado': estado,
                'observacion': observacion[:255],
            },
        )
        return Response(
            AulaEquipamientoSerializer(obj).data,
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )


class AulaEquipamientoDetailView(generics.RetrieveUpdateDestroyAPIView):
    permission_classes = [EsAdmin]
    serializer_class = AulaEquipamientoSerializer

    def get_queryset(self):
        return AulaEquipamiento.objects.filter(aula_id=self.kwargs['aula_id'])


class ReportarFallaEquipamientoView(APIView):
    permission_classes = [EsAdminODocente]

    def post(self, request, aula_id, pk):
        eq = generics.get_object_or_404(AulaEquipamiento, pk=pk, aula_id=aula_id)
        observacion = (request.data.get('observacion') or '').strip()
        if not observacion:
            return Response(
                {'detail': 'Describe brevemente la falla observada.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        eq.estado = 'FALLA'
        eq.observacion = f'{observacion} (Reportado por {request.user.nombre_completo})'[:255]
        eq.save(update_fields=['estado', 'observacion'])
        return Response(AulaEquipamientoSerializer(eq).data)


# =============================================================================
# RESERVAS Y CHECK-IN QR
# =============================================================================

class ReservaListCreateView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        sincronizar_estados_reservas()
        now = timezone.localtime()
        config = ConfiguracionSistema.get_solo()

        qs = Reserva.objects.select_related('aula', 'aula__piso', 'aula__piso__edificio', 'docente')
        if request.user.rol == 'DOCENTE':
            qs = qs.filter(docente=request.user)

        fecha_str = request.query_params.get('fecha')
        edificio_id = request.query_params.get('edificio_id')
        estado = request.query_params.get('estado')
        docente_id = request.query_params.get('docente_id')

        if fecha_str:
            try:
                qs = qs.filter(fecha=_parse_date_str(fecha_str))
            except ReservaError as err:
                return Response({'detail': err.detail}, status=err.status_code)
        if edificio_id:
            qs = qs.filter(aula__piso__edificio_id=edificio_id)
        if estado:
            qs = qs.filter(estado=estado)
        if docente_id and request.user.rol in ('ADMIN', 'ADMINISTRATIVO'):
            qs = qs.filter(docente_id=docente_id)

        serializer = ReservaSerializer(qs[:200], many=True, context={'now': now, 'config': config})
        return Response(serializer.data)

    def post(self, request):
        if request.user.rol != 'DOCENTE':
            return Response(
                {'detail': 'Solo los usuarios con rol Docente pueden crear reservas.'},
                status=status.HTTP_403_FORBIDDEN,
            )

        aula_id = request.data.get('aula') or request.data.get('aula_id')
        hora_inicio_str = request.data.get('hora_inicio')
        hora_fin_str = request.data.get('hora_fin')
        jornada = request.data.get('jornada', 'NOCTURNA')
        motivo = request.data.get('motivo', '')
        fecha_str = request.data.get('fecha')

        if not aula_id or not hora_inicio_str or not hora_fin_str:
            return Response(
                {'detail': 'Debes seleccionar el aula, la hora de inicio y la hora de fin.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            hora_inicio = _parse_time_str(hora_inicio_str)
            hora_fin = _parse_time_str(hora_fin_str)
            fecha = _parse_date_str(fecha_str) if fecha_str else None
            reserva = crear_reserva_segura(
                docente_id=request.user.id,
                aula_id=int(aula_id),
                hora_inicio=hora_inicio,
                hora_fin=hora_fin,
                jornada=jornada,
                motivo=motivo,
                fecha=fecha,
            )
        except ValueError:
            return Response({'detail': 'Identificador de aula inválido.'}, status=status.HTTP_400_BAD_REQUEST)
        except ReservaError as err:
            return Response({'detail': err.detail, 'code': err.code}, status=err.status_code)

        now = timezone.localtime()
        config = ConfiguracionSistema.get_solo()
        data = ReservaSerializer(reserva, context={'now': now, 'config': config}).data
        return Response(data, status=status.HTTP_201_CREATED)


class MisReservasView(APIView):
    permission_classes = [EsDocente]

    def get(self, request):
        sincronizar_estados_reservas()
        now = timezone.localtime()
        hoy = now.date()
        config = ConfiguracionSistema.get_solo()
        ctx = {'now': now, 'config': config}

        activas_qs = (
            Reserva.objects.filter(
                docente=request.user,
                fecha=hoy,
                estado__in=['RESERVADA', 'OCUPADA'],
            )
            .select_related('aula', 'aula__piso', 'aula__piso__edificio', 'docente')
            .order_by('hora_inicio')
        )
        historial_qs = (
            Reserva.objects.filter(docente=request.user)
            .exclude(fecha=hoy, estado__in=['RESERVADA', 'OCUPADA'])
            .select_related('aula', 'aula__piso', 'aula__piso__edificio', 'docente')
            .order_by('-fecha', '-hora_inicio')[:40]
        )

        activas_data = ReservaSerializer(activas_qs, many=True, context=ctx).data
        pendiente = next(
            (r for r in activas_data if r['estado'] == 'RESERVADA' and r['en_conteo_espera']),
            None,
        )
        if not pendiente:
            pendiente = next((r for r in activas_data if r['estado'] == 'RESERVADA'), None)

        ocupada = next((r for r in activas_data if r['estado'] == 'OCUPADA'), None)

        return Response({
            'server_now': now.isoformat(),
            'configuracion': ConfiguracionSistemaSerializer(config).data,
            'reserva_pendiente_checkin': pendiente,
            'reserva_ocupada_actual': ocupada,
            'activas': activas_data,
            'historial': ReservaSerializer(historial_qs, many=True, context=ctx).data,
        })


class CancelarReservaView(APIView):
    permission_classes = [EsAdminODocente]

    def post(self, request, pk):
        sincronizar_estados_reservas()
        reserva = generics.get_object_or_404(Reserva, pk=pk)
        if request.user.rol != 'ADMIN' and reserva.docente_id != request.user.id:
            return Response(
                {'detail': 'No puedes cancelar una reserva de otro docente.'},
                status=status.HTTP_403_FORBIDDEN,
            )
        if reserva.estado != 'RESERVADA':
            return Response(
                {'detail': f'Solo se pueden cancelar reservas pendientes (estado actual: {reserva.get_estado_display()}).'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        reserva.estado = 'CANCELADA'
        reserva.cancelado_en = timezone.localtime()
        reserva.save(update_fields=['estado', 'cancelado_en'])
        return Response({'detail': 'Reserva cancelada. El aula quedó libre.'})


class FinalizarReservaView(APIView):
    permission_classes = [EsAdminODocente]

    def post(self, request, pk):
        sincronizar_estados_reservas()
        reserva = generics.get_object_or_404(Reserva, pk=pk)
        if request.user.rol != 'ADMIN' and reserva.docente_id != request.user.id:
            return Response(
                {'detail': 'No puedes finalizar una reserva de otro docente.'},
                status=status.HTTP_403_FORBIDDEN,
            )
        if reserva.estado != 'OCUPADA':
            return Response(
                {'detail': 'Solo se pueden finalizar reservas que estén actualmente ocupadas.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        reserva.estado = 'FINALIZADA'
        reserva.checkout_en = timezone.localtime()
        reserva.save(update_fields=['estado', 'checkout_en'])
        return Response({'detail': 'Clase finalizada. El aula quedó libre nuevamente.'})


class CheckinQrView(APIView):
    permission_classes = [EsDocente]

    def post(self, request):
        raw_qr = request.data.get('qr_token') or ''
        try:
            reserva, ya_ocupada, mensaje = realizar_checkin_qr(
                docente=request.user,
                raw_qr_token=raw_qr,
            )
        except ReservaError as err:
            return Response({'detail': err.detail, 'code': err.code}, status=err.status_code)

        now = timezone.localtime()
        config = ConfiguracionSistema.get_solo()
        return Response({
            'detail': mensaje,
            'ya_estaba_ocupada': ya_ocupada,
            'server_now': now.isoformat(),
            'reserva': ReservaSerializer(reserva, context={'now': now, 'config': config}).data,
        })


# =============================================================================
# LOCALIZADOR DE DOCENTES (ADMINISTRATIVO / ADMIN)
# =============================================================================

class LocalizadorDocentesView(APIView):
    permission_classes = [EsAdminOAdministrativo]

    def get(self, request):
        sincronizar_estados_reservas()
        now = timezone.localtime()
        hoy = now.date()
        config = ConfiguracionSistema.get_solo()
        q = (request.query_params.get('q') or '').strip()
        edificio_id = request.query_params.get('edificio_id')

        qs = (
            Reserva.objects.filter(fecha=hoy, estado__in=['OCUPADA', 'RESERVADA'])
            .select_related('docente', 'aula', 'aula__piso', 'aula__piso__edificio')
            .order_by('estado', 'hora_inicio')
        )
        if edificio_id:
            qs = qs.filter(aula__piso__edificio_id=edificio_id)
        if q:
            qs = qs.filter(
                Q(docente__first_name__icontains=q)
                | Q(docente__last_name__icontains=q)
                | Q(docente__email__icontains=q)
                | Q(docente__cedula__icontains=q)
                | Q(aula__codigo__icontains=q)
                | Q(aula__nombre__icontains=q)
            )

        # Priorizar OCUPADA primero, luego RESERVADA
        ordenados = sorted(qs, key=lambda r: (0 if r.estado == 'OCUPADA' else 1, r.hora_inicio))
        data = ReservaSerializer(ordenados, many=True, context={'now': now, 'config': config}).data
        return Response({
            'server_now': now.isoformat(),
            'resultados': data,
        })


# =============================================================================
# REPORTES Y ANALÍTICAS (ADMIN)
# =============================================================================

def _filtrar_reservas_reporte(request):
    sincronizar_estados_reservas()
    qs = Reserva.objects.select_related('aula', 'aula__piso', 'aula__piso__edificio', 'docente')
    fecha_inicio_str = request.query_params.get('fecha_inicio')
    fecha_fin_str = request.query_params.get('fecha_fin')
    edificio_id = request.query_params.get('edificio_id')

    if fecha_inicio_str:
        qs = qs.filter(fecha__gte=_parse_date_str(fecha_inicio_str))
    if fecha_fin_str:
        qs = qs.filter(fecha__lte=_parse_date_str(fecha_fin_str))
    if edificio_id:
        qs = qs.filter(aula__piso__edificio_id=edificio_id)
    return qs


def _duracion_horas(reserva) -> float:
    ini = timedelta(hours=reserva.hora_inicio.hour, minutes=reserva.hora_inicio.minute)
    fin = timedelta(hours=reserva.hora_fin.hour, minutes=reserva.hora_fin.minute)
    return round(max(0.0, (fin - ini).total_seconds() / 3600.0), 2)


class ReportesResumenView(APIView):
    permission_classes = [EsAdmin]

    def get(self, request):
        try:
            qs = _filtrar_reservas_reporte(request)
        except ReservaError as err:
            return Response({'detail': err.detail}, status=err.status_code)

        total = qs.count()
        confirmadas = qs.filter(estado__in=['OCUPADA', 'FINALIZADA']).count()
        pendientes = qs.filter(estado='RESERVADA').count()
        expiradas = qs.filter(estado='EXPIRADA').count()
        canceladas = qs.filter(estado='CANCELADA').count()

        base_tasa = confirmadas + expiradas
        tasa_confirmacion = round((confirmadas / base_tasa) * 100, 1) if base_tasa > 0 else 0.0

        aulas_qs = Aula.objects.filter(activa=True, reservable=True)
        edificio_id = request.query_params.get('edificio_id')
        if edificio_id:
            aulas_qs = aulas_qs.filter(piso__edificio_id=edificio_id)

        equipos_falla = AulaEquipamiento.objects.filter(estado__in=['FALLA', 'MANTENIMIENTO']).count()

        return Response({
            'total_reservas': total,
            'confirmadas': confirmadas,
            'pendientes': pendientes,
            'expiradas': expiradas,
            'canceladas': canceladas,
            'tasa_confirmacion': tasa_confirmacion,
            'total_aulas_activas': aulas_qs.count(),
            'aulas_mantenimiento': aulas_qs.filter(en_mantenimiento=True).count(),
            'equipos_con_falla': equipos_falla,
        })


class ReportesAulasPopularesView(APIView):
    permission_classes = [EsAdmin]

    def get(self, request):
        try:
            qs = _filtrar_reservas_reporte(request).exclude(estado='CANCELADA')
        except ReservaError as err:
            return Response({'detail': err.detail}, status=err.status_code)

        agrupado = {}
        for r in qs:
            key = r.aula_id
            if key not in agrupado:
                agrupado[key] = {
                    'aula_id': r.aula_id,
                    'codigo': r.aula.codigo,
                    'nombre': r.aula.nombre,
                    'edificio': r.aula.piso.edificio.nombre,
                    'piso': r.aula.piso.nombre,
                    'total_reservas': 0,
                    'confirmadas': 0,
                    'expiradas': 0,
                    'horas_reservadas': 0.0,
                }
            agrupado[key]['total_reservas'] += 1
            if r.estado in ('OCUPADA', 'FINALIZADA'):
                agrupado[key]['confirmadas'] += 1
                agrupado[key]['horas_reservadas'] = round(
                    agrupado[key]['horas_reservadas'] + _duracion_horas(r), 2
                )
            elif r.estado == 'EXPIRADA':
                agrupado[key]['expiradas'] += 1

        lista = sorted(agrupado.values(), key=lambda x: (-x['total_reservas'], -x['confirmadas']))[:12]
        return Response(lista)


class ReportesHorasPicoView(APIView):
    permission_classes = [EsAdmin]

    def get(self, request):
        try:
            qs = _filtrar_reservas_reporte(request).exclude(estado='CANCELADA')
        except ReservaError as err:
            return Response({'detail': err.detail}, status=err.status_code)

        config = ConfiguracionSistema.get_solo()
        h_ini = config.hora_inicio_matutina.hour if config.jornada_matutina_habilitada else config.hora_inicio_nocturna.hour
        h_fin = config.hora_fin_nocturna.hour

        conteo = {h: {'hora': f'{h:02d}:00', 'reservas': 0, 'confirmadas': 0} for h in range(h_ini, h_fin)}
        for r in qs:
            h_start = r.hora_inicio.hour
            h_end_ceil = r.hora_fin.hour + (1 if r.hora_fin.minute > 0 else 0)
            for h in range(h_start, h_end_ceil):
                if h in conteo:
                    conteo[h]['reservas'] += 1
                    if r.estado in ('OCUPADA', 'FINALIZADA'):
                        conteo[h]['confirmadas'] += 1

        return Response(list(conteo.values()))


class ReportesDocentesView(APIView):
    permission_classes = [EsAdmin]

    def get(self, request):
        try:
            qs = _filtrar_reservas_reporte(request)
        except ReservaError as err:
            return Response({'detail': err.detail}, status=err.status_code)

        agrupado = {}
        for r in qs:
            key = r.docente_id
            if key not in agrupado:
                agrupado[key] = {
                    'docente_id': r.docente_id,
                    'nombre': r.docente.nombre_completo,
                    'email': r.docente.email,
                    'departamento': r.docente.departamento,
                    'total_reservas': 0,
                    'confirmadas': 0,
                    'expiradas': 0,
                    'canceladas': 0,
                    'horas_uso': 0.0,
                }
            agrupado[key]['total_reservas'] += 1
            if r.estado in ('OCUPADA', 'FINALIZADA'):
                agrupado[key]['confirmadas'] += 1
                agrupado[key]['horas_uso'] = round(agrupado[key]['horas_uso'] + _duracion_horas(r), 2)
            elif r.estado == 'EXPIRADA':
                agrupado[key]['expiradas'] += 1
            elif r.estado == 'CANCELADA':
                agrupado[key]['canceladas'] += 1

        lista = sorted(agrupado.values(), key=lambda x: (-x['total_reservas'], -x['confirmadas']))
        return Response(lista)


class ReportesExportarCsvView(APIView):
    permission_classes = [EsAdmin]

    def get(self, request):
        try:
            qs = _filtrar_reservas_reporte(request).order_by('-fecha', '-hora_inicio')
        except ReservaError as err:
            return Response({'detail': err.detail}, status=err.status_code)

        response = HttpResponse(content_type='text/csv; charset=utf-8')
        response['Content-Disposition'] = 'attachment; filename="reporte_reservas_ists.csv"'
        response.write('\ufeff')  # BOM UTF-8 para Excel en español

        writer = csv.writer(response, delimiter=';')
        writer.writerow([
            'ID',
            'Fecha',
            'Edificio',
            'Piso',
            'Código Aula',
            'Aula',
            'Docente',
            'Correo',
            'Hora Inicio',
            'Hora Fin',
            'Jornada',
            'Estado',
            'Motivo',
            'Check-in QR',
        ])
        for r in qs:
            writer.writerow([
                r.id,
                r.fecha.isoformat(),
                r.aula.piso.edificio.nombre,
                r.aula.piso.nombre,
                r.aula.codigo,
                r.aula.nombre,
                r.docente.nombre_completo,
                r.docente.email,
                r.hora_inicio.strftime('%H:%M'),
                r.hora_fin.strftime('%H:%M'),
                r.get_jornada_display(),
                r.get_estado_display(),
                r.motivo,
                timezone.localtime(r.checkin_en).strftime('%Y-%m-%d %H:%M:%S') if r.checkin_en else '',
            ])
        return response


# =============================================================================
# GESTIÓN DE USUARIOS (ADMIN)
# =============================================================================

class UsuarioListCreateView(generics.ListCreateAPIView):
    permission_classes = [EsAdmin]

    def get_queryset(self):
        qs = Usuario.objects.all().order_by('rol', 'first_name', 'email')
        rol = self.request.query_params.get('rol')
        if rol:
            qs = qs.filter(rol=rol)
        return qs

    def get_serializer_class(self):
        if self.request.method == 'POST':
            return UsuarioAdminWriteSerializer
        return UsuarioSerializer

    def create(self, request, *args, **kwargs):
        write_ser = UsuarioAdminWriteSerializer(data=request.data)
        write_ser.is_valid(raise_exception=True)
        user = write_ser.save()
        return Response(UsuarioSerializer(user).data, status=status.HTTP_201_CREATED)


class UsuarioDetailView(generics.RetrieveUpdateDestroyAPIView):
    permission_classes = [EsAdmin]
    queryset = Usuario.objects.all()

    def get_serializer_class(self):
        if self.request.method in ('PUT', 'PATCH'):
            return UsuarioAdminWriteSerializer
        return UsuarioSerializer

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop('partial', False)
        instance = self.get_object()
        if instance.id == request.user.id and request.data.get('is_active') is False:
            return Response(
                {'detail': 'No puedes desactivar tu propia cuenta.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        write_ser = UsuarioAdminWriteSerializer(instance, data=request.data, partial=partial)
        write_ser.is_valid(raise_exception=True)
        user = write_ser.save()
        return Response(UsuarioSerializer(user).data)

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        if instance.id == request.user.id:
            return Response(
                {'detail': 'No puedes eliminar o desactivar tu propia cuenta.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if instance.reservas.exists():
            instance.is_active = False
            instance.save(update_fields=['is_active'])
            return Response({'detail': 'Usuario con historial desactivado correctamente.'})
        instance.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
