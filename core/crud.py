# core/crud.py
import json
import asyncio
from datetime import datetime
from typing import Any
from sqlalchemy import select
from sqlalchemy.orm.attributes import flag_modified
from core.db import AsyncSessionLocal
from core.models import Post
from core.cache import CacheManager, redis_client

from html.parser import HTMLParser
import re

_BLOCKED_RAW_TAGS = frozenset({
    "script", "iframe", "object", "embed", "form", "input",
    "button", "meta", "link", "base", "style"
})
_URI_ATTRS = frozenset({"href", "src", "xlink:href", "action", "formaction"})
_DANGEROUS_URI_RE = re.compile(r"^(?:javascript|vbscript|data\s*:\s*text/html)\s*:", re.IGNORECASE)


class _SafePostHtmlSanitizer(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=False)
        self.out: list[str] = []
        self._skip_depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        t = tag.lower()
        if t in _BLOCKED_RAW_TAGS:
            self._skip_depth += 1
            return
        if self._skip_depth > 0:
            return
        clean_attrs: list[str] = []
        for k, v in attrs:
            kl = k.lower()
            if kl.startswith("on") or kl == "srcdoc":
                continue
            if v is not None and kl in _URI_ATTRS and _DANGEROUS_URI_RE.match(v.strip()):
                continue
            if v is None:
                clean_attrs.append(k)
            else:
                escaped_v = v.replace('"', "&quot;")
                clean_attrs.append(f'{k}="{escaped_v}"')
        attr_str = (" " + " ".join(clean_attrs)) if clean_attrs else ""
        self.out.append(f"<{tag}{attr_str}>")

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t in _BLOCKED_RAW_TAGS:
            if self._skip_depth > 0:
                self._skip_depth -= 1
            return
        if self._skip_depth == 0:
            self.out.append(f"</{tag}>")

    def handle_data(self, data: str) -> None:
        if self._skip_depth == 0:
            self.out.append(data)

    def handle_entityref(self, name: str) -> None:
        if self._skip_depth == 0:
            self.out.append(f"&{name};")

    def handle_charref(self, name: str) -> None:
        if self._skip_depth == 0:
            self.out.append(f"&#{name};")


def sanitize_post_html(raw_html: str, post_type: str) -> str:
    """Sanitiza HTML de entradas (EditorJS) sin alterar secciones del Page Builder."""
    if post_type != "post" or not raw_html:
        return raw_html
    parser = _SafePostHtmlSanitizer()
    parser.feed(raw_html)
    parser.close()
    return "".join(parser.out)

# Alias de tipos modernos (Python 3.12+)
type PostData = dict[str, Any]

async def _serialize_post(post: Post) -> PostData:
    """
    Helper para convertir el modelo SQLAlchemy a diccionario seguro.
    Esencial para que Redis y Jinja2 manejen los datos sin errores de sesión (DetachedInstanceError).
    """
    p_dict = post.__dict__.copy()
    p_dict.pop('_sa_instance_state', None)  # Removemos metadatos internos de SQLAlchemy

    # Formateamos las fechas a texto ISO 8601
    for k, v in p_dict.items():
        if isinstance(v, datetime):
            p_dict[k] = v.isoformat()

    return p_dict

async def get_post_by_slug(slug: str) -> PostData | None:
    """Obtiene un post verificando primero en Redis, y si falla, en PostgreSQL."""
    cache_key = f"cms:post:{slug}"

    async def fetch_from_pg() -> PostData | None:
        async with AsyncSessionLocal() as session:
            stmt = select(Post).where(Post.slug == slug, Post.status == 'publish')
            result = await session.execute(stmt)
            post = result.scalar_one_or_none()

            # Devolvemos el diccionario serializado para que Redis pueda guardarlo en JSON
            if post:
                return await _serialize_post(post)
            return None

    # Delegamos al CacheManager (el cual asume que lo que recibe es serializable)
    return await CacheManager.get_or_fetch(
        key=cache_key,
        fetcher=fetch_from_pg,
        ttl_seconds=3600
    )

async def get_post_by_id(post_id: int) -> Post | None:
    """Obtiene un objeto Post puro de SQLAlchemy por su ID. (Usado internamente por el admin)"""
    async with AsyncSessionLocal() as session:
        return await session.get(Post, post_id)

async def get_all_posts() -> list[PostData]:
    """Obtiene todos los posts para el panel de administración (en tiempo real, sin caché)."""
    async with AsyncSessionLocal() as session:
        stmt = select(Post).order_by(Post.created_at.desc())
        result = await session.execute(stmt)
        posts = result.scalars().all()

        # Usamos list comprehension para serializar todo rápidamente
        return [await _serialize_post(p) for p in posts]

async def create_post(title: str, slug: str, content: str, post_type: str = "post", blocks_json: str = "{}") -> bool:
    async with AsyncSessionLocal() as session:
        try:
            blocks_data = json.loads(blocks_json) if blocks_json else {}
        except json.JSONDecodeError:
            blocks_data = {}

        new_post = Post(
            slug=slug, title=title, content=sanitize_post_html(content, post_type), post_type=post_type, status="publish",
            meta={"autor": "Admin", "version": "1.0", "blocks": blocks_data}
        )
        session.add(new_post)
        await session.commit()

    # 🚀 OPTIMIZACIÓN: Borramos las claves de caché de forma concurrente usando TaskGroup
    async with asyncio.TaskGroup() as tg:
        tg.create_task(redis_client.delete(f"cms:post:{slug}"))
        tg.create_task(redis_client.delete("cms:posts:recent:10"))

    return True

async def update_post(
    post_id: int,
    title: str,
    slug: str,
    content: str,
    post_type: str,
    blocks_json: str = "{}",
) -> bool:
    async with AsyncSessionLocal() as session:
        post = await session.get(Post, post_id)
        if not post:
            return False

        old_slug = post.slug
        post.title = title
        post.slug = slug
        post.content = sanitize_post_html(content, post_type)
        post.post_type = post_type

        try:
            parsed_blocks = json.loads(blocks_json) if blocks_json else {}
        except json.JSONDecodeError:
            parsed_blocks = {}

        new_meta = dict(post.meta) if isinstance(post.meta, dict) else {}
        new_meta["blocks"] = parsed_blocks
        post.meta = new_meta
        flag_modified(post, "meta")

        await session.commit()

    # Limpieza concurrente real en Redis con el prefijo correcto "cms:post:"
    keys_to_delete = {f"cms:post:{old_slug}", f"cms:post:{slug}", "cms:posts:recent:10"}
    async with asyncio.TaskGroup() as tg:
        for key in keys_to_delete:
            tg.create_task(redis_client.delete(key))

    return True

async def delete_post(post_id: int) -> bool:
    async with AsyncSessionLocal() as session:
        post = await session.get(Post, post_id)
        if not post:
            return False

        old_slug = post.slug
        await session.delete(post)
        await session.commit()

    async with asyncio.TaskGroup() as tg:
        tg.create_task(redis_client.delete(f"cms:post:{old_slug}"))
        tg.create_task(redis_client.delete("cms:posts:recent:10"))

    return True
