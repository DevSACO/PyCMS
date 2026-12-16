# core/plugins.py
import ast
import importlib.util
import io
import json
import re
import shutil
import sys
import tarfile
import tempfile
import traceback
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from types import ModuleType
from typing import Any

from fastapi import FastAPI

from core.db import AsyncSessionLocal
from core.hooks import hooks
from core.i18n import _
from core.logger import get_logger
from core.models import Option

logger = get_logger("Plugins")

if "pycms" not in sys.modules:
    sys.modules["pycms"] = ModuleType("pycms")
    sys.modules["pycms"].__path__ = []

if "pycms.plugins" not in sys.modules:
    sys.modules["pycms.plugins"] = ModuleType("pycms.plugins")
    sys.modules["pycms.plugins"].__path__ = []

BASE_DIR = Path(__file__).resolve().parent.parent
PLUGINS_DIR = BASE_DIR / "content" / "plugins"
OPT_ACTIVE_PLUGINS = "active_plugins"

SUPPORTED_ARCHIVE_SUFFIXES: tuple[str, ...] = (
    ".zip",
    ".tar",
    ".tar.gz",
    ".tgz",
    ".tar.xz",
    ".txz",
    ".tar.bz2",
    ".tbz2",
    ".tar.zst",
    ".tzst",
)


@dataclass(slots=True, kw_only=True)
class PluginInfo:
    name: str
    folder_path: Path
    module: ModuleType | None = None
    is_active: bool = False
    metadata: dict[str, Any] = field(default_factory=dict)
    load_error: str | None = None


class PluginManager:
    """Gestor centralizado de plugins con validación estática, aislamiento de fallos y persistencia en BD."""

    def __init__(self, plugins_dir: Path) -> None:
        self.plugins_dir = plugins_dir
        self._registry: dict[str, PluginInfo] = {}
        self._app: FastAPI | None = None
        if not self.plugins_dir.exists():
            self.plugins_dir.mkdir(parents=True, exist_ok=True)

    def bind_app(self, app: FastAPI) -> None:
        """Vincula la instancia principal de FastAPI para registrar rutas al vuelo."""
        self._app = app

    @staticmethod
    def _format_exception(exc: BaseException, folder_path: Path) -> str:
        """Genera un resumen claro del error y su archivo/línea dentro del plugin."""
        if isinstance(exc, SyntaxError):
            fname = Path(exc.filename).name if exc.filename else "main.py"
            line_info = f" ({fname}:{exc.lineno})" if exc.lineno else f" ({fname})"
            msg = exc.msg or str(exc)
            return f"SyntaxError: {msg}{line_info}"

        tb_entries = traceback.extract_tb(exc.__traceback__) if exc.__traceback__ else []
        location = ""
        resolved_folder = folder_path.resolve()
        for frame in reversed(tb_entries):
            try:
                frame_path = Path(frame.filename).resolve()
                rel = frame_path.relative_to(resolved_folder)
                location = f" ({rel.as_posix()}:{frame.lineno})"
                break
            except Exception:
                continue
        if not location and tb_entries:
            last = tb_entries[-1]
            location = f" ({Path(last.filename).name}:{last.lineno})"

        detail = str(exc).strip()
        if detail:
            return f"{type(exc).__name__}: {detail}{location}"
        return f"{type(exc).__name__}{location}"

    @staticmethod
    def validate_plugin_folder(folder_path: Path) -> tuple[bool, str]:
        """
        Verifica antes de cargar/instalar que el plugin tenga main.py y que
        ningún archivo .py contenga errores de sintaxis o codificación.
        """
        main_file = folder_path / "main.py"
        if not main_file.is_file():
            return False, "Falta el archivo obligatorio 'main.py' en la raíz del plugin."

        for py_file in sorted(folder_path.rglob("*.py")):
            if "__pycache__" in py_file.parts:
                continue
            rel_name = py_file.relative_to(folder_path).as_posix()
            try:
                source = py_file.read_text(encoding="utf-8")
            except UnicodeDecodeError as exc:
                return False, f"Codificación UTF-8 inválida en '{rel_name}': {exc}"
            except OSError as exc:
                return False, f"No se pudo leer '{rel_name}': {exc}"

            try:
                ast.parse(source, filename=rel_name)
            except SyntaxError as exc:
                line_part = f"línea {exc.lineno}" if exc.lineno else "línea desconocida"
                col_part = f", columna {exc.offset}" if exc.offset else ""
                return (
                    False,
                    f"Error de sintaxis en '{rel_name}' ({line_part}{col_part}): {exc.msg}",
                )

        return True, ""

    def _purge_plugin_modules(self, plugin_name: str) -> None:
        prefix = f"pycms.plugins.{plugin_name}"
        for mod_name in list(sys.modules.keys()):
            if mod_name == prefix or mod_name.startswith(prefix + "."):
                sys.modules.pop(mod_name, None)

    def _load_plugin_module(self, plugin_name: str) -> ModuleType | None:
        plugin_info = self._registry.get(plugin_name)
        if not plugin_info:
            return None

        valid, err_msg = self.validate_plugin_folder(plugin_info.folder_path)
        if not valid:
            plugin_info.load_error = err_msg
            plugin_info.module = None
            logger.error(f"Plugin '{plugin_name}' rechazado en validación: {err_msg}")
            return None

        main_path = plugin_info.folder_path / "main.py"
        mod_name = f"pycms.plugins.{plugin_name}"
        self._purge_plugin_modules(plugin_name)

        try:
            spec = importlib.util.spec_from_file_location(
                mod_name,
                main_path,
                submodule_search_locations=[str(plugin_info.folder_path)],
            )
            if spec is None or spec.loader is None:
                raise ImportError(f"No se pudo crear el cargador de módulo para '{main_path.name}'.")

            module = importlib.util.module_from_spec(spec)
            sys.modules[mod_name] = module
            spec.loader.exec_module(module)
            plugin_info.load_error = None
            return module
        except BaseException as exc:
            if isinstance(exc, (KeyboardInterrupt, SystemExit)):
                raise
            self._purge_plugin_modules(plugin_name)
            formatted = self._format_exception(exc, plugin_info.folder_path)
            plugin_info.load_error = formatted
            plugin_info.module = None
            logger.error(f"Error al importar plugin '{plugin_name}': {formatted}", exc_info=True)
            return None

    def _register_plugin_routes(self, plugin_info: PluginInfo) -> None:
        """Registra rutas de un plugin activo antes de /{slug:path}."""
        if self._app is None or plugin_info.module is None:
            return
        reg_fn = getattr(plugin_info.module, "register", None)
        if callable(reg_fn):
            reg_fn(self._app)
        hooks.do_action("admin_register_routes", self._app)

        # Garantizar que /{slug:path} sea siempre la última ruta evaluada
        routes = self._app.router.routes
        catch_all = [r for r in routes if getattr(r, "path", "") == "/{slug:path}"]
        if catch_all:
            for r in catch_all:
                routes.remove(r)
                routes.append(r)

    def discover_plugins(self) -> None:
        """Escanea content/plugins/ y valida estructura básica sin comprometer el arranque."""
        previous_count = len(self._registry)
        found_names: set[str] = set()

        for plugin_path in sorted(self.plugins_dir.iterdir()):
            if not plugin_path.is_dir() or plugin_path.name.startswith("."):
                continue
            plugin_name = plugin_path.name
            if not re.fullmatch(r"[A-Za-z0-9_-]+", plugin_name):
                logger.warning(f"Nombre de plugin ignorado por seguridad: {plugin_name}")
                continue

            found_names.add(plugin_name)
            info = self._registry.get(plugin_name)
            if info is None:
                info = PluginInfo(name=plugin_name, folder_path=plugin_path)
                self._registry[plugin_name] = info

            if not info.is_active and info.module is None:
                valid, err_msg = self.validate_plugin_folder(plugin_path)
                info.load_error = None if valid else err_msg

        # Limpiar del registro carpetas eliminadas físicamente
        for stale_name in list(self._registry.keys()):
            if stale_name not in found_names:
                self._purge_plugin_modules(stale_name)
                self._registry.pop(stale_name, None)

        if len(self._registry) != previous_count:
            logger.info(_("plugins_discovered", count=len(self._registry)))

    def activate_plugin(self, plugin_name: str) -> bool:
        """Carga y activa un plugin de forma aislada; cualquier error queda en cuarentena."""
        plugin_info = self._registry.get(plugin_name)
        if not plugin_info:
            return False
        if plugin_info.is_active:
            return True

        module = plugin_info.module or self._load_plugin_module(plugin_name)
        if module is None:
            plugin_info.is_active = False
            return False

        try:
            raw_meta = getattr(module, "__plugin_meta__", {})
            plugin_info.metadata = raw_meta if isinstance(raw_meta, dict) else {}
            on_activate = getattr(module, "on_activate", None)
            if callable(on_activate):
                on_activate()
            self._register_plugin_routes(plugin_info)
        except BaseException as exc:
            if isinstance(exc, (KeyboardInterrupt, SystemExit)):
                raise
            # Revertir parcialmente si falló durante on_activate o register
            on_deactivate = getattr(module, "on_deactivate", None)
            if callable(on_deactivate):
                try:
                    on_deactivate()
                except Exception:
                    pass
            self._purge_plugin_modules(plugin_name)
            plugin_info.module = None
            plugin_info.is_active = False
            formatted = self._format_exception(exc, plugin_info.folder_path)
            plugin_info.load_error = formatted
            logger.error(f"Error al inicializar plugin '{plugin_name}': {formatted}", exc_info=True)
            return False

        plugin_info.module = module
        plugin_info.is_active = True
        plugin_info.load_error = None
        logger.info(_("plugin_loaded", name=plugin_name))
        return True

    def deactivate_plugin(self, plugin_name: str) -> bool:
        """Desactiva un plugin en memoria y ejecuta on_deactivate() de forma segura."""
        plugin_info = self._registry.get(plugin_name)
        if not plugin_info:
            return False
        if not plugin_info.is_active:
            return True

        if plugin_info.module:
            on_deactivate = getattr(plugin_info.module, "on_deactivate", None)
            if callable(on_deactivate):
                try:
                    on_deactivate()
                except Exception as exc:
                    logger.error(f"Error al desactivar plugin '{plugin_name}': {exc}", exc_info=True)

        plugin_info.is_active = False
        logger.info(f"Plugin desactivado: {plugin_name}")
        return True

    def is_active(self, plugin_name: str) -> bool:
        info = self._registry.get(plugin_name)
        return bool(info and info.is_active)

    def get_plugin_error(self, plugin_name: str) -> str | None:
        info = self._registry.get(plugin_name)
        return info.load_error if info else None

    def list_plugins(self) -> list[PluginInfo]:
        self.discover_plugins()
        return list(self._registry.values())

    def activate_all(self) -> None:
        """Carga inicial en el arranque antes de sincronizar con PostgreSQL."""
        self.discover_plugins()
        for plugin_name in list(self._registry.keys()):
            self.activate_plugin(plugin_name)

    async def _save_active_list_to_db(self) -> None:
        active_names = sorted(
            name for name, info in self._registry.items() if info.is_active
        )
        payload = json.dumps(active_names, ensure_ascii=False)
        async with AsyncSessionLocal() as session:
            opt = await session.get(Option, OPT_ACTIVE_PLUGINS)
            if opt:
                opt.value = payload
            else:
                session.add(Option(key=OPT_ACTIVE_PLUGINS, value=payload))
            await session.commit()

    async def sync_state_from_db(self) -> None:
        """Sincroniza el estado activo/inactivo de los plugins desde PostgreSQL."""
        self.discover_plugins()
        async with AsyncSessionLocal() as session:
            opt = await session.get(Option, OPT_ACTIVE_PLUGINS)
            if opt is None:
                await self._save_active_list_to_db()
                return
            try:
                saved_active = set(json.loads(opt.value or "[]"))
            except Exception:
                saved_active = set()

        for plugin_name, info in list(self._registry.items()):
            if plugin_name in saved_active:
                if not info.is_active:
                    self.activate_plugin(plugin_name)
            else:
                if info.is_active:
                    self.deactivate_plugin(plugin_name)

    async def set_plugin_state(self, plugin_name: str, enable: bool) -> bool:
        """Activa o desactiva un plugin y guarda el estado en PostgreSQL."""
        self.discover_plugins()
        if plugin_name not in self._registry:
            return False

        ok = self.activate_plugin(plugin_name) if enable else self.deactivate_plugin(plugin_name)
        await self._save_active_list_to_db()
        return ok

    async def delete_plugin(self, plugin_name: str) -> tuple[bool, str]:
        """Desactiva y elimina físicamente un plugin de content/plugins/."""
        if not re.fullmatch(r"[A-Za-z0-9_-]+", plugin_name):
            return False, "Nombre de plugin no válido."

        self.discover_plugins()
        info = self._registry.get(plugin_name)
        if not info:
            return False, "El plugin no existe."

        if info.is_active:
            self.deactivate_plugin(plugin_name)

        target_dir = info.folder_path.resolve()
        if target_dir.parent != self.plugins_dir.resolve():
            return False, "Ruta fuera del directorio de plugins."

        shutil.rmtree(target_dir, ignore_errors=True)
        self._purge_plugin_modules(plugin_name)
        self._registry.pop(plugin_name, None)
        await self._save_active_list_to_db()
        logger.info(f"Plugin eliminado: {plugin_name}")
        return True, f"Plugin '{plugin_name}' eliminado correctamente."

    @staticmethod
    def _is_within_directory(base: Path, target: Path) -> bool:
        try:
            target.resolve().relative_to(base.resolve())
            return True
        except ValueError:
            return False

    def install_plugin_archive(self, filename: str, raw_bytes: bytes) -> tuple[bool, str]:
        """
        Extrae y valida sintácticamente un paquete .zip o .tar.* antes de instalarlo
        en content/plugins/. Si el código está incompleto o tiene errores, se rechaza
        sin afectar el sistema.
        """
        lower_name = filename.lower().strip()
        if not any(lower_name.endswith(ext) for ext in SUPPORTED_ARCHIVE_SUFFIXES):
            return False, (
                "Formato no soportado. Usa .zip, .tar, .tar.gz, .tgz, "
                ".tar.xz, .txz, .tar.bz2 o .tar.zst."
            )

        with tempfile.TemporaryDirectory(prefix="pycms_plugin_") as tmp_dir_str:
            tmp_dir = Path(tmp_dir_str)
            extract_dir = tmp_dir / "extracted"
            extract_dir.mkdir(parents=True, exist_ok=True)

            try:
                if lower_name.endswith(".zip"):
                    with zipfile.ZipFile(io.BytesIO(raw_bytes)) as zf:
                        for member in zf.infolist():
                            member_path = extract_dir / member.filename
                            if not self._is_within_directory(extract_dir, member_path):
                                return False, "Archivo ZIP rechazado por ruta insegura (Path Traversal)."
                        zf.extractall(extract_dir)
                else:
                    with tarfile.open(fileobj=io.BytesIO(raw_bytes), mode="r:*") as tf:
                        safe_members: list[tarfile.TarInfo] = []
                        for member in tf.getmembers():
                            if member.issym() or member.islnk() or member.isdev():
                                return False, "Archivo TAR rechazado: enlaces simbólicos o dispositivos no permitidos."
                            member_path = extract_dir / member.name
                            if not self._is_within_directory(extract_dir, member_path):
                                return False, "Archivo TAR rechazado por ruta insegura (Path Traversal)."
                            safe_members.append(member)
                        tf.extractall(extract_dir, members=safe_members, filter="data")
            except (zipfile.BadZipFile, tarfile.TarError, EOFError, OSError) as exc:
                return False, f"No se pudo descomprimir el paquete: {exc}"

            entries = [
                p for p in extract_dir.iterdir()
                if p.name not in {"__MACOSX", ".DS_Store", "Thumbs.db"}
            ]
            if not entries:
                return False, "El archivo comprimido está vacío."

            if (extract_dir / "main.py").is_file():
                base_stem = re.sub(
                    r"\.(zip|tar(\.(gz|xz|bz2|zst))?|tgz|txz|tbz2|tzst)$",
                    "",
                    Path(filename).name,
                    flags=re.IGNORECASE,
                )
                plugin_slug = re.sub(r"[^A-Za-z0-9_-]+", "_", base_stem).strip("_-").lower()
                source_folder = extract_dir
            elif len(entries) == 1 and entries[0].is_dir() and (entries[0] / "main.py").is_file():
                source_folder = entries[0]
                plugin_slug = re.sub(r"[^A-Za-z0-9_-]+", "_", source_folder.name).strip("_-")
            else:
                return False, (
                    "Estructura inválida: el paquete debe contener una carpeta con 'main.py' "
                    "en su interior (o 'main.py' en la raíz)."
                )

            if not plugin_slug or not re.fullmatch(r"[A-Za-z0-9_-]+", plugin_slug):
                return False, "Nombre de carpeta de plugin inválido (usa letras, números, '-' o '_')."

            # Sanitización previa: verificar sintaxis de todos los .py antes de instalar
            valid, validation_error = self.validate_plugin_folder(source_folder)
            if not valid:
                logger.warning(f"Paquete de plugin '{plugin_slug}' rechazado antes de instalar: {validation_error}")
                return False, f"Plugin rechazado por error en el código: {validation_error}"

            dest_dir = self.plugins_dir / plugin_slug
            was_active = self.is_active(plugin_slug)
            if was_active:
                self.deactivate_plugin(plugin_slug)

            if dest_dir.exists():
                shutil.rmtree(dest_dir)

            shutil.copytree(source_folder, dest_dir)
            self._purge_plugin_modules(plugin_slug)
            self._registry.pop(plugin_slug, None)
            self.discover_plugins()

            if was_active:
                if not self.activate_plugin(plugin_slug):
                    err = self.get_plugin_error(plugin_slug) or "Error desconocido al reactivar."
                    return False, f"Plugin '{plugin_slug}' actualizado, pero falló al reactivarse: {err}"

            logger.info(f"Plugin instalado desde archivo: {plugin_slug} ({filename})")
            return True, f"Plugin '{plugin_slug}' instalado correctamente. Puedes activarlo abajo."


plugin_manager = PluginManager(PLUGINS_DIR)
