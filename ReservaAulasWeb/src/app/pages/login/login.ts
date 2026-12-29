import { CommonModule } from '@angular/common';
import { Component, OnInit, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { ActivatedRoute, Router } from '@angular/router';
import { AuthService } from '../../services/auth.service';
import { ThemeService } from '../../services/theme.service';

@Component({
  selector: 'app-login',
  standalone: true,
  imports: [CommonModule, ReactiveFormsModule],
  templateUrl: './login.html',
  styleUrl: './login.scss',
})
export class LoginComponent implements OnInit {
  private fb = inject(FormBuilder);
  private auth = inject(AuthService);
  private router = inject(Router);
  private route = inject(ActivatedRoute);
  readonly theme = inject(ThemeService);

  readonly cargando = signal(false);
  readonly errorMsg = signal<string | null>(null);
  readonly verPassword = signal(false);
  readonly avisoMicrosoft = signal(false);

  private returnUrl: string | null = null;

  readonly form = this.fb.nonNullable.group({
    email: ['', [Validators.required, Validators.email]],
    password: ['', [Validators.required, Validators.minLength(4)]],
  });

  ngOnInit(): void {
    this.returnUrl = this.route.snapshot.queryParamMap.get('returnUrl');
  }

  onSubmit(): void {
    if (this.form.invalid || this.cargando()) {
      this.form.markAllAsTouched();
      return;
    }
    this.cargando.set(true);
    this.errorMsg.set(null);

    const { email, password } = this.form.getRawValue();
    this.auth.login(email, password).subscribe({
      next: (resp) => {
        this.cargando.set(false);
        const destino =
          this.returnUrl && this.returnUrl !== '/login'
            ? this.returnUrl
            : this.auth.obtenerRutaPorDefecto(resp.usuario.rol);
        this.router.navigateByUrl(destino);
      },
      error: (err: Error) => {
        this.cargando.set(false);
        this.errorMsg.set(err.message);
      },
    });
  }

  mostrarInfoMicrosoft(): void {
    this.avisoMicrosoft.set(true);
  }
}
