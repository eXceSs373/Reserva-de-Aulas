import io
import tempfile
from datetime import datetime, time
from unittest.mock import patch
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.utils import timezone
from PIL import Image
from rest_framework.test import APITestCase

from .models import Aula, ConfiguracionSistema, Edificio, Piso, Reserva, Usuario


def make_fake_now(year=2026, month=12, day=17, hour=16, minute=30):
    tz = timezone.get_current_timezone()
    return timezone.make_aware(datetime(year, month, day, hour, minute, 0), tz)


def create_test_png_bytes():
    buf = io.BytesIO()
    img = Image.new('RGB', (40, 40), color=(0, 122, 123))
    img.save(buf, format='PNG')
    return buf.getvalue()


class ReservaAulasApiTests(APITestCase):
    def setUp(self):
        self.config = ConfiguracionSistema.get_solo()
        self.edificio = Edificio.objects.create(codigo='DD', nombre='Edificio Don Daniel', orden=1)
        self.piso = Piso.objects.create(
            edificio=self.edificio, numero=1, nombre='Piso 1', subtitulo='Primera Planta Alta', orden=1
        )
        self.aula1 = Aula.objects.create(
            piso=self.piso, codigo='DD-A01', nombre='Aula 1', tipo='AULA', capacidad=30, svg_id='DD-P1-A01'
        )
        self.aula2 = Aula.objects.create(
            piso=self.piso, codigo='DD-A02', nombre='Aula 2', tipo='AULA', capacidad=35, svg_id='DD-P1-A02'
        )

        self.admin = Usuario.objects.create_user(
            username='admin@ists.edu.ec', email='admin@ists.edu.ec', password='123456',
            first_name='Admin', last_name='ISTS', rol='ADMIN', is_staff=True
        )
        self.docente1 = Usuario.objects.create_user(
            username='doc1@ists.edu.ec', email='doc1@ists.edu.ec', password='123456',
            first_name='Maria', last_name='Lopez', rol='DOCENTE'
        )
        self.docente2 = Usuario.objects.create_user(
            username='doc2@ists.edu.ec', email='doc2@ists.edu.ec', password='123456',
            first_name='Carlos', last_name='Mendoza', rol='DOCENTE'
        )
        self.administrativo = Usuario.objects.create_user(
            username='adm@ists.edu.ec', email='adm@ists.edu.ec', password='123456',
            first_name='Luis', last_name='Herrera', rol='ADMINISTRATIVO'
        )
        self.inactivo = Usuario.objects.create_user(
            username='inactivo@ists.edu.ec', email='inactivo@ists.edu.ec', password='123456',
            first_name='No', last_name='Activo', rol='DOCENTE', is_active=False
        )

    def _login(self, email):
        resp = self.client.post('/api/auth/login/', {'email': email, 'password': '123456'}, format='json')
        self.assertEqual(resp.status_code, 200)
        return resp.data['token']

    def test_auth_y_proteccion_rutas(self):
        # Sin token -> 401
        self.assertEqual(self.client.get('/api/mapa/estado/').status_code, 401)
        # Credenciales incorrectas -> 401
        r_bad = self.client.post('/api/auth/login/', {'email': 'doc1@ists.edu.ec', 'password': 'wrong'}, format='json')
        self.assertEqual(r_bad.status_code, 401)
        # Usuario inactivo -> 403
        r_inac = self.client.post('/api/auth/login/', {'email': 'inactivo@ists.edu.ec', 'password': '123456'}, format='json')
        self.assertEqual(r_inac.status_code, 403)
        # Placeholder Microsoft -> 501
        self.assertEqual(self.client.post('/api/auth/microsoft/', {}, format='json').status_code, 501)

        # Docente no puede acceder a rutas Admin -> 403
        tok_doc = self._login('doc1@ists.edu.ec')
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {tok_doc}')
        self.assertEqual(self.client.get('/api/reportes/resumen/').status_code, 403)
        self.assertEqual(self.client.post('/api/aulas/', {}, format='json').status_code, 403)

    def test_qr_inmutable_al_editar_aula(self):
        tok_admin = self._login('admin@ists.edu.ec')
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {tok_admin}')
        qr_original = str(self.aula1.qr_token)

        r_patch = self.client.patch(
            f'/api/aulas/{self.aula1.id}/',
            {'nombre': 'Aula 1 Renovada', 'capacidad': 42, 'observaciones': 'Nuevo proyector'},
            format='json',
        )
        self.assertEqual(r_patch.status_code, 200)
        self.aula1.refresh_from_db()
        self.assertEqual(str(self.aula1.qr_token), qr_original)

        r_qr = self.client.get(f'/api/aulas/{self.aula1.id}/qr/')
        self.assertEqual(r_qr.status_code, 200)
        self.assertEqual(r_qr['Content-Type'], 'image/png')

    def test_validacion_imagenes_aula(self):
        tok_admin = self._login('admin@ists.edu.ec')
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {tok_admin}')

        # Extension invalida
        bad_txt = SimpleUploadedFile('malware.txt', b'no soy imagen', content_type='text/plain')
        r1 = self.client.patch(f'/api/aulas/{self.aula1.id}/', {'imagen': bad_txt}, format='multipart')
        self.assertEqual(r1.status_code, 400)

        # Imagen corrupta con extension png
        corrupt = SimpleUploadedFile('corrupt.png', b'not-a-real-png', content_type='image/png')
        r2 = self.client.patch(f'/api/aulas/{self.aula1.id}/', {'imagen': corrupt}, format='multipart')
        self.assertEqual(r2.status_code, 400)

        # Imagen valida en MEDIA_ROOT temporal
        with tempfile.TemporaryDirectory() as tmpdir:
            with override_settings(MEDIA_ROOT=tmpdir):
                valid_png = SimpleUploadedFile('aula.png', create_test_png_bytes(), content_type='image/png')
                r3 = self.client.patch(f'/api/aulas/{self.aula1.id}/', {'imagen': valid_png}, format='multipart')
                self.assertEqual(r3.status_code, 200)
                self.assertIsNotNone(r3.data['imagen_url'])

    def test_reservas_validaciones_solapamiento_y_concurrencia(self):
        tok_doc1 = self._login('doc1@ists.edu.ec')
        tok_doc2 = self._login('doc2@ists.edu.ec')

        fake_now = make_fake_now(2026, 12, 17, 14, 30)
        with patch('django.utils.timezone.localtime', return_value=fake_now):
            self.client.credentials(HTTP_AUTHORIZATION=f'Token {tok_doc1}')

            # Rechazar fecha futura
            r_fecha = self.client.post(
                '/api/reservas/',
                {'aula_id': self.aula1.id, 'hora_inicio': '15:00', 'hora_fin': '16:30', 'fecha': '2026-12-18'},
                format='json',
            )
            self.assertEqual(r_fecha.status_code, 400)

            # Rechazar jornada matutina deshabilitada
            r_mat = self.client.post(
                '/api/reservas/',
                {'aula_id': self.aula1.id, 'hora_inicio': '08:00', 'hora_fin': '10:00', 'jornada': 'MATUTINA'},
                format='json',
            )
            self.assertEqual(r_mat.status_code, 400)

            # Reserva valida 1h 30m (15:00 - 16:30)
            r_ok = self.client.post(
                '/api/reservas/',
                {'aula_id': self.aula1.id, 'hora_inicio': '15:00', 'hora_fin': '16:30', 'motivo': 'Web II'},
                format='json',
            )
            self.assertEqual(r_ok.status_code, 201)

            # Mismo docente intenta reservar otra aula en horario cruzado -> 409
            r_cruce_doc = self.client.post(
                '/api/reservas/',
                {'aula_id': self.aula2.id, 'hora_inicio': '16:00', 'hora_fin': '17:30'},
                format='json',
            )
            self.assertEqual(r_cruce_doc.status_code, 409)

            # Otro docente intenta reservar la misma aula en horario cruzado -> 409
            self.client.credentials(HTTP_AUTHORIZATION=f'Token {tok_doc2}')
            r_cruce_aula = self.client.post(
                '/api/reservas/',
                {'aula_id': self.aula1.id, 'hora_inicio': '15:30', 'hora_fin': '17:00'},
                format='json',
            )
            self.assertEqual(r_cruce_aula.status_code, 409)

            # Docente 2 reserva 7 horas (15:00 - 22:00) en aula 2 -> 201
            r_7h = self.client.post(
                '/api/reservas/',
                {'aula_id': self.aula2.id, 'hora_inicio': '15:00', 'hora_fin': '22:00'},
                format='json',
            )
            self.assertEqual(r_7h.status_code, 201)

    def test_checkin_qr_y_expiracion_15_minutos(self):
        tok_doc1 = self._login('doc1@ists.edu.ec')
        tok_doc2 = self._login('doc2@ists.edu.ec')

        # 16:40 -> Doc1 reserva Aula 1 (17:00 - 19:00) y Doc2 reserva Aula 2 (17:00 - 18:00)
        with patch('django.utils.timezone.localtime', return_value=make_fake_now(2026, 12, 17, 16, 40)):
            self.client.credentials(HTTP_AUTHORIZATION=f'Token {tok_doc1}')
            r1 = self.client.post(
                '/api/reservas/',
                {'aula_id': self.aula1.id, 'hora_inicio': '17:00', 'hora_fin': '19:00'},
                format='json',
            )
            self.assertEqual(r1.status_code, 201)

            self.client.credentials(HTTP_AUTHORIZATION=f'Token {tok_doc2}')
            r2 = self.client.post(
                '/api/reservas/',
                {'aula_id': self.aula2.id, 'hora_inicio': '17:00', 'hora_fin': '18:00'},
                format='json',
            )
            self.assertEqual(r2.status_code, 201)

        # 17:05 -> Doc1 escanea QR de Aula 1 -> OCUPADA
        with patch('django.utils.timezone.localtime', return_value=make_fake_now(2026, 12, 17, 17, 5)):
            self.client.credentials(HTTP_AUTHORIZATION=f'Token {tok_doc1}')
            r_in = self.client.post('/api/checkin/', {'qr_token': str(self.aula1.qr_token)}, format='json')
            self.assertEqual(r_in.status_code, 200)
            self.assertEqual(r_in.data['reserva']['estado'], 'OCUPADA')

            # Idempotente al volver a escanear
            r_in2 = self.client.post('/api/checkin/', {'qr_token': str(self.aula1.qr_token)}, format='json')
            self.assertEqual(r_in2.status_code, 200)
            self.assertTrue(r_in2.data['ya_estaba_ocupada'])

            # Doc1 intenta escanear QR del aula de Doc2 -> 403
            r_ajeno = self.client.post('/api/checkin/', {'qr_token': str(self.aula2.qr_token)}, format='json')
            self.assertEqual(r_ajeno.status_code, 403)

        # 17:16 -> Pasaron 16 min sin check-in en Aula 2 -> EXPIRADA y Aula 2 libre
        with patch('django.utils.timezone.localtime', return_value=make_fake_now(2026, 12, 17, 17, 16)):
            self.client.credentials(HTTP_AUTHORIZATION=f'Token {tok_doc2}')
            r_mapa = self.client.get('/api/mapa/estado/')
            self.assertEqual(r_mapa.status_code, 200)
            aula2_data = next(a for a in r_mapa.data['aulas'] if a['id'] == self.aula2.id)
            self.assertEqual(aula2_data['estado_visual'], 'LIBRE')

            r_late = self.client.post('/api/checkin/', {'qr_token': str(self.aula2.qr_token)}, format='json')
            self.assertEqual(r_late.status_code, 400)
