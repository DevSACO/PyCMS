# PyCMS

[![Python](https://img.shields.io/badge/Python-3.15-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-Async-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Docker](https://img.shields.io/badge/Docker-Ready-2496ED?logo=docker&logoColor=white)](https://www.docker.com/)
[![Version](https://img.shields.io/badge/Version-0.2612.09.0%20RC)](https://github.com/DevSACO/PyCMS/blob/master/CHANGELOG.md)

**PyCMS** es un gestor de contenidos (CMS) ligero, modular, bilingüe y 100% asíncrono construido con **Python 3.15**, **FastAPI**, **PostgreSQL**, **Redis**, **Tailwind CSS** y **Alpine.js**.

---
## Esquema de Versionado (0.YYMM.DD.R)

<details>
<summary>Ver estructura completa del Esquema de Versionado</summary>

```text

0 . 2612 . 15 . 0
│    │      │   └── Revisión del día (0 = inicial, 1, 2... para parches el mismo día)
│    │      └────── Día del cambio (01–31)
│    └───────────── Año y Mes (YYMM, ej. 2612 = diciembre 2026)
└────────────────── Versión mayor
```

</details>

## Estructura del proyecto

<details>
<summary>Ver estructura completa de archivos</summary>

```text
PyCMS/
├── __main__.py                 # Punto de entrada FastAPI, language_middleware, /favicon.ico, /uploads, fallback 404 y lifespan
├── Dockerfile                  # Imagen oficial basada en python:3.15-slim-bookworm (usuario no-root pycms)
├── compose.yaml                # Stack completo: PyCMS + PostgreSQL 17 + Redis 7 (conectado a .env)
├── .env.example                # Plantilla de variables de entorno (PYCMS_LANG, MAX_UPLOAD_MB, SECRET_KEY, POSTGRES_*)
├── .dockerignore               # Exclusiones para la construcción de la imagen Docker
├── .gitignore                  # Exclusiones para Git
├── requirements.txt            # Dependencias de Python
├── README.md                   # Documentación principal (GitHub y Docker Hub)
├── CHANGELOG.md                # Historial de cambios bajo esquema MAJOR.YYMM.DD.REV
├── RELEASELOG.md               # Notas de liberación por versión
├── locales/                    # Archivos JSON de traducción (18 idiomas: 12 globales + 6 originarios de México)
│   ├── es.json                 # Español (interfaz admin, editores, instalador, ajustes y logs)
│   ├── en.json                 # Inglés
│   ├── de.json                 # Alemán
│   ├── fr.json                 # Francés
│   ├── pt.json                 # Portugués
│   ├── ru.json                 # Ruso
│   ├── zh.json                 # Chino
│   ├── ja.json                 # Japonés
│   ├── ko.json                 # Coreano
│   ├── ar.json                 # Árabe
│   ├── hi.json                 # Hindi
│   ├── bn.json                 # Bengalí
│   ├── nah.json                # Náhuatl
│   ├── yua.json                # Maya yucateco
│   ├── tzo.json                # Tseltal
│   ├── tzu.json                # Tsotsil
│   ├── mix.json                # Mixteco / Tu'un Savi
│   └── zap.json                # Zapoteco / Diidxazá
├── content/                    # Volumen persistente de contenido personalizable
│   ├── themes/                 # Temas instalables descubiertos dinámicamente
│   │   ├── default/            # Tema base global de PyCMS
│   │   │   ├── theme.json      # Manifiesto del tema (styles.internal con style.css)
│   │   │   ├── style.css       # Estilos base de layout, tipografía, listas, citas y tablas
│   │   │   ├── base.html       # Plantilla base HTML pública con wp_head() y wp_footer()
│   │   │   ├── index.html      # Plantilla de listado y respaldo
│   │   │   ├── page.html       # Plantilla de páginas con estilos de animación responsiva
│   │   │   └── single.html     # Plantilla de entrada/página con Tailwind Typography (prose)
│   │   └── dark/               # Tema derivado con herencia desde default
│   │       ├── theme.json      # Manifiesto del tema Dark (external y internal CSS)
│   │       └── assets/
│   │           └── custom.css  # Estilos personalizados del tema Dark
│   ├── plugins/                # Plugins y scripts cargados dinámicamente vía importlib
│   └── uploads/                # Archivos multimedia subidos (imágenes y videos servidos en /uploads)
└── core/                       # Núcleo modular del CMS
    ├── admin.py                # Rutas del panel de administración (/admin/posts, /admin/themes, editores)
    ├── auth.py                 # Autenticación (/login, /logout) con redirección inteligente si hay sesión
    ├── cache.py                # Pool y cliente asíncrono de Redis
    ├── crud.py                 # Operaciones CRUD en PostgreSQL, sanitización HTML + invalidación en Redis (TaskGroup)
    ├── db.py                   # Motor SQLAlchemy Async y sesión base
    ├── hooks.py                # Sistema de acciones y filtros (wp_head, wp_footer, cms_init, cms_shutdown)
    ├── i18n.py                 # Motor de traducciones (frozendict + ContextVar + get_lang_name)
    ├── install.py              # Auto-generación de 'home' y página '404' editable, banner y /install auto-bloqueable
    ├── logger.py               # Sistema de logging centralizado
    ├── media.py                # Biblioteca multimedia (/admin/media, /admin/media/api, subida y borrado)
    ├── models.py               # Modelos ORM (Post, User, Option)
    ├── plugins.py              # Descubrimiento y activación de plugins (spec.loader.exec_module)
    ├── security.py             # Hashing bcrypt y tokens JWT (HS512)
    ├── settings.py             # Ajustes globales (/admin/settings, favicon global en wp_head y selector de idioma)
    ├── setup.py                # Verificación y creación automática de directorios al arranque
    ├── themes.py               # Gestor de temas, plantillas Jinja2 y cambio en caliente
    └── admin/
        ├── static/
        │   └── admin.css       # Estilos del panel administrativo y del Page Builder
        └── templates/          # Vistas HTML multilingües del panel administrativo
            ├── base.html       # Layout base con barra superior, menú lateral y enlaces a Media/Ajustes
            ├── posts.html      # Listado de entradas y páginas con selector de editor
            ├── edit.html       # Editor de entradas con Editor.js internacionalizado y sanitización
            ├── editor.html     # Plantilla alternativa/dedicada del editor con Editor.js
            ├── page_builder.html # Constructor visual (20 acentos, bloques paragraph/spacer, slide horizontal)
            ├── media.html      # Galería multimedia con drag & drop, filtros y copia de URL
            ├── settings.html   # Ajustes globales (idioma desplegable y favicon con vista previa)
            ├── themes.html     # Gestor visual de temas instalados
            ├── login.html      # Formulario de inicio de sesión
            └── install.html    # Asistente inicial de creación de administrador
```

</details>

## 🧩 Estructura y empaquetado de Plugins

Para instalar o actualizar un plugin desde el panel de administración (`/admin/plugins`), el archivo comprimido (`.zip`, `.tar`, `.tar.gz`, `.tgz`, `.tar.xz`, `.txz`, `.tar.bz2`, `.tbz2` o `.tar.zst`) debe contener **una única carpeta raíz** con el *slug* del plugin y el archivo obligatorio `main.py` en su interior.

### Estructura del paquete comprimido

```text
mi_plugin.zip (o mi_plugin.tar.gz)
└── mi_plugin/                   # Carpeta raíz única (solo caracteres [A-Za-z0-9_-])
    ├── main.py                  # OBLIGATORIO: punto de entrada y registro de rutas/hooks
    ├── plugin.json              # Opcional: metadatos (nombre, versión, autor, descripción)
    ├── templates/               # Opcional: plantillas Jinja2 propias del plugin
    │   └── vista.html
    └── static/                  # Opcional: archivos CSS, JS o imágenes propias
        └── estilo.css
```

## Reglas de seguridad del instalador

* **Al subir un paquete comprimido, PluginManager aplica las siguientes validaciones antes de extraerlo en content/plugins/:
  * **Formatos admitidos: únicamente .zip, .tar, .tar.gz, .tgz, .tar.xz, .txz, .tar.bz2, .tbz2 y .tar.zst (límite máximo de 50 MB).
  * **Nombre de carpeta válido: el identificador (slug) de la carpeta raíz solo puede contener letras, números, guiones medios y guiones bajos ([A-Za-z0-9_-]).
  * **Carpeta raíz única y punto de entrada: el paquete debe contener exactamente una carpeta en el primer nivel y un archivo main.py válido dentro de ella.
  * **Protección contra Path Traversal y enlaces simbólicos: se bloquea cualquier archivo que contenga rutas relativas ascendentes (..), rutas absolutas (/) o enlaces simbólicos (symlinks).
  * **Sin archivos ocultos del sistema: evita incluir carpetas o metadatos ocultos como __MACOSX/ o .DS_Store al comprimir desde macOS o Linux:

```bash
# En Linux / macOS (tar.gz limpio)
tar --exclude='.*' --exclude='__pycache__' -czf mi_plugin.tar.gz mi_plugin

# En macOS (zip sin metadatos de Finder)
zip -r mi_plugin.zip mi_plugin -x "*/.*" "__MACOSX/*" "*/__pycache__/*"
```

---

## Características Principales

* **Arquitectura Asíncrona de Alto Rendimiento:** Núcleo (`core/`) desarrollado sobre FastAPI y SQLAlchemy asíncrono con persistencia en PostgreSQL y caché distribuida/invalidación rápida con Redis.
* **Constructores Visuales Integrados (Alpine.js + Tailwind CSS):**
  * **Page Builder:** Editor visual por bloques y secciones tipo acordeón con vista previa en vivo (Escritorio / Móvil), reordenamiento Drag & Drop, selector multimedia y tipografías personalizadas (`/fonts/custom.css`).
  * **Menu Builder (`content/plugins/menu_builder`):** Diseñador de navegación en estilo cápsula con soporte para Mega Menús multi-columna, vistas previas responsivas, reordenamiento Drag & Drop y 24 idiomas integrados.
  * **Header & Footer Builder (`content/plugins/header_footer_builder`):** Personalización independiente de cabecera y pie de página con logotipos, enlaces, redes sociales y fondos multimedia (imagen/video).
* **Sistema Extensible de Plugins (`content/plugins/`):** Carga dinámica, activación/desactivación en caliente y sistema de hooks (`wp_head`, `wp_footer`, `the_post_data`, entre otros).
* **Motor de Temas (`content/themes/`):** Sistema de tokens CSS globales (`--pycms-*`), herencia de estilos, plantillas Jinja2 modulares (`base.html`, `index.html`, `page.html`, `single.html`) y soporte multi-sitio.
* **Internacionalización Nativa (i18n):** Soporte multilingüe en el núcleo (`locales/`) y en plugins con detección y cambio dinámico de idioma (incluyendo lenguas internacionales e indígenas como náhuatl, maya yucateco, zapoteco, mixteco, tsotsil, tseltal, entre otras).

---

## Despliegue rápido con Docker (Recomendado)

### 1. Clona el repositorio o descarga `compose.yaml` y `.env.example`

```bash
git clone [https://github.com/DevSACO/PyCMS.git](https://github.com/DevSACO/PyCMS.git)
cd PyCMS
cp .env.example .env
```

### 2. Edita .env con tus propias credenciales e idioma preferido
### 3. Genera una SECRET_KEY segura para HS512 con:
#### python -c "import secrets; print(secrets.token_hex(128))"

### 4. Inicia los servicios

```bash
docker compose up -d
```

### 5. Completa la instalación inicial
#### 1. Abre http://localhost:9080 en tu navegador.
#### 2. Haz clic en Configurar ahora → (o ve directamente a http://localhost:9080/install).
#### 3. Crea tu usuario y contraseña de administrador.
#### 4. Inicia sesión en /login y accede al panel en /admin/posts.

## Instalación local (sin Docker)
## Requisitos: Python 3.15+, PostgreSQL 17+ y Redis 7+.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

## Ajusta DATABASE_URL y REDIS_URL en tu entorno o .env
### Ejecuta el siguiente comando para arrancar el servicio

```bash
python __main__.py
```
