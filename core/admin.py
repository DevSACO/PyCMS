from pathlib import Path as FilePath
from urllib.parse import quote_plus
# core/admin.py
import re
from fastapi import APIRouter, Depends, File, Form, HTTPException, Path, Query, Request, UploadFile
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from core.crud import (
    create_post,
    delete_post,
    get_all_posts,
    get_post_by_id,
    update_post,
)
from core.hooks import hooks
from core.i18n import _, translator
from core.security import get_current_admin
from core.themes import theme_manager
from core.plugins import plugin_manager

SLUG_PATTERN = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")

# 🚀 MAGIA: Protegemos TODO el enrutador admin de un solo golpe
admin_router = APIRouter(
    prefix="/admin",
    tags=["admin"],
    dependencies=[Depends(get_current_admin)] # <-- ¡Esta línea bloquea el acceso público!
)


# --- Cache-busting automático por hash SHA-256 para archivos estáticos ---

import hashlib as _hashlib
from pathlib import Path as _PathlibPath

from functools import lru_cache as _lru_cache


@_lru_cache(maxsize=128)

def _static_file_hash(rel_path: str) -> str:

    base_dir = _PathlibPath(__file__).resolve().parent.parent

    target = (base_dir / rel_path.lstrip("/")).resolve()

    try:

        target.relative_to(base_dir)

    except ValueError:

        return "1"

    if not target.is_file():

        return "1"

    return _hashlib.sha256(target.read_bytes()).hexdigest()[:10]


def static_url(url_path: str) -> str:

    clean = url_path.split("?", 1)[0]

    if clean.startswith("/admin/static/"):

        rel = "core/" + clean.lstrip("/")

    else:

        rel = clean.lstrip("/")

    return f"{clean}?v={_static_file_hash(rel)}"

admin_templates = Jinja2Templates(directory="core/admin/templates")


admin_templates.env.globals["static_url"] = static_url
def get_admin_theme_tokens() -> dict[str, str]:
    return theme_manager.get_active_theme_tokens()

admin_templates.env.globals["admin_tokens"] = get_admin_theme_tokens
admin_templates.env.globals["admin_theme_vars"] = theme_manager.render_admin_theme_vars
admin_templates.env.globals["_"] = _
admin_templates.env.globals["get_lang"] = translator.get_lang
admin_templates.env.globals["available_langs"] = lambda: translator.available_languages
admin_templates.env.globals["lang_name"] = translator.get_lang_name
admin_templates.env.globals["hooks"] = hooks
admin_templates.env.globals["is_plugin_active"] = plugin_manager.is_active

def normalize_slug(raw_slug: str) -> str:
    """Valida y normaliza slugs usando re.prefixmatch() de Python 3.15."""
    cleaned = raw_slug.strip().lower().replace(" ", "-")
    if not SLUG_PATTERN.prefixmatch(cleaned):
        cleaned = re.sub(r"[^a-z0-9-]", "", cleaned).strip("-") or "sin-titulo"
    return cleaned

@admin_router.get("")
@admin_router.get("/")
async def admin_index() -> RedirectResponse:
    """Redirige /admin y /admin/ al listado principal de entradas."""
    return RedirectResponse(url="/admin/posts", status_code=303)

@admin_router.get("/themes", response_class=HTMLResponse)
async def list_themes(request: Request) -> HTMLResponse:
    """Pantalla equivalente a Apariencia -> Temas en WordPress."""
    themes = theme_manager.list_themes()
    return admin_templates.TemplateResponse(
        request=request,
        name="themes.html",
        context={
            "themes": themes,
            "active_theme": theme_manager.active_theme_slug,
        },
    )

@admin_router.post("/themes/activate")
async def activate_theme(theme_slug: str = Form(...)) -> RedirectResponse:
    """Activa un tema en caliente."""
    success = await theme_manager.set_active_theme(theme_slug)
    if not success:
        raise HTTPException(status_code=404, detail="Tema no encontrado.")
    return RedirectResponse(url="/admin/themes", status_code=303)

@admin_router.get("/posts", response_class=HTMLResponse)
async def list_posts(request: Request) -> HTMLResponse:
    posts = await get_all_posts()
    return admin_templates.TemplateResponse(
        request=request,
        name="posts.html",
        context={"posts": posts}
    )

@admin_router.post("/post-delete/{post_id}")
async def handle_delete_post(post_id: int = Path(...)) -> RedirectResponse:
    """Recibe la orden de borrar desde un botón form y redirige a la lista"""
    success = await delete_post(post_id)

    match success:
        case False:
             raise HTTPException(status_code=404, detail="No se pudo eliminar el post.")
        case True:
            # Status 303 indica que la redirección POST a GET fue exitosa
            return RedirectResponse(url="/admin/posts", status_code=303)


@admin_router.get("/plugins", response_class=HTMLResponse)
async def list_plugins_page(request: Request) -> HTMLResponse:
    """Gestor de plugins instalados y subida de paquetes .zip / .tar.*"""
    plugins = plugin_manager.list_plugins()
    return admin_templates.TemplateResponse(
        request=request,
        name="plugins.html",
        context={
            "plugins": plugins,
            "notice": request.query_params.get("notice", ""),
            "error": request.query_params.get("error", ""),
        },
    )


@admin_router.post("/plugins/toggle")
async def toggle_plugin_route(
    plugin_name: str = Form(...),
    action: str = Form(...),
) -> RedirectResponse:
    enable = action == "activate"
    success = await plugin_manager.set_plugin_state(plugin_name, enable)
    if not success:
        detail = plugin_manager.get_plugin_error(plugin_name) if enable else None
        base_msg = f"No se pudo {'activar' if enable else 'desactivar'} el plugin '{plugin_name}'."
        full_msg = f"{base_msg} Detalle: {detail}" if detail else base_msg
        msg = quote_plus(full_msg)
        return RedirectResponse(url=f"/admin/plugins?error={msg}", status_code=303)
    msg = quote_plus(
        f"Plugin '{plugin_name}' {'activado' if enable else 'desactivado'} correctamente."
    )
    return RedirectResponse(url=f"/admin/plugins?notice={msg}", status_code=303)


@admin_router.post("/plugins/upload")
async def upload_plugin_archive(
    plugin_archive: UploadFile = File(...),
) -> RedirectResponse:
    filename = FilePath(plugin_archive.filename or "").name
    if not filename:
        return RedirectResponse(
            url=f"/admin/plugins?error={quote_plus('Selecciona un archivo comprimido válido.')}",
            status_code=303,
        )

    max_bytes = 50 * 1024 * 1024  # 50 MB
    raw = await plugin_archive.read(max_bytes + 1)
    await plugin_archive.close()

    if len(raw) > max_bytes:
        return RedirectResponse(
            url=f"/admin/plugins?error={quote_plus('El paquete supera el límite de 50 MB.')}",
            status_code=303,
        )

    ok, message = plugin_manager.install_plugin_archive(filename, raw)
    param = "notice" if ok else "error"
    return RedirectResponse(url=f"/admin/plugins?{param}={quote_plus(message)}", status_code=303)


@admin_router.post("/plugins/delete")
async def delete_plugin_route(
    plugin_name: str = Form(...),
) -> RedirectResponse:
    ok, message = await plugin_manager.delete_plugin(plugin_name)
    param = "notice" if ok else "error"
    return RedirectResponse(url=f"/admin/plugins?{param}={quote_plus(message)}", status_code=303)
