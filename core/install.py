# core/install.py
from fastapi import APIRouter, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import func, select

from core.db import AsyncSessionLocal
from core.hooks import hooks
from core.i18n import _, translator
from core.logger import get_logger
from core.models import Post, User
from core.security import get_password_hash

logger = get_logger("Install")

install_router = APIRouter(tags=["install"])
from core.admin import static_url
install_templates = Jinja2Templates(directory="core/admin/templates")
install_templates.env.globals["static_url"] = static_url
install_templates.env.globals["_"] = _
install_templates.env.globals["get_lang"] = translator.get_lang
install_templates.env.globals["available_langs"] = lambda: translator.available_languages

# Estado en memoria para evitar consultas SQL en cada petición pública
_is_installed: bool = False


async def check_installation_state() -> bool:
    """Verifica si ya existe al menos un usuario en PostgreSQL."""
    global _is_installed
    if _is_installed:
        return True

    async with AsyncSessionLocal() as session:
        count = await session.scalar(select(func.count()).select_from(User))
        _is_installed = bool(count and count > 0)
    return _is_installed


async def ensure_initial_home() -> None:
    """Crea la página 'home' de bienvenida en el idioma activo del servidor si no existe."""
    async with AsyncSessionLocal() as session:
        existing = await session.scalar(select(Post).where(Post.slug == "home"))
        if existing:
            return

        welcome_title = _("install_welcome_title")
        welcome_subtitle = _("install_welcome_subtitle")

        welcome_html = f"""
<section class="bg-gradient-to-br from-blue-700 via-indigo-800 to-slate-950 text-white py-28 px-6">
    <div class="max-w-4xl mx-auto text-center space-y-6">
        <span class="inline-block px-3 py-1 rounded-full bg-white/10 text-xs font-semibold tracking-wider uppercase">
            PyCMS 1.0 • Python 3.15
        </span>
        <h1 class="text-4xl md:text-6xl font-extrabold tracking-tight">{welcome_title}</h1>
        <p class="text-lg md:text-xl text-slate-200 max-w-2xl mx-auto">
            {welcome_subtitle}
        </p>
    </div>
</section>
""".strip()

        home_post = Post(
            slug="home",
            title=welcome_title,
            content=welcome_html,
            post_type="page",
            status="publish",
            meta={
                "autor": "PyCMS",
                "blocks": {
                    "builder": "alpine-tailwind",
                    "accent": "blue",
                    "sections": [
                        {
                            "id": "welcome-hero",
                            "type": "hero",
                            "data": {
                                "heading": welcome_title,
                                "subheading": welcome_subtitle,
                                "btnText": "",
                                "btnUrl": "",
                                "bgImage": "",
                                "theme": "gradient",
                                "animate": True,
                            },
                        }
                    ],
                },
            },
        )
        session.add(home_post)
        await session.commit()
        logger.info(_("log_home_created"))


def render_install_banner() -> str:
    """Inyecta el botón flotante en wp_footer en el idioma de la petición actual."""
    if _is_installed:
        return ""
    msg = _("install_banner_msg")
    btn = _("install_banner_btn")
    return f"""
    <div style="position:fixed;bottom:24px;right:24px;z-index:9999;background:#0f172a;color:#fff;padding:16px 20px;border-radius:12px;box-shadow:0 10px 25px rgba(0,0,0,0.3);display:flex;align-items:center;gap:14px;font-family:system-ui,sans-serif;border:1px solid #334155;">
        <span style="font-size:14px;">{msg}</span>
        <a href="/install" style="background:#2563eb;color:#fff;padding:8px 14px;border-radius:8px;text-decoration:none;font-size:13px;font-weight:600;">
            {btn}
        </a>
    </div>
    """


async def init_installer() -> None:
    """Se llama una sola vez en el lifespan de __main__.py."""
    await ensure_initial_home()
    installed = await check_installation_state()
    if not installed:
        hooks.add_action("wp_footer", render_install_banner, priority=1)
        logger.warning(_("log_no_admin"))


@install_router.get("/install", response_class=HTMLResponse)
async def install_page(request: Request):
    """Muestra el formulario de creación del administrador solo si no existe uno."""
    if await check_installation_state():
        return RedirectResponse(url="/login", status_code=303)

    return install_templates.TemplateResponse(
        request=request,
        name="install.html",
        context={"error": None},
    )

@install_router.post("/install")
async def perform_install(
    request: Request,
    username: str = Form("admin"),
    email: str = Form("admin@localhost"),
    password: str = Form(...),
    password_confirm: str = Form(...),
):
    """Crea el primer administrador y bloquea permanentemente /install."""
    global _is_installed
    if await check_installation_state():
        return RedirectResponse(url="/login", status_code=303)

    clean_user = username.strip() or "admin"
    clean_email = email.strip() or "admin@localhost"

    if len(password) < 8:
        return install_templates.TemplateResponse(
            request=request,
            name="install.html",
            context={"error": _("install_err_short_pass")},
        )

    if password != password_confirm:
        return install_templates.TemplateResponse(
            request=request,
            name="install.html",
            context={"error": _("install_err_mismatch")},
        )

    async with AsyncSessionLocal() as session:
        admin_user = User(
            username=clean_user,
            email=clean_email,
            password_hash=get_password_hash(password),
        )
        session.add(admin_user)
        await session.commit()

    _is_installed = True
    logger.info(_("log_admin_created", username=clean_user))
    return RedirectResponse(url="/login", status_code=303)


async def ensure_default_404_page() -> None:
    """Crea en la primera instalación una página 404 editable en Page Builder (estilo GitHub sin barra de búsqueda)."""
    try:
        from core.crud import create_post, get_post_by_slug
    except Exception:
        return

    existing = await get_post_by_slug("404")
    if existing:
        return

    blocks_payload = {
        "builder": "alpine-tailwind",
        "accent": "slate",
        "sections": [
            {
                "id": "err404-navbar",
                "type": "navbar",
                "data": {
                    "brand": "PyCMS",
                    "btnText": "Inicio",
                    "btnUrl": "/",
                    "linksCsv": "Inicio:/, Contacto:/contact",
                    "theme": "dark",
                    "animate": False,
                    "hSlideMode": "none",
                    "textColor": "",
                    "fontFamily": "",
                    "bgColor": "",
                    "sectionBgUrl": "",
                    "sectionBgOpacity": 25
                }
            },
            {
                "id": "err404-paragraph",
                "type": "paragraph",
                "data": {
                    "heading": "404 — Página no encontrada",
                    "subheading": "Esta no es la página web que estás buscando.",
                    "body": "Es posible que el enlace esté roto o que la página haya sido movida o eliminada.\n- Puedes volver a la página principal desde el botón inferior.\n- Edita este bloque desde Page Builder y agrega tu imagen o ilustración desde la pestaña Fondo.",
                    "btnText": "Volver al inicio",
                    "btnUrl": "/",
                    "hSlideMode": "slide_left",
                    "theme": "light",
                    "animate": True,
                    "textColor": "",
                    "fontFamily": "",
                    "bgColor": "",
                    "sectionBgUrl": "",
                    "sectionBgOpacity": 30
                }
            },
            {
                "id": "err404-spacer",
                "type": "spacer",
                "data": {
                    "desktopHeight": "auto",
                    "theme": "light",
                    "animate": False,
                    "textColor": "",
                    "fontFamily": "",
                    "bgColor": "",
                    "sectionBgUrl": "",
                    "sectionBgOpacity": 25
                }
            },
            {
                "id": "err404-footer",
                "type": "footer",
                "data": {
                    "brand": "PyCMS",
                    "logoUrl": "",
                    "address": "",
                    "privacyLabel": "Aviso de privacidad",
                    "privacyUrl": "/terms-privacy",
                    "quickLinksCsv": "Inicio:/, Contacto:/contact",
                    "contactTitle": "Contáctanos",
                    "contactInfo": "",
                    "mediaUrl": "",
                    "loopVideoBg": True,
                    "copyright": "© 2026 PyCMS.",
                    "theme": "dark",
                    "animate": False,
                    "textColor": "",
                    "fontFamily": "",
                    "bgColor": "",
                    "sectionBgUrl": "",
                    "sectionBgOpacity": 25
                }
            }
        ]
    }

    html_404 = """
<header class="bg-slate-950 text-white border-b border-slate-800/40 sticky top-0 z-40">
  <div class="max-w-6xl mx-auto px-6 h-16 flex items-center justify-between">
    <a href="/" class="text-xl font-extrabold tracking-tight text-inherit">PyCMS</a>
    <a href="/" class="px-4 py-2 rounded-lg text-sm font-semibold bg-slate-700 hover:bg-slate-600 text-white">Inicio</a>
  </div>
</header>
<section class="bg-white text-slate-900 relative overflow-hidden py-20 px-6">
  <div class="relative z-10 max-w-4xl mx-auto space-y-5">
    <p class="text-xs md:text-sm font-semibold uppercase tracking-wider text-slate-600">Esta no es la página web que estás buscando.</p>
    <h1 class="text-4xl md:text-6xl font-extrabold tracking-tight text-inherit">404 — Página no encontrada</h1>
    <p class="text-base md:text-lg leading-relaxed text-slate-600">Es posible que el enlace esté roto o que la página haya sido movida o eliminada.</p>
    <div class="pt-3">
      <a href="/" class="inline-block px-6 py-3 rounded-xl font-semibold bg-slate-700 hover:bg-slate-600 text-white">Volver al inicio</a>
    </div>
  </div>
</section>
<footer class="bg-slate-950 text-white py-12 px-6 border-t border-slate-800/40">
  <div class="max-w-6xl mx-auto text-center text-xs text-slate-300">© 2026 PyCMS.</div>
</footer>
""".strip()

    import json
    try:
        await create_post(
            title="Error 404 — Página no encontrada",
            slug="404",
            content=html_404,
            post_type="page",
            blocks_json=json.dumps(blocks_payload, ensure_ascii=False),
        )
    except Exception:
        pass
