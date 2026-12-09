
---

## `CHANGELOG.md`

```markdown
# Changelog

Todos los cambios notables en **PyCMS** se documentan en este archivo.

El proyecto utiliza un esquema de versionado `MAJOR.YYMM.DD.REV` (ej. `0.2611.30.0`), donde:
- `MAJOR`: `0` para versiones beta / pre-lanzamiento, `1+` para versiones estables.
- `YYMM`: Año y mes de la modificación.
- `DD`: Día del mes del cambio.
- `REV`: Número de compilación o parche dentro del mismo día (`0` = versión inicial).

---

## [0.2612.09.0] - 2026-12-09 (RC)

### Added (Añadido)
- **Page Builder — 20 acentos de color (`ACCENTS`):** Se amplió el selector de acentos de 5 a 20 opciones con degradados y botones, incluyendo 4 variantes neón (`neon_cyan`, `neon_pink`, `neon_lime`, `neon_purple`).
- **Page Builder — Nuevo bloque `Espacio auto` (`spacer`):** Relleno vertical configurable (`Automático` ajustado al alto visible del navegador o alturas fijas en `vh`) en escritorio, oculto automáticamente en móvil (`< 768px`) y en vista previa móvil, con pestañas dedicadas **`Relleno`** y **`Fondo`**.
- **Page Builder — Nuevo bloque `Párrafo` (`paragraph`) y bloques de código raw:** Soporte para textos largos, listas con `- ` y bloques de código delimitados por `<code>...</code>` (o `[code]...[/code]` / ```` ``` ````) preservando indentaciones, espacios y comillas/etiquetas HTML escapadas sin ejecución en el navegador.
- **Deslizamiento horizontal en `Texto` (`hSlideMode`):** Opción de desplazamiento horizontal (`slide_left`, `slide_right` y `marquee` continuo) sobre encabezado, subtítulo y cuerpo, con ajuste responsivo en escritorio y desactivado en móvil.
- **Secciones iniciales por defecto en Page Builder:** Las páginas nuevas se inicializan con `Navbar`, `Hero`, `Spacer` y `Footer`.
- **Página `404` editable en primera instalación:** `core/install.py` crea automáticamente la página `404` (`post_type="page"`) editable desde el Page Builder y `__main__.py` la sirve con estado HTTP `404` ante rutas inexistentes.

### Fixed (Corregido)
- **Traducción y sanitización de `Raw HTML`:** Se corrigió la clave de traducción de la herramienta Raw en Editor.js y los archivos de `locales/` y se añadió sanitización en cliente y servidor (`sanitize_post_html`) para bloquear `<script>`, `<iframe>`, atributos `on*` y URIs peligrosas en entradas (`post`).
- **Animación horizontal en vista pública y móvil:** Se incluyeron los estilos de deslizamiento en los temas/plantillas públicos y se limitó el movimiento continuo a pantallas de escritorio de forma responsiva para evitar recortes al redimensionar o en móvil.

## [0.2612.07.0] - 2026-12-07 (Beta)

### Added (Añadido)
- **Page Builder — Reordenamiento Drag & Drop:** Se habilitó arrastrar y soltar (`draggable`, `onSectionDragStart`, `onSectionDragOver`, `onSectionDragLeave`, `onSectionDrop`, `onSectionDragEnd`) con asa `⋮⋮` en la pila de secciones, conservando los botones `↑`, `↓` y `✕`.
- **Page Builder — Fondos personalizados por sección:** Se añadieron controles de color de fondo (`bgColor` con selector de color y limpieza), imagen/GIF/WebP animado de fondo (`sectionBgUrl`) y opacidad (`sectionBgOpacity`) con capa absoluta (`renderSectionBgLayer`) y contenido en `relative z-10`.
- **Page Builder — Color de texto y tipografía por sección:** Se incorporaron controles de color de texto (`textColor`) y familia tipográfica (`fontFamily`: sistema sans, Inter/sans moderna, serif editorial, monospace) para evitar pérdida de contraste sobre fondos oscuros o claros.
- **Tema `default`:** Se registró `style.css` en `styles.internal` de `content/themes/default/theme.json` para su inyección automática vía `wp_head()`.

### Fixed (Corregido)
- **Renderizado de entradas y temas:** Se activó `prose max-w-none` en `.pycms-content` dentro de `single.html` y se reforzaron estilos tipográficos (`<ol>`, `<ul>`, citas, tablas y separadores) en `style.css`.
- **Page Builder — Consistencia de secciones:** Se corrigieron referencias de estilo (`secStyle`), posicionamiento de `renderSectionBgLayer(d)`, `relative overflow-hidden` y contraste heredado (`text-inherit`) en `navbar`, `hero`, `cta`, `features`, `video`, `map`, `faq`, `testimonials`, `carousel`, `table`, `split_media`, `contact`, `gallery` y `footer`.

## [0.2612.04.0] - 2026-12-04

### Añadido
- **Soporte Multilingüe Ampliado (18 idiomas en `locales/`):**
  - **12 idiomas globales:** Español (`es`), Inglés (`en`), Alemán (`de`), Francés (`fr`), Portugués (`pt`), Ruso (`ru`), Chino (`zh`), Japonés (`ja`), Coreano (`ko`), Árabe (`ar`), Hindi (`hi`) y Bengalí (`bn`).
  - **6 lenguas originarias de México:** Náhuatl (`nah`), Maya yucateco (`yua`), Tseltal (`tzo`), Tsotsil (`tzu`), Mixteco / Tu'un Savi (`mix`) y Zapoteco / Diidxazá (`zap`).
  - Nombres legibles en los selectores de idioma mediante `_lang_name` y `translator.get_lang_name()`.
- **Editor.js 100% Internacionalizado:** Traducción nativa de menús, herramientas, opciones de bloque y placeholders en los editores de entradas (`edit.html` / `editor.html`).
- **Galería Multimedia (`/admin/media`):**
  - Módulo `core/media.py` y vista administrativa para subida múltiple mediante *drag & drop*, filtrado por imágenes/videos, copia rápida de URL y eliminación segura.
  - Persistencia en volumen `content/uploads/` servido en `/uploads` con soporte de streaming (`Range requests`) para video.
  - Modal selector de galería integrado en el **Page Builder** y nueva sección responsiva **Galería Media (`gallery`)** para fotos y videos.
- **Apartado de Ajustes Globales (`/admin/settings`):**
  - Módulo `core/settings.py` y vista `settings.html` para configurar el **Favicon global** (con subida directa, selector desde Galería Multimedia, vista previa tipo pestaña del navegador, inyección automática en `wp_head` y redirección `/favicon.ico`).
  - Selector de idioma centralizado en Ajustes con guardado persistente en cookie `pycms_lang`, además de selector de idioma en tiempo real dentro del Page Builder.

### Cambiado
- **Rediseño visual del Editor de Entradas:** Homologación de estilos entre el editor de entradas (`Editor.js`) y el constructor visual (`Page Builder`), eliminando el selector redundante de tipo de contenido en las entradas.
- **Barra superior del panel administrativo:** Limpieza de `base.html` moviendo el cambio de idioma desde la barra superior hacia `/admin/settings` y agregando accesos directos a **Multimedia** y **Ajustes**.

### Corregido
- **Middleware de idioma (`language_middleware` en `__main__.py`):** Corrección en el orden de lectura de prioridades (`?lang=` → cookie `pycms_lang` → `Accept-Language` → `translator.default_lang`) y asignación de cookie posterior a la respuesta HTTP.
<<<<<<< HEAD
- **Inicialización de Alpine.js en `settings.html`:** Serialización segura de `favicon_url` mediante `<script type="application/json">` y `x-cloak` para evitar conflictos de comillas en `x-data` al ingresar URLs externas
=======
- **Inicialización de Alpine.js en `settings.html`:** Serialización segura de `favicon_url` mediante `<script type="application/json">` y `x-cloak` para evitar conflictos de comillas en `x-data` al ingresar URLs externas.
>>>>>>> 53a3c450b39f8f4a1c4d87f69a530cc9e5a66784

## [0.2611.30.0] - 2026-11-30

### Añadido
- **Núcleo asíncrono en Python 3.15:** Arquitectura base con FastAPI, SQLAlchemy Async (`asyncpg`), PostgreSQL 17 y Redis 7, aprovechando características de Python 3.15 (`frozendict`, `re.Pattern.prefixmatch`, `asyncio.TaskGroup`, `datetime.now(UTC)`).
- **Sistema de Editor Dual:**
  - Editor basado en bloques **Editor.js** para entradas de blog (`post`).
  - Constructor visual interactivo (**Alpine.js + Tailwind CSS**) para páginas y landing pages (`page`) con vista escritorio/móvil, acentos de color y bloques configurables (Navbar, Hero, Tarjetas, Video, Mapa, FAQ, Testimonios, Contacto, CTA y Footer).
  - Selector para alternar entre ambos editores desde el listado de contenidos (`?mode=editor` / `?mode=builder`).
- **Instalador automático Zero-Config (`/install`):**
  - Generación automática de la página de bienvenida `home` en el primer arranque.
  - Banner flotante en `wp_footer` mientras no exista administrador.
  - Formulario de creación de administrador con bloqueo automático e inmediato tras finalizar.
- **Gestor de Temas (`/admin/themes`):** Descubrimiento automático de temas en `content/themes/` y cambio en caliente desde el panel de administración.
- **Sistema de Plugins y Hooks:** Carga dinámica de módulos en `content/plugins/` mediante `importlib` (`exec_module`) y hooks `cms_init`, `cms_shutdown`, `wp_head` y `wp_footer`.
- **Internacionalización completa (i18n):** Soporte bilingüe (**ES / EN**) para el panel de administración, login, instalador, constructor visual y logs del sistema, con persistencia mediante cookie `pycms_lang` y configuración inicial vía `PYCMS_LANG`.
- **Autenticación y Seguridad:**
  - Tokens JWT firmados con algoritmo **HS512** y contraseñas cifradas con **bcrypt**.
  - Detección automática de sesión activa en `/login` con redirección a `/admin/posts`.
- **Empaquetado y Distribución Docker:**
  - `Dockerfile` basado en `python:3.15-slim-bookworm` con usuario no-root (`pycms`) y `HEALTHCHECK`.
  - `compose.yaml` integrado con `.env` para levantar PyCMS, PostgreSQL y Redis con un solo comando.

### Corregido
- Persistencia de bloques JSON en PostgreSQL usando `flag_modified` en `update_post`.
- Invalidación concurrente real de claves `cms:post:{old_slug}`, `cms:post:{slug}` y listado reciente en Redis tras editar o eliminar contenidos.
- Normalización consistente de `slug` al crear y editar publicaciones, y uso de redirecciones HTTP `303 See Other` en formularios `POST`.
