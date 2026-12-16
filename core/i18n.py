# core/i18n.py
import json
import os
from contextvars import ContextVar
from pathlib import Path
from typing import Any
from core.logger import get_logger

logger = get_logger("i18n")

BASE_DIR = Path(__file__).resolve().parent.parent
LOCALES_DIR = BASE_DIR / "locales"

# Idioma por defecto del servidor (controla los logs de arranque y el fallback)
DEFAULT_LANG = os.getenv("PYCMS_LANG", "es").lower()

# Variable de contexto aislada por petición asíncrona
current_lang: ContextVar[str] = ContextVar("current_lang", default=DEFAULT_LANG)


class Translator:
    """Gestor de Internacionalización (i18n) inmutable y asíncrono para PyCMS."""

    def __init__(self, default_lang: str = DEFAULT_LANG) -> None:
        self.default_lang = default_lang
        self.translations: frozendict[str, frozendict[str, str]] = frozendict()
        self.load_all_translations()

    def load_all_translations(self) -> None:
        """Carga todos los JSON de locales/ en estructuras inmutables (frozendict)."""
        if not LOCALES_DIR.exists():
            LOCALES_DIR.mkdir(parents=True, exist_ok=True)
            return

        raw_loaded: dict[str, dict[str, str]] = {}
        for lang_file in sorted(LOCALES_DIR.glob("*.json")):
            lang_code = lang_file.stem.lower()
            try:
                data = json.loads(lang_file.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    raw_loaded.setdefault(lang_code, {}).update(data)
            except json.JSONDecodeError as e:
                logger.error(f"Error al leer {lang_file.name}: {e}")

        # Cargar también traducciones incluidas en content/plugins/*/locales/*.json
        plugins_dir = BASE_DIR / "content" / "plugins"
        if plugins_dir.is_dir():
            for plugin_locale_file in sorted(plugins_dir.glob("*/locales/*.json")):
                lang_code = plugin_locale_file.stem.lower()
                try:
                    pdata = json.loads(plugin_locale_file.read_text(encoding="utf-8"))
                    if isinstance(pdata, dict):
                        raw_loaded.setdefault(lang_code, {}).update(pdata)
                except json.JSONDecodeError as e:
                    logger.error(f"Error al leer {plugin_locale_file}: {e}")

        self.translations = frozendict(
            {code: frozendict(entries) for code, entries in raw_loaded.items()}
        )

    def register_translations(self, lang_code: str, entries: dict[str, str]) -> None:
        """Registra o actualiza claves de traducción reconstruyendo el frozendict inmutable."""
        code = lang_code.lower()
        merged_langs = {k: dict(v) for k, v in self.translations.items()}
        merged_langs.setdefault(code, {}).update(entries)
        self.translations = frozendict(
            {k: frozendict(v) for k, v in merged_langs.items()}
        )

    @property
    def available_languages(self) -> tuple[str, ...]:
        return tuple(self.translations.keys()) or (self.default_lang,)

    def get_lang(self) -> str:
        return current_lang.get()

    def get_lang_name(self, code: str) -> str:
        """Devuelve el nombre legible del idioma definido en '_lang_name' o el código en mayúsculas."""
        lang_dict = self.translations.get(code.lower(), {})
        name = lang_dict.get("_lang_name")
        return f"{name} ({code.upper()})" if name else code.upper()

    def t(self, key: str, **kwargs: Any) -> str:
        """Traduce una clave con fallback al idioma por defecto si falta en el idioma activo."""
        lang = current_lang.get()
        lang_dict = self.translations.get(lang, frozendict())
        default_dict = self.translations.get(self.default_lang, frozendict())

        # Fallback por clave individual: idioma activo -> idioma por defecto -> clave
        text = lang_dict.get(key) or default_dict.get(key) or key

        if kwargs:
            try:
                return text.format(**kwargs)
            except (KeyError, ValueError):
                return text
        return text


translator = Translator()
_ = translator.t
