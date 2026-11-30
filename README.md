# PyCMS

![Python](https://img.shields.io/badge/Python-3.15-blue?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-Async-009688?logo=fastapi&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-Ready-2496ED?logo=docker&logoColor=white)
![Version](https://img.shields.io/badge/Version-0.2611.30.0--beta-indigo)

**PyCMS** es un gestor de contenidos (CMS) ligero, modular, bilingüe y 100% asíncrono construido con **Python 3.15**, **FastAPI**, **PostgreSQL**, **Redis**, **Tailwind CSS** y **Alpine.js**.

---
## Esquema de Versionado (0.YYMM.DD.R)

<details>
<summary>Ver estructura completa del Esquema de Versionado</summary>

```text

0 . 2611 . 30 . 0
│    │      │   └── Revisión del día (0 = inicial, 1, 2... para parches el mismo día)
│    │      └────── Día del cambio (01–31)
│    └───────────── Año y Mes (YYMM, ej. 2611 = noviembre 2026)
└────────────────── Versión mayor
```

</details>

## Estructura del proyecto

<details>
<summary>Ver estructura completa de archivos</summary>

```text
PyCMS/
├── __main__.py          # Punto de entrada FastAPI, middleware i18n y lifespan
├── Dockerfile           # Imagen oficial basada en python:3.15-slim-bookworm
├── compose.yaml         # Stack completo: PyCMS + PostgreSQL 17 + Redis 7
├── .env.example         # Plantilla de configuración
├── requirements.txt     # Dependencias de Python
├── locales/             # Archivos de traducción (es.json, en.json)
├── content/
│   ├── themes/          # Temas instalables (ej. default)
│   └── plugins/         # Plugins y scripts personalizados
└── core/
    ├── admin.py         # Rutas del panel de administración
    ├── auth.py          # Autenticación (/login, /logout)
    ├── cache.py         # Conexión y gestión de Redis
    ├── crud.py          # Operaciones asíncronas en PostgreSQL + purga Redis
    ├── db.py            # Motor SQLAlchemy Async
    ├── hooks.py         # Sistema de acciones y filtros
    ├── i18n.py          # Motor de traducciones con frozendict y ContextVar
    ├── install.py       # Auto-generación de 'home' y ruta /install
    ├── logger.py        # Logging centralizado
    ├── models.py        # Modelos ORM (Post, User, Option)
    ├── plugins.py       # Cargador dinámico de plugins
    ├── security.py      # Hashing bcrypt y JWT (HS512)
    ├── setup.py         # Verificación automática de directorios
    ├── themes.py        # Gestor de temas y plantillas Jinja2
    └── admin/templates/ # Vistas del panel (posts, edit, page_builder, themes, login, install)
```

</details>

## Características principales

- **Editor Dual Inteligente:**
  - **Entradas (`post`):** Redacción estructurada por bloques con **Editor.js**.
  - **Páginas (`page`):** Constructor visual tipo *landing page* en tiempo real con **Alpine.js + Tailwind CSS** (vista escritorio/móvil, acentos de color y bloques arrastrables/reordenables).
  - Posibilidad de alternar entre ambos editores desde el panel (`?mode=editor` / `?mode=builder`).
- **Instalación Zero-Config (`/install`):** Al arrancar por primera vez con una base de datos vacía, crea automáticamente la página de bienvenida `home` y habilita un asistente seguro para crear el usuario administrador. Una vez configurado, `/install` se bloquea automáticamente.
- **Motor de Temas y Plugins en caliente:** Descubre temas en `content/themes/` y permite cambiarlos desde `/admin/themes` sin reiniciar. Incluye sistema de *hooks* (`wp_head`, `wp_footer`, `cms_init`, `cms_shutdown`).
- **Alto rendimiento con Caché Redis:** Lectura rápida por `slug` con invalidación concurrente (`asyncio.TaskGroup`) al crear, editar o eliminar contenidos.
- **Internacionalización nativa (i18n):** Interfaz de administración, instalación, login y logs del servidor bilingües (**ES / EN**) con estructuras inmutables (`frozendict`) y persistencia por cookie.
- **Seguridad moderna:** Sesiones JWT firmadas con **HS512**, contraseñas con **bcrypt**, contenedor Docker ejecutado con usuario no-root (`pycms`) y redirección inteligente en `/login`.

---

## Despliegue rápido con Docker (Recomendado)

### 1. Clona el repositorio o descarga `compose.yaml` y `.env.example`
### 2. Edita .env con tus propias credenciales e idioma preferido
### 3. Genera una SECRET_KEY segura para HS512 con:
#### python -c "import secrets; print(secrets.token_hex(128))"

```bash
git clone [https://github.com/DevSACO/PyCMS.git](https://github.com/DevSACO/PyCMS.git)
cd PyCMS
cp .env.example .env
```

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
# Ajusta DATABASE_URL y REDIS_URL en tu entorno o .env
python __main__.py
```
