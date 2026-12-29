import { CommonModule } from '@angular/common';
import { Component, OnInit, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { RolUsuario, Usuario } from '../../models/reserva.models';
import { AulasService } from '../../services/aulas.service';
import { AuthService } from '../../services/auth.service';

@Component({
  selector: 'app-admin-usuarios',
  standalone: true,
  imports: [CommonModule, FormsModule],
  templateUrl: './admin-usuarios.html',
  styleUrl: './admin-usuarios.scss',
})
export class AdminUsuariosComponent implements OnInit {
  private aulasService = inject(AulasService);
  readonly auth = inject(AuthService);

  readonly usuarios = signal<Usuario[]>([]);
  readonly filtroRol = signal('');
  readonly busqueda = signal('');
  readonly mensaje = signal<string | null>(null);
  readonly errorMsg = signal<string | null>(null);

  readonly modalAbierto = signal(false);
  readonly editando = signal<Usuario | null>(null);
  readonly formEmail = signal('');
  readonly formNombres = signal('');
  readonly formApellidos = signal('');
  readonly formRol = signal<RolUsuario>('DOCENTE');
  readonly formCedula = signal('');
  readonly formDepto = signal('');
  readonly formTelefono = signal('');
  readonly formPassword = signal('');
  readonly formActivo = signal(true);
  readonly guardando = signal(false);

  readonly usuariosFiltrados = computed(() => {
    const rol = this.filtroRol();
    const q = this.busqueda().trim().toLowerCase();
    return this.usuarios().filter((u) => {
      if (rol && u.rol !== rol) return false;
      if (!q) return true;
      return (
        u.nombre_completo.toLowerCase().includes(q) ||
        u.email.toLowerCase().includes(q) ||
        (u.cedula || '').includes(q)
      );
    });
  });

  ngOnInit(): void {
    this.cargar();
  }

  cargar(): void {
    this.aulasService.getUsuarios().subscribe({
      next: (list) => this.usuarios.set(list),
    });
  }

  abrirNuevo(): void {
    this.editando.set(null);
    this.formEmail.set('');
    this.formNombres.set('');
    this.formApellidos.set('');
    this.formRol.set('DOCENTE');
    this.formCedula.set('');
    this.formDepto.set('');
    this.formTelefono.set('');
    this.formPassword.set('123456');
    this.formActivo.set(true);
    this.errorMsg.set(null);
    this.modalAbierto.set(true);
  }

  abrirEditar(u: Usuario): void {
    this.editando.set(u);
    this.formEmail.set(u.email);
    this.formNombres.set(u.first_name);
    this.formApellidos.set(u.last_name);
    this.formRol.set(u.rol);
    this.formCedula.set(u.cedula || '');
    this.formDepto.set(u.departamento || '');
    this.formTelefono.set(u.telefono || '');
    this.formPassword.set('');
    this.formActivo.set(u.is_active);
    this.errorMsg.set(null);
    this.modalAbierto.set(true);
  }

  guardar(): void {
    if (!this.formEmail().trim() || !this.formNombres().trim()) {
      this.errorMsg.set('El correo y el nombre son obligatorios.');
      return;
    }

    const payload: any = {
      email: this.formEmail().trim().toLowerCase(),
      first_name: this.formNombres().trim(),
      last_name: this.formApellidos().trim(),
      rol: this.formRol(),
      cedula: this.formCedula().trim() || null,
      departamento: this.formDepto().trim(),
      telefono: this.formTelefono().trim(),
      is_active: this.formActivo(),
    };
    if (this.formPassword().trim()) {
      payload.password = this.formPassword().trim();
    }

    this.guardando.set(true);
    this.errorMsg.set(null);

    const edit = this.editando();
    const obs$ = edit
      ? this.aulasService.actualizarUsuario(edit.id, payload)
      : this.aulasService.crearUsuario(payload);

    obs$.subscribe({
      next: () => {
        this.guardando.set(false);
        this.modalAbierto.set(false);
        this.mensaje.set(edit ? 'Usuario actualizado.' : 'Cuenta creada y habilitada.');
        this.cargar();
      },
      error: (err) => {
        this.guardando.set(false);
        const msg =
          err?.error?.detail ||
          err?.error?.email?.[0] ||
          err?.error?.cedula?.[0] ||
          'No se pudo guardar el usuario.';
        this.errorMsg.set(msg);
      },
    });
  }

  toggleEstado(u: Usuario): void {
    this.aulasService
      .actualizarUsuario(u.id, { is_active: !u.is_active })
      .subscribe({
        next: () => {
          this.mensaje.set(
            u.is_active ? `Cuenta de ${u.nombre_completo} desactivada.` : `Cuenta de ${u.nombre_completo} activada.`
          );
          this.cargar();
        },
      });
  }
}
