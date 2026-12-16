
---

## `CHANGELOG.md`

```markdown
# Changelog

Todos los cambios notables en **PyCMS** se documentan en este archivo.

El formato está basado en [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/),
y este proyecto sigue el esquema de versionado `0.YYMM.DD.PATCH`.

El proyecto utiliza un esquema de versionado `MAJOR.YYMM.DD.REV` (ej. `0.2611.30.0`), donde:
- `MAJOR`: `0` para versiones beta / pre-lanzamiento, `1+` para versiones estables.
- `YYMM`: Año y mes de la modificación.
- `DD`: Día del mes del cambio.
- `REV`: Número de compilación o parche dentro del mismo día (`0` = versión inicial).

---

## [0.2612.15.0] - 2026-12-15

### Added
* **Menu Builder (`content/plugins/menu_builder/main.py`):**
  * Reordenamiento interactivo mediante **Drag & Drop** nativo (`draggable="true"`, `@dragstart`, `@dragover`, `@drop`, `@dragend`) desde el controlador `⋮⋮` en la lista de ítems del menú[span_6](start_span)[span_6](end_span).
  * Homologación visual de tarjetas acordeón (`.builder-block-item`, `.builder-block-header`, `.builder-block-title-btn`, `.builder-block-actions`, `.builder-block-body`) idénticas al diseño oscuro de Page Builder, incluyendo estado activo (`.is-active`) e indicadores de arrastre (`.is-dragging`, `.is-drag-over`)[span_7](start_span)[span_7](end_span).
* **Header & Footer Builder (`content/plugins/header_footer_builder/main.py`):**
  * Botón selector de galería multimedia (`openMediaPicker`) para el logotipo del **Footer** (`cfg.footer.logoUrl`)[span_8](start_span)[span_8](end_span).
  * Renderizado en tiempo real dentro de la vista previa en vivo (`<footer>`) del logotipo configurado (`cfg.footer.logoUrl` con `cfg.footer.logoHeight`) y fondos de imagen o video (`cfg.footer.mediaUrl` mediante `isVideoMedia()`)[span_9](start_span)[span_9](end_span).
* **Motor de Temas (`core/themes.py`):**
  * Inyección automática de variables CSS globales del tema activo (`--pycms-bg-page`, `--pycms-bg-surface`, `--pycms-text-main`, `--pycms-text-muted`, `--pycms-accent`, `--pycms-accent-hover`, `--pycms-border`, `--pycms-border-strong`, `--pycms-radius`, `--pycms-font-family`) en `wp_head`[span_10](start_span)[span_10](end_span).
  * Carga global de tipografías personalizadas (`/fonts/custom.css`) y ajuste automático de espaciado superior (`padding-top: 5.25rem` con compensación negativa en bloques `min-h-screen`) cuando el menú cápsula fijo (`[data-pycms-menu="capsule"]`) está activo[span_11](start_span)[span_11](end_span).

### Changed
* **Plantillas del Tema Default (`content/themes/default/`):**
  * Centralización de assets de frontend (Google Fonts, Tailwind CSS con plugins `forms`, `typography`, `aspect-ratio`, `container-queries` y Alpine.js `3.14.8` con `@alpinejs/collapse` y `@alpinejs/intersect`) en `base.html`[span_12](start_span)[span_12](end_span).
  * Actualización de `index.html` y `single.html` (`.pycms-single-shell`) para evitar cabeceras estáticas duplicadas cuando un plugin inyecta su propio `<header>` (`data-pycms-menu` o `data-pycms-hf-header`)[span_13](start_span)[span_13](end_span).

### Fixed
* **Header & Footer Builder (`content/plugins/header_footer_builder/main.py`):**
  * **Enlace cruzado de campos:** Corregido bug crítico en la pestaña *Header* donde los inputs de URL de logotipo y altura modificaban por error `cfg.footer.logoUrl` y `cfg.footer.logoHeight` en lugar de `cfg.header.logoUrl` y `cfg.header.logoHeight`[span_14](start_span)[span_14](end_span).
  * **Guardado de configuración:** Implementado el método faltante `submitConfig()` dentro de `hfDesigner()` que impedía guardar cambios al pulsar el botón superior[span_15](start_span)[span_15](end_span).
  * **Sincronización con Menu Builder:** Mejorada `_is_menu_builder_active_globally()` verificando `plugin_manager.is_active("menu_builder")` para evitar colisiones o doble cabecera[span_16](start_span)[span_16](end_span).
  * **Codificación UTF-8:** Limpieza de caracteres dañados (mojibake) en botones del selector de medios y encabezado del modal multimedia[span_17](start_span)[span_17](end_span).
* **Menu Builder (`content/plugins/menu_builder/main.py`):**
  * **Error de ejecución (`NameError`):** Escapadas llaves CSS (`{{` y `}}`) dentro de bloques `<style>` embebidos en plantillas f-string de Python que provocaban `NameError: name 'width' is not defined` en Uvicorn/FastAPI[span_18](start_span)[span_18](end_span).
  * **Especificidad CSS y desbordamientos:** Inyección de estilos del sidebar al final de `<head>` para evitar sobreescritura por `@tailwindcss/forms` y agregado de `min-w-0` en filas de ítems y tarjetas de opciones del Mega Menú[span_19](start_span)[span_19](end_span).
* **Plantilla de Páginas (`content/themes/default/page.html`):**
  * Eliminada inyección inválida de etiqueta `<style>` dentro de `{% block html_class %}` que rompía el atributo `class` de `<html>`, así como scripts CDN duplicados[span_20](start_span)[span_20](end_span).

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
