from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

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


@admin.register(Usuario)
class UsuarioAdmin(UserAdmin):
    list_display = ('email', 'first_name', 'last_name', 'rol', 'auth_provider', 'is_active')
    list_filter = ('rol', 'auth_provider', 'is_active')
    fieldsets = UserAdmin.fieldsets + (
        ('Información Institucional', {'fields': ('rol', 'cedula', 'departamento', 'telefono', 'auth_provider', 'microsoft_oid')}),
    )


admin.site.register(Edificio)
admin.site.register(Piso)
admin.site.register(Aula)
admin.site.register(TipoEquipamiento)
admin.site.register(AulaEquipamiento)
admin.site.register(ConfiguracionSistema)
admin.site.register(Reserva)
