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

0 . 2612 . 04 . 0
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
├── __main__.py                  # Punto de entrada FastAPI, language_middleware, /favicon.ico, /uploads y lifespan[span_1](start_span)[span_1](end_span)[span_2](start_span)[span_2](end_span)
├── Dockerfile                   # Imagen oficial basada en python:3.15-slim-bookworm (usuario no-root pycms)[span_3](start_span)[span_3](end_span)[span_4](start_span)[span_4](end_span)
├── compose.yaml                 # Stack completo: PyCMS + PostgreSQL 17 + Redis 7 (conectado a .env)[span_5](start_span)[span_5](end_span)[span_6](start_span)[span_6](end_span)
├── .env.example                 # Plantilla de variables de entorno (PYCMS_LANG, MAX_UPLOAD_MB, SECRET_KEY, POSTGRES_*)[span_7](start_span)[span_7](end_span)[span_8](start_span)[span_8](end_span)
├── .dockerignore                # Exclusiones para la construcción de la imagen Docker[span_9](start_span)[span_9](end_span)
├── .gitignore                   # Exclusiones para Git[span_10](start_span)[span_10](end_span)
├── requirements.txt             # Dependencias de Python[span_11](start_span)[span_11](end_span)
├── README.md                    # Documentación principal (GitHub y Docker Hub)[span_12](start_span)[span_12](end_span)
├── CHANGELOG.md                 # Historial de cambios bajo esquema MAJOR.YYMM.DD.REV[span_13](start_span)[span_13](end_span)[span_14](start_span)[span_14](end_span)
├── locales/                     # Archivos JSON de traducción (18 idiomas: 12 globales + 6 originarios de México)[span_15](start_span)[span_15](end_span)[span_16](start_span)[span_16](end_span)
│   ├── es.json                  # Español (interfaz admin, editores, instalador, ajustes y logs)[span_17](start_span)[span_17](end_span)[span_18](start_span)[span_18](end_span)
│   ├── en.json                  # Inglés[span_19](start_span)[span_19](end_span)[span_20](start_span)[span_20](end_span)
│   ├── de.json                  # Alemán[span_21](start_span)[span_21](end_span)
│   ├── fr.json                  # Francés[span_22](start_span)[span_22](end_span)
│   ├── pt.json                  # Portugués[span_23](start_span)[span_23](end_span)
│   ├── ru.json                  # Ruso[span_24](start_span)[span_24](end_span)
│   ├── zh.json                  # Chino[span_25](start_span)[span_25](end_span)
│   ├── ja.json                  # Japonés[span_26](start_span)[span_26](end_span)
│   ├── ko.json                  # Coreano[span_27](start_span)[span_27](end_span)
│   ├── ar.json                  # Árabe[span_28](start_span)[span_28](end_span)
│   ├── hi.json                  # Hindi[span_29](start_span)[span_29](end_span)
│   ├── bn.json                  # Bengalí[span_30](start_span)[span_30](end_span)
│   ├── nah.json                 # Náhuatl[span_31](start_span)[span_31](end_span)
│   ├── yua.json                 # Maya yucateco[span_32](start_span)[span_32](end_span)
│   ├── tzo.json                 # Tseltal[span_33](start_span)[span_33](end_span)
│   ├── tzu.json                 # Tsotsil[span_34](start_span)[span_34](end_span)
│   ├── mix.json                 # Mixteco / Tu'un Savi[span_35](start_span)[span_35](end_span)
│   └── zap.json                 # Zapoteco / Diidxazá[span_36](start_span)[span_36](end_span)
├── content/                     # Volumen persistente de contenido personalizable[span_37](start_span)[span_37](end_span)[span_38](start_span)[span_38](end_span)
│   ├── themes/                  # Temas instalables descubiertos dinámicamente (ej. default)[span_39](start_span)[span_39](end_span)[span_40](start_span)[span_40](end_span)
│   ├── plugins/                 # Plugins y scripts cargados dinámicamente vía importlib[span_41](start_span)[span_41](end_span)[span_42](start_span)[span_42](end_span)
│   └── uploads/                 # Archivos multimedia subidos (imágenes y videos servidos en /uploads)[span_43](start_span)[span_43](end_span)
└── core/                        # Núcleo modular del CMS[span_44](start_span)[span_44](end_span)
    ├── admin.py                 # Rutas del panel de administración (/admin/posts, /admin/themes, editores)[span_45](start_span)[span_45](end_span)
    ├── auth.py                  # Autenticación (/login, /logout) con redirección inteligente si hay sesión[span_46](start_span)[span_46](end_span)
    ├── cache.py                 # Pool y cliente asíncrono de Redis[span_47](start_span)[span_47](end_span)
    ├── crud.py                  # Operaciones CRUD en PostgreSQL + invalidación concurrente en Redis (TaskGroup)[span_48](start_span)[span_48](end_span)
    ├── db.py                    # Motor SQLAlchemy Async y sesión base[span_49](start_span)[span_49](end_span)
    ├── hooks.py                 # Sistema de acciones y filtros (wp_head, wp_footer, cms_init, cms_shutdown)[span_50](start_span)[span_50](end_span)
    ├── i18n.py                  # Motor de traducciones (frozendict + ContextVar + get_lang_name)[span_51](start_span)[span_51](end_span)[span_52](start_span)[span_52](end_span)
    ├── install.py               # Auto-generación de página 'home', banner temporal y ruta /install auto-bloqueable[span_53](start_span)[span_53](end_span)
    ├── logger.py                # Sistema de logging centralizado[span_54](start_span)[span_54](end_span)
    ├── media.py                 # Biblioteca multimedia (/admin/media, /admin/media/api, subida y borrado)[span_55](start_span)[span_55](end_span)
    ├── models.py                # Modelos ORM (Post, User, Option)[span_56](start_span)[span_56](end_span)
    ├── plugins.py               # Descubrimiento y activación de plugins (spec.loader.exec_module)[span_57](start_span)[span_57](end_span)
    ├── security.py              # Hashing bcrypt y tokens JWT (HS512)[span_58](start_span)[span_58](end_span)
    ├── settings.py              # Ajustes globales (/admin/settings, favicon global en wp_head y selector de idioma)[span_59](start_span)[span_59](end_span)
    ├── setup.py                 # Verificación y creación automática de directorios al arranque[span_60](start_span)[span_60](end_span)[span_61](start_span)[span_61](end_span)
    ├── themes.py                # Gestor de temas, plantillas Jinja2 y cambio en caliente[span_62](start_span)[span_62](end_span)
    └── admin/
        └── templates/           # Vistas HTML multilingües del panel administrativo[span_63](start_span)[span_63](end_span)[span_64](start_span)[span_64](end_span)
            ├── base.html              # Layout base con barra superior, menú lateral y enlaces a Media/Ajustes[span_65](start_span)[span_65](end_span)[span_66](start_span)[span_66](end_span)
            ├── posts.html             # Listado de entradas y páginas con selector de editor[span_67](start_span)[span_67](end_span)
            ├── edit.html              # Editor de entradas con Editor.js internacionalizado[span_68](start_span)[span_68](end_span)[span_69](start_span)[span_69](end_span)
            ├── editor.html            # Plantilla alternativa/dedicada del editor con Editor.js[span_70](start_span)[span_70](end_span)
            ├── page_builder.html      # Constructor visual (Alpine.js + Tailwind) con selector de idioma y galería[span_71](start_span)[span_71](end_span)[span_72](start_span)[span_72](end_span)
            ├── media.html             # Galería multimedia con drag & drop, filtros y copia de URL[span_73](start_span)[span_73](end_span)
            ├── settings.html          # Ajustes globales (idioma desplegable y favicon con vista previa)[span_74](start_span)[span_74](end_span)
            ├── themes.html            # Gestor visual de temas instalados[span_75](start_span)[span_75](end_span)
            ├── login.html             # Formulario de inicio de sesión[span_76](start_span)[span_76](end_span)
            └── install.html           # Asistente inicial de creación de administrador[span_77](start_span)[span_77](end_span)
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
```

# Ajusta DATABASE_URL y REDIS_URL en tu entorno o .env
# Ejecuta el siguiente comando para arrancar el servicio

```bash
python __main__.py
```
