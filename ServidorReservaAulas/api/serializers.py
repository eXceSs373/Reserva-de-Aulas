from datetime import timedelta
from django.utils import timezone
from rest_framework import serializers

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
from .services import make_local_aware


class UsuarioSerializer(serializers.ModelSerializer):
    nombre_completo = serializers.ReadOnlyField()
    iniciales = serializers.ReadOnlyField()
    rol_display = serializers.CharField(source='get_rol_display', read_only=True)

    class Meta:
        model = Usuario
        fields = [
            'id',
            'email',
            'first_name',
            'last_name',
            'nombre_completo',
            'iniciales',
            'rol',
            'rol_display',
            'cedula',
            'departamento',
            'telefono',
            'auth_provider',
            'is_active',
            'date_joined',
        ]


class UsuarioAdminWriteSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, required=False, allow_blank=True, min_length=4)

    class Meta:
        model = Usuario
        fields = [
            'id',
            'email',
            'first_name',
            'last_name',
            'rol',
            'cedula',
            'departamento',
            'telefono',
            'is_active',
            'password',
        ]

    def validate_email(self, value):
        email = value.strip().lower()
        qs = Usuario.objects.filter(email=email)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError('Ya existe un usuario registrado con ese correo.')
        return email

    def create(self, validated_data):
        password = validated_data.pop('password', None) or '123456'
        email = validated_data['email'].strip().lower()
        validated_data['username'] = email
        user = Usuario(**validated_data)
        user.set_password(password)
        user.save()
        return user

    def update(self, instance, validated_data):
        password = validated_data.pop('password', None)
        for attr, val in validated_data.items():
            setattr(instance, attr, val)
        if 'email' in validated_data:
            instance.username = instance.email
        if password:
            instance.set_password(password)
        instance.save()
        return instance


class ConfiguracionSistemaSerializer(serializers.ModelSerializer):
    class Meta:
        model = ConfiguracionSistema
        fields = [
            'hora_inicio_nocturna',
            'hora_fin_nocturna',
            'jornada_matutina_habilitada',
            'hora_inicio_matutina',
            'hora_fin_matutina',
            'minutos_tolerancia_qr',
            'minutos_anticipacion_checkin',
            'duracion_minima_minutos',
            'paso_minutos',
            'microsoft_sso_habilitado',
        ]


class PisoSerializer(serializers.ModelSerializer):
    edificio_nombre = serializers.CharField(source='edificio.nombre', read_only=True)
    edificio_codigo = serializers.CharField(source='edificio.codigo', read_only=True)

    class Meta:
        model = Piso
        fields = ['id', 'edificio', 'edificio_nombre', 'edificio_codigo', 'numero', 'nombre', 'subtitulo', 'orden']


class EdificioSerializer(serializers.ModelSerializer):
    pisos = PisoSerializer(many=True, read_only=True)

    class Meta:
        model = Edificio
        fields = ['id', 'codigo', 'nombre', 'descripcion', 'orden', 'activo', 'pisos']


class TipoEquipamientoSerializer(serializers.ModelSerializer):
    class Meta:
        model = TipoEquipamiento
        fields = ['id', 'nombre', 'icono', 'activo']


class AulaEquipamientoSerializer(serializers.ModelSerializer):
    nombre = serializers.CharField(source='tipo_equipamiento.nombre', read_only=True)
    icono = serializers.CharField(source='tipo_equipamiento.icono', read_only=True)
    estado_display = serializers.CharField(source='get_estado_display', read_only=True)

    class Meta:
        model = AulaEquipamiento
        fields = [
            'id',
            'tipo_equipamiento',
            'nombre',
            'icono',
            'cantidad',
            'estado',
            'estado_display',
            'observacion',
        ]


class AulaSerializer(serializers.ModelSerializer):
    piso_nombre = serializers.CharField(source='piso.nombre', read_only=True)
    piso_numero = serializers.IntegerField(source='piso.numero', read_only=True)
    edificio_id = serializers.IntegerField(source='piso.edificio_id', read_only=True)
    edificio_nombre = serializers.CharField(source='piso.edificio.nombre', read_only=True)
    edificio_codigo = serializers.CharField(source='piso.edificio.codigo', read_only=True)
    tipo_display = serializers.CharField(source='get_tipo_display', read_only=True)
    equipamientos = AulaEquipamientoSerializer(many=True, read_only=True)
    imagen_url = serializers.SerializerMethodField()
    fallas_count = serializers.SerializerMethodField()

    class Meta:
        model = Aula
        fields = [
            'id',
            'piso',
            'piso_nombre',
            'piso_numero',
            'edificio_id',
            'edificio_nombre',
            'edificio_codigo',
            'codigo',
            'nombre',
            'tipo',
            'tipo_display',
            'capacidad',
            'area_m2',
            'qr_token',
            'imagen',
            'imagen_url',
            'reservable',
            'activa',
            'en_mantenimiento',
            'motivo_mantenimiento',
            'observaciones',
            'svg_id',
            'equipamientos',
            'fallas_count',
            'creado_en',
            'actualizado_en',
        ]
        read_only_fields = ['qr_token', 'creado_en', 'actualizado_en']

    def get_imagen_url(self, obj):
        if not obj.imagen:
            return None
        request = self.context.get('request')
        url = obj.imagen.url
        return request.build_absolute_uri(url) if request else url

    def get_fallas_count(self, obj):
        return sum(1 for eq in obj.equipamientos.all() if eq.estado in ('FALLA', 'MANTENIMIENTO'))


class ReservaSerializer(serializers.ModelSerializer):
    aula_codigo = serializers.CharField(source='aula.codigo', read_only=True)
    aula_nombre = serializers.CharField(source='aula.nombre', read_only=True)
    aula_tipo = serializers.CharField(source='aula.tipo', read_only=True)
    piso_id = serializers.IntegerField(source='aula.piso_id', read_only=True)
    piso_nombre = serializers.CharField(source='aula.piso.nombre', read_only=True)
    edificio_id = serializers.IntegerField(source='aula.piso.edificio_id', read_only=True)
    edificio_nombre = serializers.CharField(source='aula.piso.edificio.nombre', read_only=True)
    docente_nombre = serializers.CharField(source='docente.nombre_completo', read_only=True)
    docente_email = serializers.EmailField(source='docente.email', read_only=True)
    estado_display = serializers.CharField(source='get_estado_display', read_only=True)
    hora_inicio_str = serializers.SerializerMethodField()
    hora_fin_str = serializers.SerializerMethodField()
    expires_at_iso = serializers.SerializerMethodField()
    checkin_opens_at_iso = serializers.SerializerMethodField()
    segundos_restantes_checkin = serializers.SerializerMethodField()
    en_ventana_checkin = serializers.SerializerMethodField()
    en_conteo_espera = serializers.SerializerMethodField()

    class Meta:
        model = Reserva
        fields = [
            'id',
            'aula',
            'aula_codigo',
            'aula_nombre',
            'aula_tipo',
            'piso_id',
            'piso_nombre',
            'edificio_id',
            'edificio_nombre',
            'docente',
            'docente_nombre',
            'docente_email',
            'fecha',
            'hora_inicio',
            'hora_fin',
            'hora_inicio_str',
            'hora_fin_str',
            'jornada',
            'motivo',
            'estado',
            'estado_display',
            'checkin_en',
            'checkout_en',
            'cancelado_en',
            'creado_en',
            'expires_at_iso',
            'checkin_opens_at_iso',
            'segundos_restantes_checkin',
            'en_ventana_checkin',
            'en_conteo_espera',
        ]

    def get_hora_inicio_str(self, obj):
        return obj.hora_inicio.strftime('%H:%M')

    def get_hora_fin_str(self, obj):
        return obj.hora_fin.strftime('%H:%M')

    def _get_window(self, obj):
        config = self.context.get('config') or ConfiguracionSistema.get_solo()
        inicio_dt = make_local_aware(obj.fecha, obj.hora_inicio)
        opens_dt = inicio_dt - timedelta(minutes=config.minutos_anticipacion_checkin)
        expires_dt = inicio_dt + timedelta(minutes=config.minutos_tolerancia_qr)
        return inicio_dt, opens_dt, expires_dt

    def get_expires_at_iso(self, obj):
        if obj.estado != 'RESERVADA':
            return None
        _, _, expires_dt = self._get_window(obj)
        return expires_dt.isoformat()

    def get_checkin_opens_at_iso(self, obj):
        if obj.estado != 'RESERVADA':
            return None
        _, opens_dt, _ = self._get_window(obj)
        return opens_dt.isoformat()

    def get_segundos_restantes_checkin(self, obj):
        if obj.estado != 'RESERVADA':
            return None
        now = self.context.get('now') or timezone.localtime()
        _, _, expires_dt = self._get_window(obj)
        diff = int((expires_dt - now).total_seconds())
        return max(0, diff)

    def get_en_ventana_checkin(self, obj):
        if obj.estado != 'RESERVADA':
            return False
        now = self.context.get('now') or timezone.localtime()
        _, opens_dt, expires_dt = self._get_window(obj)
        return opens_dt <= now < expires_dt

    def get_en_conteo_espera(self, obj):
        if obj.estado != 'RESERVADA':
            return False
        now = self.context.get('now') or timezone.localtime()
        inicio_dt, _, expires_dt = self._get_window(obj)
        return inicio_dt <= now < expires_dt
