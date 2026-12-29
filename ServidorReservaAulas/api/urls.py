from django.urls import path

from .views import (
    AulaByQrTokenView,
    AulaDetailView,
    AulaEliminarImagenView,
    AulaEquipamientoCreateView,
    AulaEquipamientoDetailView,
    AulaListCreateView,
    AulaQrPngView,
    AuthLoginView,
    AuthLogoutView,
    AuthMeView,
    AuthMicrosoftPlaceholderView,
    CancelarReservaView,
    CheckinQrView,
    ConfiguracionView,
    EdificioListView,
    FinalizarReservaView,
    LocalizadorDocentesView,
    MapaEstadoView,
    MisReservasView,
    ReportarFallaEquipamientoView,
    ReportesAulasPopularesView,
    ReportesDocentesView,
    ReportesExportarCsvView,
    ReportesHorasPicoView,
    ReportesResumenView,
    ReservaListCreateView,
    TipoEquipamientoDetailView,
    TipoEquipamientoListCreateView,
    UsuarioDetailView,
    UsuarioListCreateView,
)

urlpatterns = [
    # Autenticación y configuración
    path('auth/login/', AuthLoginView.as_view(), name='auth-login'),
    path('auth/logout/', AuthLogoutView.as_view(), name='auth-logout'),
    path('auth/me/', AuthMeView.as_view(), name='auth-me'),
    path('auth/microsoft/', AuthMicrosoftPlaceholderView.as_view(), name='auth-microsoft'),
    path('configuracion/', ConfiguracionView.as_view(), name='configuracion'),

    # Edificios y mapa
    path('edificios/', EdificioListView.as_view(), name='edificios-list'),
    path('mapa/estado/', MapaEstadoView.as_view(), name='mapa-estado'),

    # Aulas y QR
    path('aulas/', AulaListCreateView.as_view(), name='aulas-list-create'),
    path('aulas/by-qr/<str:token>/', AulaByQrTokenView.as_view(), name='aulas-by-qr'),
    path('aulas/<int:pk>/', AulaDetailView.as_view(), name='aulas-detail'),
    path('aulas/<int:pk>/imagen/', AulaEliminarImagenView.as_view(), name='aulas-delete-image'),
    path('aulas/<int:pk>/qr/', AulaQrPngView.as_view(), name='aulas-qr-png'),

    # Equipamientos
    path('equipamientos/', TipoEquipamientoListCreateView.as_view(), name='equipamientos-list-create'),
    path('equipamientos/<int:pk>/', TipoEquipamientoDetailView.as_view(), name='equipamientos-detail'),
    path('aulas/<int:aula_id>/equipamientos/', AulaEquipamientoCreateView.as_view(), name='aula-equipamientos-create'),
    path('aulas/<int:aula_id>/equipamientos/<int:pk>/', AulaEquipamientoDetailView.as_view(), name='aula-equipamientos-detail'),
    path('aulas/<int:aula_id>/equipamientos/<int:pk>/reportar-falla/', ReportarFallaEquipamientoView.as_view(), name='aula-equipamiento-falla'),

    # Reservas y Check-in
    path('reservas/', ReservaListCreateView.as_view(), name='reservas-list-create'),
    path('reservas/mias/', MisReservasView.as_view(), name='reservas-mias'),
    path('reservas/<int:pk>/cancelar/', CancelarReservaView.as_view(), name='reservas-cancelar'),
    path('reservas/<int:pk>/finalizar/', FinalizarReservaView.as_view(), name='reservas-finalizar'),
    path('checkin/', CheckinQrView.as_view(), name='checkin-qr'),

    # Localizador (Administrativo / Admin)
    path('docentes/ubicacion/', LocalizadorDocentesView.as_view(), name='docentes-ubicacion'),

    # Reportes (Admin)
    path('reportes/resumen/', ReportesResumenView.as_view(), name='reportes-resumen'),
    path('reportes/aulas-populares/', ReportesAulasPopularesView.as_view(), name='reportes-aulas'),
    path('reportes/horas-pico/', ReportesHorasPicoView.as_view(), name='reportes-horas'),
    path('reportes/docentes/', ReportesDocentesView.as_view(), name='reportes-docentes'),
    path('reportes/exportar-csv/', ReportesExportarCsvView.as_view(), name='reportes-csv'),

    # Usuarios (Admin)
    path('usuarios/', UsuarioListCreateView.as_view(), name='usuarios-list-create'),
    path('usuarios/<int:pk>/', UsuarioDetailView.as_view(), name='usuarios-detail'),
]
