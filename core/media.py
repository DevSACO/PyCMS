# core/media.py
import os
import re
import uuid
from datetime import UTC, datetime
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.templating import Jinja2Templates

from core.hooks import hooks
from core.plugins import plugin_manager
from core.i18n import _, translator
from core.logger import get_logger
from core.security import get_current_admin
from core.themes import theme_manager

logger = get_logger("Media")

BASE_DIR = Path(__file__).resolve().parent.parent
UPLOADS_DIR = BASE_DIR / "content" / "uploads"
UPLOADS_DIR.mkdir(parents=True, exist_ok=True)

IMAGE_EXTS = {".jpg", ".jpeg", ".apng", ".png", ".webp", ".gif", ".avif", ".ico", ".svg"}
VIDEO_EXTS = {".mp4", ".mkv", ".webm", ".mov"}
FONT_EXTS = {".woff2", ".woff", ".ttf", ".otf"}
ALLOWED_EXTS = IMAGE_EXTS | VIDEO_EXTS | FONT_EXTS
MAX_UPLOAD_BYTES = int(os.getenv("MAX_UPLOAD_MB", "1024")) * 1024 * 1024

media_router = APIRouter(
    prefix="/admin/media",
    tags=["media"],
    dependencies=[Depends(get_current_admin)],
)

from core.admin import static_url

media_templates = Jinja2Templates(directory="core/admin/templates")


media_templates.env.globals["static_url"] = static_url
def get_admin_theme_tokens() -> dict[str, str]:
    return theme_manager.get_active_theme_tokens()

media_templates.env.globals["admin_tokens"] = get_admin_theme_tokens
media_templates.env.globals["admin_theme_vars"] = theme_manager.render_admin_theme_vars
media_templates.env.globals["_"] = _
media_templates.env.globals["get_lang"] = translator.get_lang
media_templates.env.globals["available_langs"] = lambda: translator.available_languages
media_templates.env.globals["hooks"] = hooks
media_templates.env.globals["is_plugin_active"] = plugin_manager.is_active



def _detect_media_type(ext: str) -> str:
    if ext in VIDEO_EXTS:
        return "video"
    if ext in FONT_EXTS:
        return "font"
    return "image"


def _list_media_files() -> list[dict]:
    """Escanea content/uploads y devuelve metadatos ordenados del más reciente al más antiguo."""
    items = []
    if not UPLOADS_DIR.exists():
        return items

    for path in UPLOADS_DIR.iterdir():
        if not path.is_file():
            continue
        ext = path.suffix.lower()
        if ext not in ALLOWED_EXTS:
            continue

        stat = path.stat()
        items.append(
            {
                "filename": path.name,
                "url": f"/uploads/{path.name}",
                "media_type": _detect_media_type(ext),
                "size_kb": round(stat.st_size / 1024, 1),
                "mtime": stat.st_mtime,
                "uploaded_at": datetime.fromtimestamp(stat.st_mtime, tz=UTC).strftime("%Y-%m-%d %H:%M"),
            }
        )

    items.sort(key=lambda x: x["mtime"], reverse=True)
    return items


@media_router.get("", response_class=HTMLResponse)
async def media_gallery_page(request: Request) -> HTMLResponse:
    """Vista principal de la Biblioteca Multimedia en el panel."""
    return media_templates.TemplateResponse(
        request=request,
        name="media.html",
        context={"items": _list_media_files(), "max_mb": MAX_UPLOAD_BYTES // (1024 * 1024)},
    )


@media_router.get("/api", response_class=JSONResponse)
async def media_list_api(media_type: str | None = None) -> JSONResponse:
    """Endpoint JSON consumido por el modal de Alpine.js en el Page Builder."""
    items = _list_media_files()
    if media_type in {"image", "video", "font"}:
        items = [i for i in items if i["media_type"] == media_type]
    return JSONResponse(content={"items": items})


@media_router.post("/upload", response_class=JSONResponse)
async def upload_media(file: UploadFile = File(...)) -> JSONResponse:
    """Sube una imagen o video a content/uploads/ de forma segura."""
    original_name = Path(file.filename or "file").name
    ext = Path(original_name).suffix.lower()

    if ext not in ALLOWED_EXTS:
        raise HTTPException(status_code=400, detail=_("media_err_type"))

    # Nombre seguro: prefijo único + nombre limpio
    stem = re.sub(r"[^a-zA-Z0-9_-]+", "-", Path(original_name).stem).strip("-")[:40] or "media"
    unique_name = f"{uuid.uuid4().hex[:8]}_{stem}{ext}"
    dest = UPLOADS_DIR / unique_name

    total_bytes = 0
    try:
        with dest.open("wb") as buffer:
            while chunk := await file.read(1024 * 1024):  # 1 MB por bloque
                total_bytes += len(chunk)
                if total_bytes > MAX_UPLOAD_BYTES:
                    buffer.close()
                    dest.unlink(missing_ok=True)
                    raise HTTPException(status_code=413, detail=_("media_err_size"))
                buffer.write(chunk)
    finally:
        await file.close()

    m_type = _detect_media_type(ext)
    logger.info(f"Archivo multimedia subido: {unique_name} ({round(total_bytes / 1024, 1)} KB)")

    return JSONResponse(
        status_code=201,
        content={
            "filename": unique_name,
            "url": f"/uploads/{unique_name}",
            "media_type": m_type,
            "size_kb": round(total_bytes / 1024, 1),
        },
    )


@media_router.delete("/{filename}", response_class=JSONResponse)
async def delete_media(filename: str) -> JSONResponse:
    """Elimina un archivo multimedia verificando que pertenezca a content/uploads/."""
    safe_name = Path(filename).name
    target = (UPLOADS_DIR / safe_name).resolve()

    if target.parent != UPLOADS_DIR.resolve() or not target.is_file():
        raise HTTPException(status_code=404, detail=_("media_err_not_found"))

    target.unlink()
    logger.info(f"Archivo multimedia eliminado: {safe_name}")
    return JSONResponse(content={"deleted": safe_name})
