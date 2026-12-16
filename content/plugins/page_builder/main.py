from pathlib import Path as FilePath

from fastapi import Depends, FastAPI, Form, HTTPException, Path, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from core.admin import normalize_slug, static_url
from core.crud import create_post, get_post_by_id, update_post
from core.hooks import hooks
from core.i18n import _, translator
from core.logger import get_logger
from core.plugins import plugin_manager
from core.security import get_current_admin
from core.themes import theme_manager

logger = get_logger("PageBuilderPlugin")
PLUGIN_SLUG = "page_builder"
PLUGIN_DIR = FilePath(__file__).resolve().parent
TEMPLATES_DIR = PLUGIN_DIR / "templates"


def _ensure_active() -> None:
    if not plugin_manager.is_active(PLUGIN_SLUG):
        raise HTTPException(status_code=404, detail="El plugin page_builder está desactivado.")


def _build_templates() -> Jinja2Templates:
    tpl = Jinja2Templates(directory=str(TEMPLATES_DIR))
    tpl.env.globals["static_url"] = static_url
    tpl.env.globals["admin_tokens"] = theme_manager.get_active_theme_tokens
    tpl.env.globals["admin_theme_vars"] = theme_manager.render_admin_theme_vars
    tpl.env.globals["_"] = _
    tpl.env.globals["get_lang"] = translator.get_lang
    tpl.env.globals["available_langs"] = lambda: translator.available_languages
    tpl.env.globals["lang_name"] = translator.get_lang_name
    tpl.env.globals["hooks"] = hooks
    return tpl


def register(app: FastAPI) -> None:
    if getattr(app, "_page_builder_registered", False):
        return
    app._page_builder_registered = True
    templates = _build_templates()

    @app.get("/admin/page-builder", response_class=HTMLResponse, dependencies=[Depends(get_current_admin)])
    async def new_page_builder(request: Request) -> HTMLResponse:
        _ensure_active()
        return templates.TemplateResponse(
            request=request,
            name="page_builder.html",
            context={"post": None},
        )

    @app.post("/admin/page-builder", dependencies=[Depends(get_current_admin)])
    async def save_new_page_builder(
        request: Request,
        title: str = Form(...),
        slug: str = Form(...),
        content: str = Form(""),
        post_type: str = Form("page"),
        blocks_json: str = Form("{}"),
    ) -> RedirectResponse:
        _ensure_active()
        clean_slug = normalize_slug(slug)
        await create_post(title, clean_slug, content, "page", blocks_json)
        return RedirectResponse(url=f"/{clean_slug}", status_code=303)

    @app.get("/admin/page-edit/{post_id}", response_class=HTMLResponse, dependencies=[Depends(get_current_admin)])
    async def edit_page_builder_form(
        request: Request,
        post_id: int = Path(...),
    ) -> HTMLResponse:
        _ensure_active()
        post = await get_post_by_id(post_id)
        if post is None:
            raise HTTPException(status_code=404, detail="La página no existe.")
        return templates.TemplateResponse(
            request=request,
            name="page_builder.html",
            context={"post": post},
        )

    @app.post("/admin/page-edit/{post_id}", dependencies=[Depends(get_current_admin)])
    async def handle_edit_page_builder(
        request: Request,
        post_id: int = Path(...),
        title: str = Form(...),
        slug: str = Form(...),
        content: str = Form(""),
        post_type: str = Form("page"),
        blocks_json: str = Form("{}"),
    ) -> RedirectResponse:
        _ensure_active()
        clean_slug = normalize_slug(slug)
        success = await update_post(post_id, title, clean_slug, content, "page", blocks_json)
        if not success:
            raise HTTPException(status_code=404, detail="Error al actualizar. Página no encontrada.")
        return RedirectResponse(url="/admin/posts", status_code=303)


def _render_create_menu(request=None) -> str:
    if not plugin_manager.is_active(PLUGIN_SLUG):
        return ""
    path = getattr(getattr(request, "url", None), "path", "") or ""
    active_cls = " is-active" if path.startswith("/admin/page-builder") else ""
    return (
        f'<li><a href="/admin/page-builder" class="{active_cls.strip()}">'
        '<svg class="nav-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
        '<rect x="3" y="3" width="18" height="18" rx="2"/><path d="M3 9h18M9 21V9"/></svg>'
        f'<span>{_("menu_new_page")}</span></a></li>'
    )


if not getattr(hooks, "_page_builder_menu_hooked", False):
    hooks._page_builder_menu_hooked = True
    hooks.add_action("admin_create_menu_items", _render_create_menu, priority=20)
