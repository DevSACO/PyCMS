# core/themes.py
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from fastapi.templating import Jinja2Templates
from jinja2 import ChoiceLoader, Environment, FileSystemLoader, select_autoescape
from sqlalchemy import select

from core.db import AsyncSessionLocal
from core.hooks import hooks
from core.i18n import _
from core.logger import get_logger
from core.models import Option

logger = get_logger("Themes")

BASE_DIR = Path(__file__).resolve().parent.parent
THEMES_DIR = BASE_DIR / "content" / "themes"


DEFAULT_THEME_TOKENS: dict[str, str] = {
    "bg_page": "#ffffff",
    "bg_surface": "#f8fafc",
    "text_main": "#0f172a",
    "text_muted": "#475569",
    "accent": "#2563eb",
    "accent_hover": "#1d4ed8",
    "border": "#e2e8f0",
    "border_strong": "#cbd5e1",
    "radius": "8px",
    "font_family": 'system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif',
    "admin_sidebar_bg": "#1d2327",
    "admin_topbar_bg": "#1d2327",
    "admin_text_light": "#f0f0f1",
    "admin_hover": "#2c3338",
}

@dataclass(slots=True, kw_only=True)
class ThemeInfo:
    slug: str
    name: str
    version: str = "1.0.0"
    author: str = "Anónimo"
    description: str = ""
    parent: str | None = "default"
    folder_path: Path
    external_css: list[str] = field(default_factory=list)
    internal_css: list[str] = field(default_factory=list)
    tokens: dict[str, str] = field(default_factory=dict)


class ThemeManager:
    """Gestor de temas con soporte de herencia, plantillas globales y CSS internos/externos."""

    def __init__(self, themes_dir: Path) -> None:
        self.themes_dir = themes_dir
        self.active_theme_slug: str = "default"
        self._registry: dict[str, ThemeInfo] = {}

        # Entorno Jinja2 dinámico que se actualiza al cambiar de tema
        self.env = Environment(
            loader=self._build_loader("default"),
            autoescape=select_autoescape(["html", "xml"]),
        )
        self._register_globals()
        self.templates = Jinja2Templates(env=self.env)

    def _register_globals(self) -> None:
        """Inyecta helpers globales disponibles en cualquier plantilla de cualquier tema."""
        self.env.globals["_"] = _
        self.env.globals["wp_head"] = lambda: hooks.do_action_to_string("wp_head")
        self.env.globals["wp_footer"] = lambda: hooks.do_action_to_string("wp_footer")
        self.env.globals["theme_asset"] = self.get_asset_url

    def discover_themes(self) -> dict[str, ThemeInfo]:
        """Escanea content/themes/ y lee el theme.json de cada carpeta."""
        self._registry.clear()
        if not self.themes_dir.exists():
            self.themes_dir.mkdir(parents=True, exist_ok=True)

        for folder in self.themes_dir.iterdir():
            if not folder.is_dir():
                continue

            slug = folder.name
            manifest_file = folder / "theme.json"
            data: dict[str, Any] = {}

            if manifest_file.is_file():
                try:
                    data = json.loads(manifest_file.read_text(encoding="utf-8"))
                except json.JSONDecodeError as e:
                    logger.error(_("theme_json_error", slug=slug, error=e))

            styles = data.get("styles", {})
            self._registry[slug] = ThemeInfo(
                slug=slug,
                name=data.get("name", slug.replace("-", " ").title()),
                version=data.get("version", "1.0.0"),
                author=data.get("author", "Desconocido"),
                description=data.get("description", ""),
                parent=data.get("parent", "default") if slug != "default" else None,
                folder_path=folder,
                external_css=styles.get("external", []),
                internal_css=styles.get("internal", []),
                tokens=data.get("tokens", {}) or {},
            )

        logger.info(_("themes_discovered", count=len(self._registry)))
        return self._registry

    def _build_loader(self, theme_slug: str) -> ChoiceLoader:
        """
        Construye el orden de búsqueda de plantillas en cascada:
        1. Carpeta del tema activo
        2. Carpeta del tema padre (si existe)
        3. Carpeta global 'default'
        """
        search_paths: list[Path] = []
        active_path = self.themes_dir / theme_slug
        if active_path.exists():
            search_paths.append(active_path)

        theme_info = self._registry.get(theme_slug)
        if theme_info and theme_info.parent:
            parent_path = self.themes_dir / theme_info.parent
            if parent_path.exists() and parent_path not in search_paths:
                search_paths.append(parent_path)

        default_path = self.themes_dir / "default"
        if default_path.exists() and default_path not in search_paths:
            search_paths.append(default_path)

        return ChoiceLoader([FileSystemLoader(str(p)) for p in search_paths])

    async def load_active_theme_from_db(self) -> None:
        """Carga el tema activo guardado en PostgreSQL al iniciar el servidor."""
        self.discover_themes()
        async with AsyncSessionLocal() as session:
            opt = await session.get(Option, "active_theme")
            slug = opt.value if opt and opt.value in self._registry else "default"

        self.apply_theme(slug)
        # Registramos el inyector automático de CSS en wp_head
        hooks.add_action("wp_head", self.render_theme_styles, priority=5)
        hooks.add_action("wp_head", self.render_marquee_styles, priority=6)

    def apply_theme(self, theme_slug: str) -> bool:
        """Cambia el loader de Jinja2 en caliente sin reiniciar el servidor."""
        if theme_slug not in self._registry:
            logger.warning(_("theme_not_found", slug=theme_slug))
            theme_slug = "default"

        self.active_theme_slug = theme_slug
        self.env.loader = self._build_loader(theme_slug)
        if self.env.cache is not None:
            self.env.cache.clear()

        logger.info(_("theme_applied", slug=theme_slug))
        return True

    async def set_active_theme(self, theme_slug: str) -> bool:
        """Guarda el nuevo tema activo en PostgreSQL y lo aplica al instante."""
        self.discover_themes()
        if theme_slug not in self._registry:
            return False

        async with AsyncSessionLocal() as session:
            opt = await session.get(Option, "active_theme")
            if opt:
                opt.value = theme_slug
            else:
                session.add(Option(key="active_theme", value=theme_slug))
            await session.commit()

        return self.apply_theme(theme_slug)

    def get_asset_url(self, relative_path: str) -> str:
        """
        Helper para plantillas HTML: {{ theme_asset('assets/logo.png') }}
        Si el archivo no existe en el tema activo, hace fallback al tema padre o default.
        """
        clean_path = relative_path.lstrip("/")
        candidates = [self.active_theme_slug]

        theme_info = self._registry.get(self.active_theme_slug)
        if theme_info and theme_info.parent:
            candidates.append(theme_info.parent)
        if "default" not in candidates:
            candidates.append("default")

        for slug in candidates:
            if (self.themes_dir / slug / clean_path).is_file():
                return f"/themes/{slug}/{clean_path}"

        return f"/themes/{self.active_theme_slug}/{clean_path}"


    def render_marquee_styles(self) -> str:
        return """<style>
@media (min-width: 768px) {
  .pycms-slide-marquee {
    --pycms-slide-range: clamp(12px, 3vw, 48px);
    max-width: 100%;
    animation: pycmsMarqueeX 9s ease-in-out infinite;
    will-change: transform;
  }
  @keyframes pycmsMarqueeX {
    0%, 100% { transform: translateX(calc(var(--pycms-slide-range) * 0.65)); }
    50% { transform: translateX(calc(var(--pycms-slide-range) * -0.65)); }
  }
}
@media (max-width: 767.98px) {
  .pycms-slide-marquee {
    animation: none !important;
    transform: none !important;
  }
}
    /* pycms-hf-global-v2 */
    [data-pycms-global="header"],
    [data-pycms-global="footer"],
    [data-pycms-hf-header],
    [data-pycms-hf-footer] {{
        width: 100% !important;
        max-width: none !important;
        margin-top: 0 !important;
        margin-bottom: 0 !important;
    }}
    body:has([data-pycms-global="header"]) .pycms-single-shell,
    body:has([data-pycms-hf-header]) .pycms-single-shell {{
        min-height: 100vh;
        display: flex;
        flex-direction: column;
    }}
    body:has([data-pycms-global="header"]) .pycms-single-shell > article,
    body:has([data-pycms-hf-header]) .pycms-single-shell > article {{
        flex: 1 0 auto;
        width: 100%;
    }}
</style>
<script id="pycms-hf-layout-relocator">
(function () {{
    function relocateHF() {{
        const main = document.querySelector("main.pycms-single-shell");
        if (!main) return;
        const header = main.querySelector('[data-pycms-global="header"], [data-pycms-hf-header]');
        const footer = main.querySelector('[data-pycms-global="footer"], [data-pycms-hf-footer]');
        if (header && header.parentElement !== document.body) {{
            document.body.insertBefore(header, main);
        }}
        if (footer && footer.parentElement !== document.body) {{
            main.insertAdjacentElement("afterend", footer);
        }}
    }}
    if (document.readyState === "loading") {{
        document.addEventListener("DOMContentLoaded", relocateHF);
    }} else {{
        relocateHF();
    }}
}})();
</script>"""

    def render_theme_styles(self) -> str:
        """Genera variables CSS del tema activo, fuentes personalizadas y hojas de estilo para wp_head."""
        theme = self._registry.get(self.active_theme_slug)
        t = self.get_active_theme_tokens()

        tags: list[str] = [
            f"""<style id="pycms-frontend-theme-tokens">
    :root {{
        --pycms-bg-page: {t["bg_page"]};
        --pycms-bg-surface: {t["bg_surface"]};
        --pycms-text-main: {t["text_main"]};
        --pycms-text-muted: {t["text_muted"]};
        --pycms-accent: {t["accent"]};
        --pycms-accent-hover: {t["accent_hover"]};
        --pycms-border: {t["border"]};
        --pycms-border-strong: {t["border_strong"]};
        --pycms-radius: {t["radius"]};
        --pycms-font-family: {t["font_family"]};
    }}
    /* pycms-capsule-float-fix */
    /* En entradas de blog (single.html), reservamos espacio para que la cápsula no tape el título */
    body:has([data-pycms-menu="capsule"]) main.pycms-single-shell {{
        padding-top: 5.5rem;
    }}
    /* En páginas (page.html), el menú flota directamente sobre el hero sin franja blanca */
    body:has([data-pycms-menu="capsule"]) main:not(.pycms-single-shell) {{
        padding-top: 0 !important;
    }}
    [data-pycms-menu="capsule"] {{
        background: transparent !important;
    }}
</style>""",
            '<link rel="stylesheet" href="/fonts/custom.css">',
        ]

        if theme:
            # 1. CSS Externos (CDNs, Google Fonts, etc.)
            for url in theme.external_css:
                tags.append(f'<link rel="stylesheet" href="{url}">')

            # 2. CSS Internos del tema activo
            for css_file in theme.internal_css:
                url = self.get_asset_url(css_file)
                tags.append(f'<link rel="stylesheet" href="{url}">')

        return "\n    ".join(tags)

    def resolve_template(self, post_type: str, custom_template: str | None = None) -> str:
        """
        Jerarquía de plantillas estilo WordPress:
        1. Plantilla personalizada asignada al post (si existe)
        2. page.html / single-{post_type}.html / single.html
        3. index.html (respaldo final)
        """
        candidates: list[str] = []
        if custom_template:
            candidates.append(custom_template)

        match post_type:
            case "page":
                candidates.extend(["page.html", "index.html"])
            case "post":
                candidates.extend(["single.html", "index.html"])
            case custom_type:
                candidates.extend([f"single-{custom_type}.html", "single.html", "index.html"])

        # Jinja2 busca cada candidato respetando la cascada: tema activo -> padre -> default
        for tpl in candidates:
            try:
                self.env.get_template(tpl)
                return tpl
            except Exception:
                continue

        return "index.html"

    def list_themes(self) -> list[ThemeInfo]:
        self.discover_themes()
        return list(self._registry.values())

    def get_theme_tokens(self, theme_slug: str | None = None) -> dict[str, str]:
        """Resuelve los tokens del tema combinando: default -> padre -> tema activo."""
        if not self._registry:
            self.discover_themes()

        slug = theme_slug or self.active_theme_slug or "default"
        merged = dict(DEFAULT_THEME_TOKENS)

        # 1. Tokens del tema default
        default_theme = self._registry.get("default")
        if default_theme:
            merged.update(default_theme.tokens)

        # 2. Tokens del tema padre (si aplica)
        active_theme = self._registry.get(slug)
        if active_theme and active_theme.parent:
            parent_theme = self._registry.get(active_theme.parent)
            if parent_theme:
                merged.update(parent_theme.tokens)

        # 3. Tokens propios del tema activo
        if active_theme:
            merged.update(active_theme.tokens)

        merged["slug"] = slug
        return merged

    def get_active_theme_tokens(self) -> dict[str, str]:
        return self.get_theme_tokens(self.active_theme_slug)

    def render_admin_theme_vars(self) -> str:
        """Genera el bloque <style> :root con variables --admin-* para el panel /admin."""
        t = self.get_active_theme_tokens()
        return f"""<style id="pycms-admin-theme-tokens">
    :root {{
      --admin-bg-page: {t["bg_page"]};
      --admin-bg-surface: {t["bg_surface"]};
      --admin-text-main: {t["text_main"]};
      --admin-text-muted: {t["text_muted"]};
      --admin-accent: {t["accent"]};
      --admin-accent-hover: {t["accent_hover"]};
      --admin-border: {t["border"]};
      --admin-border-strong: {t["border_strong"]};
      --admin-radius: {t["radius"]};
      --admin-font: {t["font_family"]};
      --wp-sidebar-bg: {t["admin_sidebar_bg"]};
      --wp-topbar-bg: {t["admin_topbar_bg"]};
      --wp-text-light: {t["admin_text_light"]};
      --wp-hover: {t["admin_hover"]};
    }}
    </style>"""


# Instancia global
theme_manager = ThemeManager(THEMES_DIR)
