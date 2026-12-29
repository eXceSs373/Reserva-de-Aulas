from django.core.management.base import BaseCommand

from api.services import sincronizar_estados_reservas


class Command(BaseCommand):
    help = 'Expira reservas pendientes sin check-in QR tras la tolerancia y finaliza clases vencidas.'

    def handle(self, *args, **options):
        resultado = sincronizar_estados_reservas()
        self.stdout.write(
            self.style.SUCCESS(
                f"Sincronización completada: {resultado['expiradas']} expiradas, "
                f"{resultado['finalizadas']} finalizadas."
            )
        )
