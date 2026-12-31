# ALPHA-1 HUD · pendientes

Ideas evaluadas y aparcadas.

## Hecho después de evaluarlo

- **Pantalla de inicio de sesión:** `scripts/login-theme.sh apply|restore`
  (fondo, tema oscuro y fuente en slick-greeter, sin paquetes nuevos).
  Queda fuera un *greeter* propio con el diseño de la pantalla de bloqueo:
  necesitaría `gir1.2-lightdm-1`, registrarlo en LightDM y no se puede probar
  sin cerrar sesión; un fallo dejaría sin acceso gráfico.

## Para evaluar más adelante

### Animaciones de ventanas

- **Estado:** descartado en Linux Mint 22.3, a reevaluar en otra distribución.
- **Qué sería:** ventanas que aparecen, se cierran y se mueven con animación
  (escala / deslizamiento), como en Hyprland.
- **Por qué no ahora:** hace falta Picom 11 o posterior (animaciones con
  reglas en la v12) y Mint 22.3 solo empaqueta la 10.2. Habría que
  compilarlo (no están instalados `meson` ni `ninja`) y sustituir el
  compositor del sistema, que es justo la pieza que causó el consumo de CPU
  y memoria de Xorg con el backend `xrender`.
- **Cuándo sí:** en una distribución que empaquete Picom >= 12 (Arch,
  Fedora reciente, Debian 13 / Ubuntu 25.04 o posteriores: comprobar con
  `picom --version`). Entonces basta con añadir un bloque `animations` a
  `picom/picom.conf` y probar que el backend `glx` sigue sin fugas
  (`grep Shmem /proc/meminfo` estable durante unos minutos).
- **Alternativa sin compilar:** ninguna fiable en i3; los *forks* con
  animaciones (pijulius, FT-Labs) también hay que compilarlos.
