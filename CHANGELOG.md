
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
