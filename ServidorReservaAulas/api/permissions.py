from rest_framework.permissions import BasePermission, SAFE_METHODS


class EsAdmin(BasePermission):
    message = 'Solo los administradores tienen permiso para esta acción.'

    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.rol == 'ADMIN')


class EsDocente(BasePermission):
    message = 'Solo los docentes pueden realizar esta acción.'

    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.rol == 'DOCENTE')


class EsAdminOAdministrativo(BasePermission):
    message = 'Acceso permitido solo para personal administrativo o administradores.'

    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.rol in ('ADMIN', 'ADMINISTRATIVO')
        )


class EsAdminODocente(BasePermission):
    message = 'Acceso permitido solo para administradores o docentes.'

    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.rol in ('ADMIN', 'DOCENTE')
        )


class SoloAdminEscribe(BasePermission):
    message = 'Solo el administrador puede modificar este recurso.'

    def has_permission(self, request, view):
        if not (request.user and request.user.is_authenticated):
            return False
        if request.method in SAFE_METHODS:
            return True
        return request.user.rol == 'ADMIN'
