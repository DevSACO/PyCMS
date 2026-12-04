
---

## 3. `CHANGELOG.md`

```markdown
# Changelog

Todos los cambios notables en **PyCMS** se documentan en este archivo.

El proyecto utiliza un esquema de versionado `MAJOR.YYMM.DD.REV` (ej. `0.2611.30.0`), donde:
- `MAJOR`: `0` para versiones beta / pre-lanzamiento, `1+` para versiones estables.
- `YYMM`: Año y mes de la modificación.
- `DD`: Día del mes del cambio.
- `REV`: Número de compilación o parche dentro del mismo día (`0` = versión inicial).

---

## [0.2612.04.0] - 2026-12-04

### Añadido
- **Soporte Multilingüe Ampliado (18 idiomas en `locales/`):**
  - **12 idiomas globales:** Español (`es`), Inglés (`en`), Alemán (`de`), Francés (`fr`), Portugués (`pt`), Ruso (`ru`), Chino (`zh`), Japonés (`ja`), Coreano (`ko`), Árabe (`ar`), Hindi (`hi`) y Bengalí (`bn`)[span_4](start_span)[span_4](end_span).
  - **6 lenguas originarias de México:** Náhuatl (`nah`), Maya yucateco (`yua`), Tseltal (`tzo`), Tsotsil (`tzu`), Mixteco / Tu'un Savi (`mix`) y Zapoteco / Diidxazá (`zap`)[span_5](start_span)[span_5](end_span).
  - Nombres legibles en los selectores de idioma mediante `_lang_name` y `translator.get_lang_name()`[span_6](start_span)[span_6](end_span).
- **Editor.js 100% Internacionalizado:** Traducción nativa de menús, herramientas, opciones de bloque y placeholders en los editores de entradas (`edit.html` / `editor.html`)[span_7](start_span)[span_7](end_span).
- **Galería Multimedia (`/admin/media`):**
  - Módulo `core/media.py` y vista administrativa para subida múltiple mediante *drag & drop*, filtrado por imágenes/videos, copia rápida de URL y eliminación segura[span_8](start_span)[span_8](end_span).
  - Persistencia en volumen `content/uploads/` servido en `/uploads` con soporte de streaming (`Range requests`) para video[span_9](start_span)[span_9](end_span).
  - Modal selector de galería integrado en el **Page Builder** y nueva sección responsiva **Galería Media (`gallery`)** para fotos y videos[span_10](start_span)[span_10](end_span).
- **Apartado de Ajustes Globales (`/admin/settings`):**
  - Módulo `core/settings.py` y vista `settings.html` para configurar el **Favicon global** (con subida directa, selector desde Galería Multimedia, vista previa tipo pestaña del navegador, inyección automática en `wp_head` y redirección `/favicon.ico`)[span_11](start_span)[span_11](end_span).
  - Selector de idioma centralizado en Ajustes con guardado persistente en cookie `pycms_lang`, además de selector de idioma en tiempo real dentro del Page Builder[span_12](start_span)[span_12](end_span).

### Cambiado
- **Rediseño visual del Editor de Entradas:** Homologación de estilos entre el editor de entradas (`Editor.js`) y el constructor visual (`Page Builder`), eliminando el selector redundante de tipo de contenido en las entradas[span_13](start_span)[span_13](end_span).
- **Barra superior del panel administrativo:** Limpieza de `base.html` moviendo el cambio de idioma desde la barra superior hacia `/admin/settings` y agregando accesos directos a **Multimedia** y **Ajustes**[span_14](start_span)[span_14](end_span).

### Corregido
- **Middleware de idioma (`language_middleware` en `__main__.py`):** Corrección en el orden de lectura de prioridades (`?lang=` → cookie `pycms_lang` → `Accept-Language` → `translator.default_lang`) y asignación de cookie posterior a la respuesta HTTP[span_15](start_span)[span_15](end_span).
- **Inicialización de Alpine.js en `settings.html`:** Serialización segura de `favicon_url` mediante `<script type="application/json">` y `x-cloak` para evitar conflictos de comillas en `x-data` al ingresar URLs externas[span_16](start_span)[span_16](end_span).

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
