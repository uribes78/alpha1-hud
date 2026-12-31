# ALPHA-1 // GRID OS

Tema HUD para **i3** (estética Tron 2010 / Jason Bourne): barra Polybar,
compositor Picom, notificaciones Dunst, menús Rofi, fondo generado por código y
un lanzador de aplicaciones en abanico con dos interfaces equivalentes
(Qt 6 / QML y GTK 3).

Pensado para Linux Mint 22.x / Ubuntu 24.04 (i3 ≥ 4.22, Polybar ≥ 3.7,
Picom ≥ 10, Rofi 1.7, Dunst 1.9).

![Escritorio](docs/preview-desktop.png)

| Lanzador en abanico | Centro de control |
| --- | --- |
| ![Lanzador](docs/preview-launcher.png) | ![Centro de control](docs/preview-control.png) |
| **Calendario** | **Notificaciones** |
| ![Calendario](docs/preview-calendar.png) | ![Notificaciones](docs/preview-notify.png) |
| **Chuleta de atajos (rofi)** | **Menú de energía** |
| ![Rofi](docs/preview-rofi.png) | ![Energía](docs/preview-power.png) |
| **Pantalla de bloqueo** | |
| ![Bloqueo](docs/preview-lock.png) | |

## Instalación

```bash
./install.sh --deps          # instala los paquetes con apt (pide sudo) y luego el tema
./install.sh --deps --no-qt  # igual, sin Qt: el lanzador usa su interfaz GTK 3
./install.sh                 # solo crea/actualiza los enlaces simbólicos
./install.sh --no-gtk        # igual, sin cambiar el tema de las aplicaciones GTK
./install.sh --uninstall
```

El instalador **no copia nada**: enlaza las carpetas del repositorio dentro de
`~/.config`, así que el repositorio debe quedarse donde está.

| Enlace | Apunta a |
| --- | --- |
| `~/.config/alpha-hud` | raíz del repositorio |
| `~/.config/i3` | `i3/` |
| `~/.config/polybar` | `polybar/` |
| `~/.config/picom` | `picom/` |
| `~/.config/dunst` | `dunst/` |
| `~/.config/rofi` | `rofi/` |
| `~/.config/kitty` | `kitty/` |
| `~/.local/bin/alpha-launcher` | `bin/alpha-launcher` |
| `~/.local/bin/alpha-panel` | `bin/alpha-panel` |

Lo que ya exista en esas rutas se mueve a `<ruta>.bak-AAAAMMDD-HHMMSS` (nunca se
borra) y `--uninstall` restaura el backup más reciente.

Además aplica un tema oscuro a las aplicaciones GTK (ver
[Aplicaciones GTK](#aplicaciones-gtk)); `--uninstall` también lo deshace.

Después cierra sesión y entra en la sesión «i3» (o pulsa `Super+Shift+R` si ya
estás dentro).

### Paquetes

`./install.sh --deps` instala esto:

```bash
sudo apt install i3 i3lock xsecurelock xss-lock kitty polybar picom dunst rofi \
    libnotify-bin libgtk-3-bin xclip xdotool wmctrl dex dconf-cli \
    x11-xserver-utils x11-utils feh nitrogen maim slop ffmpeg pamixer \
    power-profiles-daemon \
    pulseaudio-utils brightnessctl playerctl papirus-icon-theme \
    network-manager-gnome python3-pil python3-gi python3-gi-cairo gir1.2-gtk-3.0

# Opcional (se omite con --no-qt): lanzador con Qt 6 / QML
sudo apt install python3-pyqt6 python3-pyqt6.qtqml python3-pyqt6.qtquick \
    qml6-module-qtquick qml6-module-qtquick-window qml6-module-qtqml \
    qml6-module-qtqml-workerscript
```

### Fuente

Todo el tema usa **JetBrainsMono Nerd Font** (tipografía e iconos). No está en
los repositorios de apt:

```bash
mkdir -p ~/.local/share/fonts
cd ~/.local/share/fonts
curl -fLO https://github.com/ryanoasis/nerd-fonts/releases/latest/download/JetBrainsMono.tar.xz
tar -xf JetBrainsMono.tar.xz && rm JetBrainsMono.tar.xz
fc-cache -f
```

## Atajos de teclado

`Super` es la tecla Windows.

| Atajo | Acción |
| --- | --- |
| `Super+Enter` | Terminal (kitty; si falta, la primera disponible) |
| `Super+Espacio` | Abrir / cerrar el abanico de aplicaciones |
| `Super+D` | Rofi: aplicaciones |
| `Super+Shift+D` | Rofi: ejecutar orden |
| `Super+Tab` | Rofi: ventanas |
| `Super+N` | Centro de control y notificaciones |
| `Super+C` | Reloj y calendario |
| `Ctrl+Impr` | Grabar la pantalla en vídeo (otra vez: parar) |
| `Ctrl+Shift+Impr` | Grabar una zona |
| `Super+Ctrl+Impr` | Grabar la ventana activa |
| `Super+O` | Salida y entrada de sonido |
| `Super+P` | Pantallas: portátil / externa / extender / duplicar |
| `Super+Shift+P` | Solo la pantalla del portátil (emergencia) |
| `Super+F12` | Terminal desplegable |
| `Super+X` | Calculadora |
| `Super+.` | Emojis |
| `Super+I` | Redes Wi-Fi |
| `Super+Shift+V` | Historial del portapapeles |
| `Super+T` | Mosaico automático sí / no |
| `Super+F1` | Chuleta de atajos (escribe para filtrar) |
| `Super+Shift+E` | Menú de energía (reiniciar, apagar y salir piden confirmación) |
| `Super+Shift+X` | Bloquear pantalla |
| `Impr` / `Shift+Impr` / `Super+Impr` | Captura completa / de área / de la ventana activa |
| `Super+Shift+Q` | Cerrar ventana |
| `Super+Shift+C` / `Super+Shift+R` | Recargar configuración / reiniciar i3 |
| `Super+H J K L` o flechas | Mover el foco |
| `Super+Shift+H J K L` o flechas | Mover la ventana |
| `Super+A` / `Super+Shift+A` | Foco al contenedor padre / hijo |
| `Super+B` / `Super+V` | Dividir en horizontal / vertical |
| `Super+S` / `Super+W` / `Super+E` | Apilado / pestañas / mosaico |
| `Super+F` / `Super+Shift+F` | Pantalla completa / global |
| `Super+Shift+Espacio` | Flotante ↔ mosaico |
| `Super+1…0` | Ir al escritorio 01…10 |
| `Super+Shift+1…0` | Mover la ventana al escritorio 01…10 |
| `Super+-` / `Super+Shift+-` | Mostrar scratchpad / enviar al scratchpad |
| `Super+R` | Modo redimensionar (`H J K L` o flechas; `Esc` sale) |
| Teclas multimedia | Volumen, micrófono, reproducción y brillo con OSD |

Las capturas se guardan en `Screenshots/` dentro de tu carpeta de imágenes
(`~/Imágenes`, `~/Pictures`…) y se copian al portapapeles.

La pantalla se bloquea sola al suspender, al cerrar la tapa y tras 10 minutos
sin actividad (los tiempos están en `scripts/autostart.sh`). El bloqueo usa el
fondo HUD; escribe la contraseña y pulsa `Enter`.

En portátiles: aviso de batería baja al 15 % y crítico al 7 %
(`scripts/battery-watch.sh`), «tocar para hacer clic» en el touchpad
(`scripts/touchpad.sh`) y un módulo de brillo en la barra que se ajusta con la
rueda del ratón. Las teclas de brillo funcionan sin estar en el grupo `video`.

### La barra

Es una barra flotante en «islas»:

| Isla | Contenido | Ratón |
| --- | --- | --- |
| `GRID` | Botón del abanico | clic: abrir / cerrar |
| Escritorios | Número e iconos de las aplicaciones abiertas en cada uno; el activo en cian | clic: ir · rueda sobre la barra: anterior / siguiente |
| Centro | Título de la ventana activa | clic: selector de ventanas |
| Estado | Volumen, brillo y batería | rueda: ajustar · clic: centro de control · clic derecho en volumen: mezclador |
| Reloj | Fecha y hora | clic: calendario |
| Sistema | Bandeja, campana con el nº de notificaciones y controles | clic: centro de control · clic derecho: no molestar |

CPU, memoria, disco y red ya no ocupan sitio en la barra: están en el centro
de control. Los iconos por aplicación se configuran en
`polybar/app-icons.json` (expresión regular sobre la clase de la ventana →
glifo). La barra anterior, de ancho completo, sigue disponible:

```bash
BAR_CONFIG=config.classic.ini ~/.config/polybar/launch.sh
```

### Centro de control y calendario

```bash
alpha-panel control     # Super+N, o clic en la última isla de la barra
alpha-panel calendar    # Super+C, o clic en el reloj
alpha-panel close
```

Repetir la orden cierra el panel; también se cierra con `Esc` o al hacer clic
fuera. No deja ningún proceso en segundo plano.

El centro de control reúne:

- **Interruptores**: Wi-Fi, Bluetooth, no molestar, luz nocturna (tono cálido
  con `xrandr`, sin instalar nada), sonido y micrófono.
- **Deslizadores** de volumen y brillo.
- **Salida y entrada de sonido**: muestra el dispositivo en uso; un clic pasa
  al siguiente (altavoces, auriculares Bluetooth, HDMI…).
- **Energía**: perfil de ahorro, equilibrado o rendimiento
  (`power-profiles-daemon`; la fila no aparece si no está).
- **Pantallas**: abre el menú de pantallas.
- **Reproductor** (aparece si hay música o vídeo sonando; usa `playerctl`).
- **Sistema**: CPU, memoria, disco, batería y red.
- **Notificaciones**: el historial de Dunst, con borrado individual y
  «borrar todo». Los avisos de volumen y brillo no se guardan.
- Botones de bloqueo y menú de energía en la cabecera.

### Pantalla de bloqueo

`Super+Shift+X` (o 10 minutos sin actividad, con un aviso 30 s antes) bloquea
la sesión. Con `xsecurelock` instalado la pantalla es viva: reloj digital,
fecha e indicador de batería sobre el fondo del HUD oscurecido; la dibuja
`widgets/saver_alpha.py` y la contraseña la comprueba `xsecurelock`. Pulsa una
tecla y escribe la contraseña en el cuadro que aparece en el centro.

Sin `xsecurelock` se usa `i3lock` con una imagen fija (sin reloj). Para
forzarlo: `ALPHA_LOCKER=i3lock`. Mientras está bloqueado no se muestran
notificaciones; aparecen al desbloquear.

### Pantalla de inicio de sesión

Opcional y aparte del instalador, porque necesita `sudo`:

```bash
sudo ~/.config/alpha-hud/scripts/login-theme.sh apply     # aplicar
sudo ~/.config/alpha-hud/scripts/login-theme.sh restore   # deshacer
~/.config/alpha-hud/scripts/login-theme.sh status
```

Pone el fondo ALPHA-1, un tema oscuro y la letra JetBrains Mono en la pantalla
de acceso de Linux Mint (LightDM + slick-greeter), sin instalar nada. La
disposición (lista de usuarios y cuadro de contraseña) es la de slick-greeter.
Copia el fondo y la fuente a carpetas del sistema, porque la pantalla de
acceso no puede leer tu carpeta personal, y escribe
`/etc/lightdm/slick-greeter.conf`; `restore` quita las tres cosas. Para verlo
sin cerrar sesión: `dm-tool add-nested-seat`. Tras cambiar el color de acento,
ejecuta `apply` otra vez.

### Utilidades rápidas

Todas salen en rofi con el tema del HUD (`scripts/hudtool.py`):

- **Calculadora** (`Super+X`): escribe `1250*1.16`, `sqrt(2)`, `15% * 480`,
  `2^10`… El resultado se copia al portapapeles.
- **Emojis** (`Super+.`): búsqueda en español; Intro copia el emoji.
- **Wi-Fi** (`Super+I`): lista de redes, conectar (pide la clave si hace
  falta), desconectar y apagar la radio.
- **Sonido** (`Super+O`): elegir el dispositivo de salida y el de entrada;
  lo que ya está sonando se pasa al nuevo.
- **Pantallas** (`Super+P`): solo el portátil, solo la externa, extender
  (derecha, izquierda o encima) o duplicar. Tras cambiar pregunta si se ve
  bien y, si no contestas en 15 s, vuelve sola a «solo el portátil».
  `Super+Shift+P` hace eso mismo sin preguntar, por si la pantalla queda en
  negro. Con más de un monitor externo usa el primero.
- **Portapapeles** (`Super+Shift+V`): los últimos 50 textos copiados; Intro
  vuelve a copiar uno, `Alt+Supr` borra el historial. Se guarda solo en
  memoria (`$XDG_RUNTIME_DIR`, se borra al cerrar la sesión), con permisos
  600, y se salta lo que copian los gestores de contraseñas que lo indican.
  Para no tener historial, comenta la línea `clip-daemon` de
  `scripts/autostart.sh`.

### Grabación de pantalla

`Ctrl+Impr` graba toda la pantalla, `Ctrl+Shift+Impr` una zona que eliges y
`Super+Ctrl+Impr` la ventana activa (`scripts/record.sh`, con `ffmpeg`). La
misma tecla la detiene; mientras graba, la barra muestra `● REC mm:ss` en rojo
y un clic ahí también la para. El vídeo (MP4) queda en `Vídeos/Grabaciones` y
su ruta se copia al portapapeles. Con `ALPHA_RECORD_AUDIO=1` graba también el
sonido del sistema.

### Luz nocturna con horario

El interruptor «Luz nocturna» del centro de control la enciende y apaga; con
**clic derecho** (o `hudtool.py night`) se elige un horario: uno de los
propuestos o el que escribas (`21:30-06:45`). Con horario se enciende y se
apaga sola a esas horas y al iniciar sesión; un cambio manual entre medias se
respeta hasta la hora siguiente. El horario se guarda en
`~/.local/state/alpha-hud/nightlight.conf`.

### Mosaico automático y terminal desplegable

- **Mosaico automático** (`scripts/autotile.py`): cada ventana nueva parte a
  la actual por su lado más largo, así que casi nunca hace falta `Super+B` /
  `Super+V`. `Super+T` lo activa o desactiva al vuelo.
- **Terminal desplegable** (`Super+F12`): baja desde la barra y se esconde
  con la misma tecla, en cualquier escritorio; lo que haya dentro sigue ahí.
  Tamaño con `ALPHA_DROPDOWN_WIDTH` / `ALPHA_DROPDOWN_HEIGHT` (en %).

### Escritorio con datos reales

`widgets/alpha_desktop.py` sustituye las lecturas de adorno del fondo
(AZIMUTH, RANGE, brújula…) por datos de verdad en el mismo sitio: equipo y
red, fecha, tiempo encendido, carga, CPU y temperatura, memoria, batería,
Wi-Fi, hora, velocidad de red e IP. Lee de `/proc` y `/sys` cada 2 s y solo
repinta lo que cambia.

```bash
~/.config/alpha-hud/widgets/alpha_desktop.py toggle   # quitar / poner
```

Para dejar el fondo fijo, comenta su línea en `scripts/autostart.sh`.

### Dentro del abanico

**Escribe para buscar**: con el abanico abierto, teclea el nombre de una
aplicación (`fire`, `calc`…). Salen primero las del abanico y luego el resto
de las instaladas; `←` `→` eligen, `Intro` lanza, `Retroceso` borra y `Esc`
vuelve a los canales.

| Tecla | Acción |
| --- | --- |
| `←` `→` (o `H` `L`) | Navegar entre categorías o aplicaciones |
| `Enter` / `Espacio` / `↓` | Abrir la categoría · `Enter` lanza la aplicación |
| `1…9` | Abrir la categoría por número |
| `↑` / `Retroceso` | Volver a las categorías |
| `Esc` o clic fuera | Volver / cerrar |

## Lanzador en abanico

Un proceso persistente (`alpha-launcher daemon`) mantiene el botón flotante y
se controla por un socket Unix:

```bash
alpha-launcher toggle | open | close | status | quit
alpha-launcher restart                # relee config.json
alpha-launcher daemon --foreground    # en primer plano, para depurar
```

### Qt o GTK

El lanzador tiene dos interfaces que se ven y se manejan igual y leen el mismo
`config.json`:

| Backend | Necesita | Archivo |
| --- | --- | --- |
| `qt` | `python3-pyqt6*` y `qml6-module-*` (o PySide6) | `launcher/backend_qt.py` + `launcher/qml/` |
| `gtk` | `python3-gi`, `python3-gi-cairo`, `gir1.2-gtk-3.0` (de serie en Mint y Ubuntu) | `launcher/backend_gtk.py` |

Se elige con `"backend"` en `config.json`: `"auto"` (por defecto: Qt si está
instalado y, si no, GTK), `"qt"` o `"gtk"`. La variable de entorno
`ALPHA_LAUNCHER_BACKEND` tiene prioridad. `~/.cache/alpha-hud/launcher.log`
dice cuál está en uso.

Sin compositor (Picom parado) el backend GTK abre el panel como una ventana
opaca y se cierra al perder el foco; con Qt hace falta Picom para la
transparencia.

Si cambias el aspecto del abanico, hazlo en los dos: `qml/*.qml` y
`backend_gtk.py` comparten las mismas fórmulas y colores, pero no el código.

### Configuración

Las categorías y aplicaciones se editan en `launcher/config.json`. Cada
aplicación lleva `label`, `glyph` (código de Nerd Font) y **una** de estas dos:

```json
{ "label": "Firefox",  "glyph": "\uf269", "desktop": "firefox.desktop" }
{ "label": "Papelera", "glyph": "\uf1f8", "cmd": "nemo trash:///" }
```

- `desktop`: id del `.desktop` (búscalo en `/usr/share/applications` o
  `~/.local/share/applications`).
- `cmd`: orden de shell.
- `anchor`: `top-left` (botón en la esquina) o `top-center`.
- `fan_radius` / `apps_radius`: radio de cada arco; `sizes` define el tamaño
  del panel para cada ancla.

- `hide_missing`: con `true` (por defecto) las aplicaciones que no están
  instaladas no se muestran, y una categoría que se queda vacía tampoco. Lo
  ocultado queda anotado en `~/.cache/alpha-hud/launcher.log`.

- `autohide`: con `true` (por defecto) el botón flotante se esconde cuando
  una ventana ocupa su sitio en el escritorio visible y reaparece cuando el
  hueco queda libre. Escondido, el abanico se sigue abriendo con
  `Super+Espacio` o con el botón `GRID` de la barra, y se vuelve a esconder al
  cerrarlo. Con `false` el botón queda siempre encima de las ventanas.

Tras editar el archivo: `alpha-launcher restart`.

## Estructura

```
i3/config                 punto de entrada: variables ($mod, paleta, escritorios)
i3/conf.d/00-theme.conf   fuente, gaps, bordes y colores de ventana
i3/conf.d/10-keybindings.conf
i3/conf.d/20-window-rules.conf   flotantes y asignación de apps a escritorios
i3/conf.d/30-autostart.conf      llama a scripts/autostart.sh
polybar/                  barra en islas (config.ini), barra clásica (config.classic.ini),
                          launch.sh, app-icons.json y scripts de los módulos
picom/picom.conf          esquinas redondeadas, sombras, desenfoque, fading
dunst/dunstrc             notificaciones y OSD de volumen/brillo
rofi/                     config.rasi + temas hud.rasi y power.rasi
kitty/kitty.conf          terminal con la paleta del tema
widgets/alpha_panel.py    centro de control y calendario (GTK 3)
widgets/alpha_desktop.py  lecturas reales sobre el fondo
widgets/saver_alpha.py    pantalla de bloqueo (reloj y batería) para xsecurelock
scripts/hudtool.py        calculadora, emojis, Wi-Fi y portapapeles (rofi)
scripts/autotile.py       mosaico automático
scripts/dropdown.sh       terminal desplegable
scripts/accent.py         cambio del color de acento
scripts/login-theme.sh    tema para la pantalla de inicio de sesión (sudo)
ROADMAP.md                ideas pendientes
launcher/                 alpha_launcher.py (CLI), alpha_core.py, backend_qt.py + qml/,
                          backend_gtk.py y config.json
scripts/                  autostart, terminal, fondo, bloqueo, volumen, brillo,
                          capturas, energía, tema GTK, chuleta de atajos,
                          batería y touchpad
wallpaper/                fondo PNG y el generador (Pillow)
bin/alpha-launcher        CLI del lanzador
```

`scripts/autostart.sh` arranca, sin duplicar procesos: fondo, Picom, Polybar,
Dunst, los iconos de bandeja (`nm-applet`, `blueman-applet`), el daemon del
lanzador, un agente polkit y `xss-lock` (bloqueo). Para lanzar también las aplicaciones de autoarranque del sistema
descomenta la línea de `dex` al final de ese script.

## Personalización

### Paleta

| Nombre | Color | Uso |
| --- | --- | --- |
| bg | `#070d12` | fondo |
| panel | `#0b141b` | paneles y tarjetas |
| raised | `#0f1d27` | elementos elevados |
| line | `#1c3340` | bordes inactivos |
| cyan | `#52e3ff` | acento |
| cyan dim | `#2b93ad` | acento secundario |
| ice | `#e8f7ff` | texto principal |
| steel | `#8fb3c4` | texto secundario |
| dim | `#567383` | texto tenue |
| amber | `#ffb454` | aviso |
| red | `#ff4d5e` | alerta |
| green | `#58f5b0` | correcto / cargando |

No hay un archivo único de colores: para cambiar el acento hay que repetirlo en

- `i3/config` (`#RRGGBB`)
- `polybar/config.ini` (**`#AARRGGBB`**, alfa primero) y `polybar/scripts/*.sh`
  (`#RRGGBB` dentro de las etiquetas `%{F…}`)
- `rofi/themes/*.rasi` y `dunst/dunstrc` (**`#RRGGBBAA`**, alfa al final)
- `launcher/qml/*.qml` (`#AARRGGBB`) y `launcher/backend_gtk.py` (constantes al principio)
- `kitty/kitty.conf` (`#RRGGBB`) y `widgets/alpha_panel.py` (bloque `CSS`)
- `picom/picom.conf` (solo la sombra)
- `wallpaper/generate_wallpaper.py` (tabla `PAL`, en RGB)

### Color de acento

```bash
~/.config/alpha-hud/scripts/accent.py            # acento actual y lista
~/.config/alpha-hud/scripts/accent.py amber      # amber, green, red, violet, ice, cyan
~/.config/alpha-hud/scripts/accent.py '#ff8fd0'  # cualquier color
```

Cambia el cian por otro color en la barra, el abanico, los paneles, rofi,
las notificaciones, los bordes de i3, la terminal y el fondo, regenera el
fondo y recarga la sesión. `accent.py cyan` lo deja como estaba. El acento en
uso queda en `accent.json`.

### Fondo

```bash
python3 wallpaper/generate_wallpaper.py --size 2560x1440 --out wallpaper/alpha1-hud-1920x1080.png
~/.config/alpha-hud/scripts/wallpaper.sh
```

Necesita Pillow (`python3-pil`). `scripts/wallpaper.sh` siempre aplica
`wallpaper/alpha1-hud-1920x1080.png`, así que conserva ese nombre o cambia la
ruta en el script. La imagen de bloqueo se genera sola a la resolución de la
pantalla en `~/.cache/alpha-hud/lock-<ancho>x<alto>.png`; bórrala para
regenerarla.

### Aplicaciones GTK

`scripts/gtk-theme.sh apply` (lo ejecuta el instalador) pone las aplicaciones
GTK en oscuro: tema `Mint-Y-Dark-Aqua` (o `Adwaita-dark` si no está), iconos
`Papirus-Dark` y cursor `Bibata-Modern-Ice`. Escribe
`~/.config/gtk-3.0/settings.ini` y tres claves de
`org.gnome.desktop.interface`; los valores anteriores se guardan en
`~/.local/state/alpha-hud/` y vuelven con `scripts/gtk-theme.sh restore`.
Las aplicaciones ya abiertas lo toman al reiniciarse. Las aplicaciones Qt no
se tocan.

### Otros ajustes habituales

- **Terminal**: `scripts/terminal.sh` usa kitty y, si no está, alacritty,
  wezterm, gnome-terminal o la terminal por defecto. Exporta `TERMINAL` para
  forzar otra. Solo kitty recibe los colores del tema (`kitty/kitty.conf`).
- **Escritorios por aplicación**: `i3/conf.d/20-window-rules.conf`
  (02 navegador y correo, 08 juegos, 09 mensajería).
- **Compositor**: `picom/picom.conf` usa `backend = "glx"`. No lo cambies a
  `xrender` en un equipo real: con este tema picom 10 pierde ~12 MB/s de
  memoria gráfica y deja Xorg al 70-90 % de CPU (ver la nota del archivo).
- **Atajos**: al cambiar uno en `i3/conf.d/10-keybindings.conf`, actualiza
  también la chuleta de `scripts/keys.sh`.
- **Distribución del teclado**: el tema no la toca; se mantiene la del sistema.

## Solución de problemas

Los logs están en `~/.cache/alpha-hud/` (`polybar.log`, `picom.log`,
`dunst.log`, `launcher.log`, `launch.log`).

| Síntoma | Qué mirar |
| --- | --- |
| Cuadros en lugar de iconos | Falta JetBrainsMono Nerd Font (`fc-list \| grep -i jetbrains`) |
| No aparece la barra | `~/.config/polybar/launch.sh` y `polybar.log` |
| No aparece el botón flotante | `alpha-launcher daemon --foreground` muestra el error; prueba el otro backend con `ALPHA_LAUNCHER_BACKEND=gtk` (o `qt`) |
| Las islas de la barra tienen un escalón o una junta en los extremos | Ajusta el tamaño de `font-2` en `polybar/config.ini` (tapas redondas) |
| La pantalla parece «congelada» tras un rato sin usarla | Es el bloqueo por inactividad (10 min): escribe tu contraseña y pulsa Intro. Sale un aviso 30 s antes; los tiempos están en `scripts/autostart.sh` (`xset s`) |
| El centro de control no abre | Ejecuta `alpha-panel control` en una terminal para ver el error |
| No aparecen iconos en la bandeja | Hace falta Polybar ≥ 3.7 (`polybar --version`) |
| Sin transparencias ni esquinas redondeadas | Picom no está en marcha: `picom.log` |
| Xorg consume mucha CPU o la memoria «compartida» de `free` crece sin parar | Picom con `backend = "xrender"`: vuelve a `glx` |
| El abanico se queda congelado | Pon `use-damage = false` en `picom/picom.conf` |
| i3 avisa de un error al arrancar | `i3 -C -c ~/.config/i3/config` |
| Falta una app en el abanico | No está instalada o su id `.desktop` es otro: mira `launcher.log` |

Limitaciones conocidas:

- Con varios monitores la bandeja del sistema solo aparece en una barra.
- El lanzador en abanico solo se dibuja en el monitor principal (Polybar sí
  abre una barra por monitor).

## Licencia

ALPHA-1 HUD se distribuye bajo la licencia
[Apache 2.0](https://www.apache.org/licenses/LICENSE-2.0). El texto completo
está en el archivo [`LICENSE`](LICENSE).
