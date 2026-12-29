import { Injectable, signal } from '@angular/core';

@Injectable({
  providedIn: 'root',
})
export class ThemeService {
  private readonly STORAGE_KEY = 'ists_reserva_theme';
  readonly isDark = signal<boolean>(false);

  constructor() {
    this.cargarTemaInicial();
  }

  private cargarTemaInicial(): void {
    if (typeof localStorage === 'undefined' || typeof document === 'undefined') {
      return;
    }
    const saved = localStorage.getItem(this.STORAGE_KEY);
    const dark = saved === 'dark';
    this.aplicarTema(dark);
  }

  toggleTheme(): void {
    this.aplicarTema(!this.isDark());
  }

  aplicarTema(dark: boolean): void {
    this.isDark.set(dark);
    if (typeof document !== 'undefined') {
      document.body.classList.toggle('dark-theme', dark);
    }
    if (typeof localStorage !== 'undefined') {
      localStorage.setItem(this.STORAGE_KEY, dark ? 'dark' : 'light');
    }
  }
}
