import os
import uuid
from datetime import time
from django.contrib.auth.models import AbstractUser
from django.db import models


def aula_imagen_upload_path(instance, filename):
    ext = os.path.splitext(filename)[1].lower() or '.jpg'
    return f'aulas/{uuid.uuid4().hex}{ext}'


class Usuario(AbstractUser):
    ROLES = [
        ('ADMIN', 'Administrador'),
        ('DOCENTE', 'Docente'),
        ('ADMINISTRATIVO', 'Administrativo'),
    ]
    AUTH_PROVIDERS = [
        ('LOCAL', 'Correo y contraseña'),
        ('MICROSOFT', 'Microsoft Entra ID'),
    ]

    email = models.EmailField(unique=True)
    rol = models.CharField(max_length=20, choices=ROLES, default='DOCENTE')
    cedula = models.CharField(max_length=15, blank=True, null=True, unique=True)
    departamento = models.CharField(max_length=120, blank=True, default='')
    telefono = models.CharField(max_length=20, blank=True, default='')
    auth_provider = models.CharField(max_length=20, choices=AUTH_PROVIDERS, default='LOCAL')
    microsoft_oid = models.CharField(max_length=128, blank=True, null=True, unique=True)

    def save(self, *args, **kwargs):
        if self.email:
            self.email = self.email.strip().lower()
        if not self.username and self.email:
            self.username = self.email
        if self.cedula == '':
            self.cedula = None
        if self.microsoft_oid == '':
            self.microsoft_oid = None
        super().save(*args, **kwargs)

    @property
    def nombre_completo(self):
        full = f'{self.first_name} {self.last_name}'.strip()
        return full or self.email

    @property
    def iniciales(self):
        parts = self.nombre_completo.split()
        if len(parts) >= 2:
            return f'{parts[0][0]}{parts[1][0]}'.upper()
        return (self.nombre_completo[:2] or 'US').upper()

    def __str__(self):
        return f'{self.nombre_completo} ({self.get_rol_display()})'


class Edificio(models.Model):
    codigo = models.CharField(max_length=10, unique=True)
    nombre = models.CharField(max_length=100)
    descripcion = models.TextField(blank=True, default='')
    orden = models.PositiveSmallIntegerField(default=0)
    activo = models.BooleanField(default=True)

    class Meta:
        ordering = ['orden', 'nombre']

    def __str__(self):
        return f'{self.nombre} ({self.codigo})'


class Piso(models.Model):
    edificio = models.ForeignKey(Edificio, on_delete=models.CASCADE, related_name='pisos')
    numero = models.SmallIntegerField()
    nombre = models.CharField(max_length=60)
    subtitulo = models.CharField(max_length=80, blank=True, default='')
    orden = models.PositiveSmallIntegerField(default=0)

    class Meta:
        unique_together = ('edificio', 'numero')
        ordering = ['edificio__orden', 'orden', 'numero']

    def __str__(self):
        return f'{self.edificio.nombre} - {self.nombre}'


class Aula(models.Model):
    TIPOS = [
        ('AULA', 'Aula'),
        ('LABORATORIO', 'Laboratorio'),
        ('AUDITORIO', 'Auditorio'),
        ('BIBLIOTECA', 'Biblioteca'),
    ]

    piso = models.ForeignKey(Piso, on_delete=models.PROTECT, related_name='aulas')
    codigo = models.CharField(max_length=20, unique=True)
    nombre = models.CharField(max_length=120)
    tipo = models.CharField(max_length=20, choices=TIPOS, default='AULA')
    capacidad = models.PositiveIntegerField(default=30)
    area_m2 = models.DecimalField(max_digits=6, decimal_places=1, null=True, blank=True)
    # QR inmutable: nunca se regenera aunque cambien caracteristicas o equipamientos del aula
    qr_token = models.UUIDField(default=uuid.uuid4, unique=True, editable=False, db_index=True)
    imagen = models.ImageField(upload_to=aula_imagen_upload_path, null=True, blank=True)
    reservable = models.BooleanField(default=True)
    activa = models.BooleanField(default=True)
    en_mantenimiento = models.BooleanField(default=False)
    motivo_mantenimiento = models.CharField(max_length=255, blank=True, default='')
    observaciones = models.TextField(blank=True, default='')
    svg_id = models.CharField(max_length=40, blank=True, default='')
    creado_en = models.DateTimeField(auto_now_add=True)
    actualizado_en = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['piso__edificio__orden', 'piso__orden', 'codigo']

    def save(self, *args, **kwargs):
        if self.pk:
            original = Aula.objects.filter(pk=self.pk).values_list('qr_token', flat=True).first()
            if original:
                self.qr_token = original
        super().save(*args, **kwargs)

    def __str__(self):
        return f'{self.codigo} - {self.nombre}'


class TipoEquipamiento(models.Model):
    nombre = models.CharField(max_length=80, unique=True)
    icono = models.CharField(max_length=50, default='devices_other')
    activo = models.BooleanField(default=True)

    class Meta:
        ordering = ['nombre']

    def __str__(self):
        return self.nombre


class AulaEquipamiento(models.Model):
    ESTADOS = [
        ('OPERATIVO', 'Operativo'),
        ('FALLA', 'Con falla'),
        ('MANTENIMIENTO', 'En mantenimiento'),
    ]

    aula = models.ForeignKey(Aula, on_delete=models.CASCADE, related_name='equipamientos')
    tipo_equipamiento = models.ForeignKey(TipoEquipamiento, on_delete=models.PROTECT)
    cantidad = models.PositiveSmallIntegerField(default=1)
    estado = models.CharField(max_length=20, choices=ESTADOS, default='OPERATIVO')
    observacion = models.CharField(max_length=255, blank=True, default='')

    class Meta:
        unique_together = ('aula', 'tipo_equipamiento')
        ordering = ['tipo_equipamiento__nombre']

    def __str__(self):
        return f'{self.aula.codigo}: {self.tipo_equipamiento.nombre} x{self.cantidad}'


class ConfiguracionSistema(models.Model):
    hora_inicio_nocturna = models.TimeField(default=time(15, 0))
    hora_fin_nocturna = models.TimeField(default=time(22, 0))
    jornada_matutina_habilitada = models.BooleanField(default=False)
    hora_inicio_matutina = models.TimeField(default=time(7, 0))
    hora_fin_matutina = models.TimeField(default=time(13, 0))
    minutos_tolerancia_qr = models.PositiveSmallIntegerField(default=15)
    minutos_anticipacion_checkin = models.PositiveSmallIntegerField(default=10)
    duracion_minima_minutos = models.PositiveSmallIntegerField(default=30)
    paso_minutos = models.PositiveSmallIntegerField(default=30)
    microsoft_sso_habilitado = models.BooleanField(default=False)

    @classmethod
    def get_solo(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj

    def __str__(self):
        return 'Configuración del Sistema de Reserva de Aulas'


class Reserva(models.Model):
    ESTADOS = [
        ('RESERVADA', 'Reservada'),
        ('OCUPADA', 'Ocupada'),
        ('FINALIZADA', 'Finalizada'),
        ('CANCELADA', 'Cancelada'),
        ('EXPIRADA', 'Expirada'),
    ]
    JORNADAS = [
        ('NOCTURNA', 'Nocturna'),
        ('MATUTINA', 'Matutina'),
    ]

    aula = models.ForeignKey(Aula, on_delete=models.PROTECT, related_name='reservas')
    docente = models.ForeignKey(Usuario, on_delete=models.PROTECT, related_name='reservas')
    fecha = models.DateField(db_index=True)
    hora_inicio = models.TimeField()
    hora_fin = models.TimeField()
    jornada = models.CharField(max_length=15, choices=JORNADAS, default='NOCTURNA')
    motivo = models.CharField(max_length=200, blank=True, default='')
    estado = models.CharField(max_length=15, choices=ESTADOS, default='RESERVADA', db_index=True)
    checkin_en = models.DateTimeField(null=True, blank=True)
    checkout_en = models.DateTimeField(null=True, blank=True)
    cancelado_en = models.DateTimeField(null=True, blank=True)
    creado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [
            models.Index(fields=['estado', 'fecha', 'hora_inicio']),
            models.Index(fields=['aula', 'fecha', 'estado']),
        ]
        ordering = ['-fecha', 'hora_inicio']

    def __str__(self):
        return f'{self.aula.codigo} | {self.fecha} {self.hora_inicio}-{self.hora_fin} ({self.estado})'
