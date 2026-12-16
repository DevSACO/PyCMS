# __main__.py
import os
import uvicorn
from pathlib import Path
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent / ".env")

from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, Request
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
from fastapi.responses import RedirectResponse, Response
from core.settings import get_site_favicon, init_settings, settings_router
from core.themes import theme_manager, THEMES_DIR
from core.admin import admin_router
from core.auth import auth_router
from core.plugins import plugin_manager # Usando nuestro nuevo gestor
from core.crud import get_post_by_slug
from core.i18n import _, current_lang, translator
from core.hooks import hooks
from core.db import engine, Base
from core.logger import setup_logging, get_logger
from core.setup import ensure_directories_exist # Importamos la nueva función
from core.install import init_installer, install_router
from core.media import UPLOADS_DIR, media_router

# Configuramos el logging antes de hacer cualquier otra cosa
setup_logging()

# Obtenemos un logger para el archivo principal
logger = get_logger("Core")

@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info(_("startup_msg"))
    ensure_directories_exist()

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    logger.info(_("db_ready"))

    await init_installer()
    await init_settings()

    plugin_manager.bind_app(app)
    await plugin_manager.sync_state_from_db()
    await theme_manager.load_active_theme_from_db()

    yield

    logger.info(_("shutdown_msg"))
    hooks.do_action("cms_shutdown")

# Inicializamos el framework
app = FastAPI(title="PyCMS", lifespan=lifespan)

@app.middleware("http")
async def language_middleware(request: Request, call_next):
    """
    Detecta el idioma de la petición con el siguiente orden de prioridad:
    1) ?lang=xx en la URL
    2) Cookie pycms_lang
    3) Cabecera Accept-Language del navegador
    4) Idioma por defecto del sitio (translator.default_lang)
    """
    query_lang = request.query_params.get("lang")
    lang = query_lang or request.cookies.get("pycms_lang")

    if not lang:
        accept_lang = request.headers.get("Accept-Language", "")
        if accept_lang:
            lang = accept_lang.split(",")[0].split("-")[0]

    lang = (lang or translator.default_lang).lower()
    if lang not in translator.available_languages:
        lang = translator.default_lang

    token = current_lang.set(lang)
    try:
        response = await call_next(request)
    finally:
        current_lang.reset(token)

    # Guardar cookie DESPUÉS de obtener response si vino ?lang= válido en la URL
    if query_lang and query_lang.lower() in translator.available_languages:
        response.set_cookie(
            "pycms_lang",
            lang,
            path="/",
            max_age=60 * 60 * 24 * 365,
            samesite="lax",
        )

    return response

# Archivos estáticos
app.mount("/themes", StaticFiles(directory=str(THEMES_DIR)), name="themes")
app.mount("/uploads", StaticFiles(directory=str(UPLOADS_DIR)), name="uploads")
app.mount("/admin/static", StaticFiles(directory="core/admin/static"), name="admin-static")

# Routers del sistema y administración
app.include_router(install_router)
app.include_router(auth_router)
app.include_router(admin_router)
app.include_router(media_router)
app.include_router(settings_router)

if not getattr(app, "_plugins_bootstrapped", False):
    app._plugins_bootstrapped = True
    plugin_manager.bind_app(app)
    plugin_manager.activate_all()
    hooks.do_action("cms_init")
    hooks.do_action("admin_register_routes", app)

@app.get("/favicon.ico", include_in_schema=False)
async def favicon_redirect():
    favicon_url = get_site_favicon()
    if favicon_url:
        return RedirectResponse(url=favicon_url, status_code=302)
    return Response(status_code=204)

# Definimos una ruta que capture cualquier path, ej: midominio.com/mi-primer-post
# Usamos {slug:path} para que también capture URLs con subniveles (ej: /categoria/mi-post)
@app.get("/fonts/custom.css", include_in_schema=False)
async def custom_fonts_stylesheet() -> Response:
    """Genera reglas @font-face dinámicas para tipografías subidas en content/uploads."""
    format_map = {
        ".woff2": "woff2",
        ".woff": "woff",
        ".ttf": "truetype",
        ".otf": "opentype",
    }
    rules: list[str] = []
    if UPLOADS_DIR.exists():
        for path in sorted(UPLOADS_DIR.iterdir()):
            if not path.is_file():
                continue
            ext = path.suffix.lower()
            if ext not in format_map:
                continue
            raw_stem = path.stem
            clean_name = raw_stem[9:] if len(raw_stem) > 9 and raw_stem[8] == "_" else raw_stem
            font_family = clean_name.replace("-", " ").replace("_", " ").strip() or raw_stem
            fmt = format_map[ext]
            rules.append(
                f'@font-face {{\n'
                f'  font-family: "{font_family}";\n'
                f'  src: url("/uploads/{path.name}") format("{fmt}");\n'
                f'  font-weight: 100 900;\n'
                f'  font-style: normal;\n'
                f'  font-display: swap;\n'
                f'}}'
            )
    return Response(content="\n\n".join(rules), media_type="text/css")


# Asegurar que todos los plugins activos tengan sus rutas antes del catch-all
for _p_info in list(plugin_manager._registry.values()):
    if _p_info.is_active:
        plugin_manager._register_plugin_routes(_p_info)

@app.get("/{slug:path}")
async def serve_page(request: Request, slug: str = "home"):
    target_slug = slug.strip("/") or "home"
    post_data = await get_post_by_slug(target_slug)
    if not post_data:
        page_404 = await get_post_by_slug("404")
        if page_404:
            page_404 = hooks.apply_filters("the_post_data", page_404)
            tpl_404 = theme_manager.resolve_template(
                post_type=page_404.get("post_type", "post") if isinstance(page_404, dict) else getattr(page_404, "post_type", "post"),
                custom_template=(page_404.get("meta", {}) if isinstance(page_404, dict) else getattr(page_404, "meta", {}) or {}).get("template"),
            )
            return theme_manager.templates.TemplateResponse(
                request=request,
                name=tpl_404,
                context={"post": page_404},
                status_code=404,
            )
        raise HTTPException(status_code=404, detail="Página no encontrada")

    post_data = hooks.apply_filters("the_post_data", post_data)

    custom_tpl = post_data.get("meta", {}).get("template")
    template_name = theme_manager.resolve_template(
        post_type=post_data.get("post_type", "post"),
        custom_template=custom_tpl,
    )

    return theme_manager.templates.TemplateResponse(
        request=request,
        name=template_name,
        context={"post": post_data},
    )

def start():
    """Punto de entrada principal para ejecutar el servidor."""
    # Usamos "127.0.0.1" para que solo acepte conexiones locales (del proxy Apache)
    uvicorn.run(
        "__main__:app",
        host="127.0.0.1",
        port=9080,
        reload=False,
        proxy_headers=True, # Vital para que FastAPI entienda que está detrás de un proxy HTTPS
        forwarded_allow_ips="*" # Permite recibir la IP real del cliente desde Apache
    )

if __name__ == "__main__":
    host = os.getenv("HOST", "0.0.0.0")
    port = int(os.getenv("PORT", "9080"))
    uvicorn.run("__main__:app", host=host, port=port, proxy_headers=True, forwarded_allow_ips="*")
