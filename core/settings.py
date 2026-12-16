# core/settings.py
import html
import mimetypes

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse, JSONResponse
from fastapi.templating import Jinja2Templates

from core.db import AsyncSessionLocal
from core.hooks import hooks
from core.plugins import plugin_manager
from core.i18n import _, translator
from core.logger import get_logger
from core.models import Option
from core.security import get_current_admin
from core.themes import theme_manager

logger = get_logger("Settings")

settings_router = APIRouter(
    prefix="/admin/settings",
    tags=["settings"],
    dependencies=[Depends(get_current_admin)],
)

from core.admin import static_url

settings_templates = Jinja2Templates(directory="core/admin/templates")


settings_templates.env.globals["static_url"] = static_url
def get_admin_theme_tokens() -> dict[str, str]:
    return theme_manager.get_active_theme_tokens()

settings_templates.env.globals["admin_tokens"] = get_admin_theme_tokens
settings_templates.env.globals["admin_theme_vars"] = theme_manager.render_admin_theme_vars
settings_templates.env.globals["_"] = _
settings_templates.env.globals["get_lang"] = translator.get_lang
settings_templates.env.globals["available_langs"] = lambda: translator.available_languages
settings_templates.env.globals["hooks"] = hooks
settings_templates.env.globals["is_plugin_active"] = plugin_manager.is_active
settings_templates.env.globals["lang_name"] = translator.get_lang_name

# Caché en memoria del favicon activo
_site_favicon: str = ""


def get_site_favicon() -> str:
    """Devuelve la URL actual del favicon global."""
    return _site_favicon


def render_favicon_tags() -> str:
    """Inyecta las etiquetas <link> del favicon en wp_head para todas las páginas."""
    if not _site_favicon:
        return ""

    safe_url = html.escape(_site_favicon, quote=True)
    mime_type, _enc = mimetypes.guess_type(_site_favicon)
    type_attr = f' type="{mime_type}"' if mime_type else ""

    return (
        f'<link rel="icon" href="{safe_url}"{type_attr}>\n'
        f'    <link rel="shortcut icon" href="{safe_url}"{type_attr}>\n'
        f'    <link rel="apple-touch-icon" href="{safe_url}">'
    )


async def init_settings() -> None:
    """Carga el favicon y el idioma global desde PostgreSQL al arrancar."""
    global _site_favicon
    async with AsyncSessionLocal() as session:
        opt_fav = await session.get(Option, "site_favicon")
        _site_favicon = (opt_fav.value or "").strip() if opt_fav else ""

        opt_lang = await session.get(Option, "site_lang")
        if opt_lang and opt_lang.value in translator.available_languages:
            translator.default_lang = opt_lang.value

    hooks.add_action("wp_head", render_favicon_tags, priority=2)
    if _site_favicon:
        logger.info(f"🔖 Favicon global cargado: {_site_favicon}")



@settings_router.get("", response_class=HTMLResponse)
async def settings_page(request: Request) -> HTMLResponse:
    """Pantalla de Ajustes Generales (Favicon global)."""
    return settings_templates.TemplateResponse(
        request=request,
        name="settings.html",
        context={
            "favicon_url": _site_favicon,
            "saved": request.query_params.get("saved") == "1",
        },
    )

@settings_router.post("")
async def save_settings(
    favicon_url: str = Form(""),
    site_lang: str = Form(""),
) -> RedirectResponse:
    """Guarda el favicon global y el idioma en PostgreSQL + cookie."""
    global _site_favicon
    clean_url = favicon_url.strip()
    clean_lang = site_lang.strip().lower()
    valid_lang = clean_lang in translator.available_languages

    async with AsyncSessionLocal() as session:
        # 1. Guardar favicon
        opt_fav = await session.get(Option, "site_favicon")
        if opt_fav:
            opt_fav.value = clean_url
        else:
            session.add(Option(key="site_favicon", value=clean_url))

        # 2. Guardar idioma global en BD y aplicarlo como default
        if valid_lang:
            opt_lang = await session.get(Option, "site_lang")
            if opt_lang:
                opt_lang.value = clean_lang
            else:
                session.add(Option(key="site_lang", value=clean_lang))
            translator.default_lang = clean_lang

        await session.commit()

    _site_favicon = clean_url
    logger.info(f"⚙️ Ajustes actualizados | favicon={clean_url or '(vacío)'} | lang={clean_lang if valid_lang else translator.default_lang}")

    # Pasar ?lang= en la redirección garantiza que language_middleware lo aplique al instante
    redirect_url = f"/admin/settings?saved=1&lang={clean_lang}" if valid_lang else "/admin/settings?saved=1"
    response = RedirectResponse(url=redirect_url, status_code=303)

    if valid_lang:
        response.set_cookie(
            "pycms_lang",
            clean_lang,
            path="/",
            max_age=60 * 60 * 24 * 365,
            samesite="lax",
        )

    return response

@settings_router.post("/lang")
async def quick_change_lang(lang: str = Form(...)):
    """Cambia el idioma global al vuelo desde los editores."""
    clean_lang = lang.strip().lower()
    if clean_lang not in translator.available_languages:
        return JSONResponse({"ok": False}, status_code=400)

    async with AsyncSessionLocal() as session:
        opt_lang = await session.get(Option, "site_lang")
        if opt_lang:
            opt_lang.value = clean_lang
        else:
            session.add(Option(key="site_lang", value=clean_lang))
        await session.commit()

    translator.default_lang = clean_lang
    response = JSONResponse({"ok": True, "lang": clean_lang})
    response.set_cookie("pycms_lang", clean_lang, path="/", max_age=60 * 60 * 24 * 365, samesite="lax")
    return response
