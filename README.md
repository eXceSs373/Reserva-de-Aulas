# 🏫 Plataforma Web de Reserva de Aulas — ISTS

Sistema web institucional para la gestión, visualización en mapa interactivo, reserva y validación por código QR de aulas y laboratorios del **Instituto Superior Tecnológico Sudamericano (ISTS)** en sus sedes **Edificio Don Daniel** y **Edificio Status**.

> Documentación técnica completa, arquitectura, reglas de negocio y manual de usuario: consulta [MANUAL_SISTEMA_RESERVA_AULAS.md](../Pagina%20Web%202%20Archivos/MANUAL_SISTEMA_RESERVA_AULAS.md).

---

## 📁 Estructura del Proyecto

- `ServidorReservaAulas/` — Backend REST en **Django 6 + Django REST Framework + PyMySQL**
- `ReservaAulasWeb/` — Frontend SPA en **Angular 22 + SCSS + Chart.js + html5-qrcode**

---

## 🛠️ Requisitos Previos

1. **Node.js** (v20+) y **npm**
2. **Python** (3.10+)
3. **Laragon** con **MySQL** en ejecución (`localhost:3306`, usuario `root`, sin contraseña)
4. **Angular CLI** (`npm install -g @angular/cli`)

---

## 🚀 Puesta en Marcha

### 1. Base de Datos (Laragon / MySQL)
Crea la base de datos en Laragon (HeidiSQL o consola MySQL):

```sql
CREATE DATABASE reserva_aulas_ists_db
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;
```

### 2. Backend Django (`ServidorReservaAulas`)

```powershell
cd ServidorReservaAulas
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_inicial
python manage.py runserver 0.0.0.0:8000
```

*(Si PowerShell bloquea `Activate.ps1`, ejecuta antes: `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass`)*

### 3. Frontend Angular (`ReservaAulasWeb`)

En otra terminal:

```powershell
cd ReservaAulasWeb
npm install
npm start
```

Abre el navegador en: **`http://localhost:4200/`**

---

## 👥 Credenciales de Prueba

Contraseña para todas las cuentas de prueba: **`123456`**

| Rol | Correo | Contraseña | Acceso principal |
| :--- | :--- | :--- | :--- |
| **Administrador** | `admin@ists.edu.ec` | `123456` | Gestión de aulas, fotos, equipamiento, QR, reportes y usuarios |
| **Docente 1** | `docente1@ists.edu.ec` | `123456` | Mapa, reservas (15:00–22:00), contador y check-in QR |
| **Docente 2** | `docente2@ists.edu.ec` | `123456` | Mapa, reservas (15:00–22:00), contador y check-in QR |
| **Docente 3** | `docente3@ists.edu.ec` | `123456` | Mapa, reservas (15:00–22:00), contador y check-in QR |
| **Administrativo** | `administ@ists.edu.ec` | `123456` | Mapa en tiempo real y localizador de docentes |
