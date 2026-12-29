import { Routes } from '@angular/router';
import { authGuard } from './guards/auth.guard';
import { guestGuard } from './guards/guest.guard';
import { roleGuard } from './guards/role.guard';
import { AdminAulasComponent } from './pages/admin-aulas/admin-aulas';
import { AdminReportesComponent } from './pages/admin-reportes/admin-reportes';
import { AdminUsuariosComponent } from './pages/admin-usuarios/admin-usuarios';
import { CheckinQrComponent } from './pages/checkin-qr/checkin-qr';
import { LocalizadorDocentesComponent } from './pages/localizador-docentes/localizador-docentes';
import { LoginComponent } from './pages/login/login';
import { MapaAulasComponent } from './pages/mapa-aulas/mapa-aulas';
import { MisReservasComponent } from './pages/mis-reservas/mis-reservas';

export const routes: Routes = [
  {
    path: '',
    redirectTo: 'mapa',
    pathMatch: 'full',
  },
  {
    path: 'login',
    component: LoginComponent,
    canActivate: [guestGuard],
  },
  {
    path: 'mapa',
    component: MapaAulasComponent,
    canActivate: [authGuard],
  },
  {
    path: 'mis-reservas',
    component: MisReservasComponent,
    canActivate: [authGuard, roleGuard],
    data: { roles: ['DOCENTE'] },
  },
  {
    path: 'checkin',
    component: CheckinQrComponent,
    canActivate: [authGuard, roleGuard],
    data: { roles: ['DOCENTE'] },
  },
  {
    path: 'checkin/:token',
    component: CheckinQrComponent,
    canActivate: [authGuard, roleGuard],
    data: { roles: ['DOCENTE'] },
  },
  {
    path: 'localizador',
    component: LocalizadorDocentesComponent,
    canActivate: [authGuard, roleGuard],
    data: { roles: ['ADMIN', 'ADMINISTRATIVO'] },
  },
  {
    path: 'admin/aulas',
    component: AdminAulasComponent,
    canActivate: [authGuard, roleGuard],
    data: { roles: ['ADMIN'] },
  },
  {
    path: 'admin/reportes',
    component: AdminReportesComponent,
    canActivate: [authGuard, roleGuard],
    data: { roles: ['ADMIN'] },
  },
  {
    path: 'admin/usuarios',
    component: AdminUsuariosComponent,
    canActivate: [authGuard, roleGuard],
    data: { roles: ['ADMIN'] },
  },
  {
    path: '**',
    redirectTo: 'mapa',
  },
];
