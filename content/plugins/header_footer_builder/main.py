# content/plugins/header_footer_builder/main.py
import html
import json
import re
import sys
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from core.admin import admin_templates as _ref_admin_templates
from core.admin import static_url
from core.db import AsyncSessionLocal
from core.hooks import hooks
from core.i18n import _, translator
from core.logger import get_logger
from core.models import Option
from core.security import get_current_admin
from core.themes import theme_manager

logger = get_logger("HeaderFooterBuilder")

__plugin_meta__ = {
    "name": "Header & Footer Builder",
    "version": "1.2.1",
    "author": "PyCMS",
    "description": "Diseñador visual global de encabezado y pie de página con herencia de temas y redes sociales SVG.",
    "settings_url": "/admin/header-footer",
}

OPT_HF_CONFIG = "plugin_header_footer_config"
_PLUGIN_ENABLED: bool = False
_CACHED_CONFIG: dict[str, Any] | None = None
_LOCALES_LOADED: bool = False

RTL_LANGS: set[str] = {"ar", "fa", "he", "ur"}

SOCIAL_NETWORKS_20: list[dict[str, str]] = [
    {"id": "youtube", "label": "YouTube", "placeholder": "https://youtube.com/@tu_canal"},
    {"id": "instagram", "label": "Instagram", "placeholder": "https://instagram.com/tu_usuario"},
    {"id": "facebook", "label": "Facebook", "placeholder": "https://facebook.com/tu_pagina"},
    {"id": "x", "label": "X (Twitter)", "placeholder": "https://x.com/tu_usuario"},
    {"id": "tiktok", "label": "TikTok", "placeholder": "https://tiktok.com/@tu_usuario"},
    {"id": "linkedin", "label": "LinkedIn", "placeholder": "https://linkedin.com/company/tu_empresa"},
    {"id": "whatsapp", "label": "WhatsApp", "placeholder": "https://wa.me/5215500000000"},
    {"id": "telegram", "label": "Telegram", "placeholder": "https://t.me/tu_canal"},
    {"id": "snapchat", "label": "Snapchat", "placeholder": "https://snapchat.com/add/tu_usuario"},
    {"id": "pinterest", "label": "Pinterest", "placeholder": "https://pinterest.com/tu_usuario"},
    {"id": "reddit", "label": "Reddit", "placeholder": "https://reddit.com/r/tu_comunidad"},
    {"id": "discord", "label": "Discord", "placeholder": "https://discord.gg/tu_invitacion"},
    {"id": "twitch", "label": "Twitch", "placeholder": "https://twitch.tv/tu_canal"},
    {"id": "github", "label": "GitHub", "placeholder": "https://github.com/tu_org"},
    {"id": "threads", "label": "Threads", "placeholder": "https://threads.net/@tu_usuario"},
    {"id": "bluesky", "label": "Bluesky", "placeholder": "https://bsky.app/profile/tu_usuario.bsky.social"},
    {"id": "mastodon", "label": "Mastodon", "placeholder": "https://mastodon.social/@tu_usuario"},
    {"id": "wechat", "label": "WeChat", "placeholder": "https://weixin.qq.com/"},
    {"id": "line", "label": "LINE", "placeholder": "https://line.me/ti/p/tu_id"},
    {"id": "behance", "label": "Behance", "placeholder": "https://behance.net/tu_portafolio"},
]

SOCIAL_SVG_PATHS: dict[str, str] = {
    "youtube": '<path d="M23.5 6.2a3 3 0 0 0-2.1-2.1C19.5 3.5 12 3.5 12 3.5s-7.5 0-9.4.6A3 3 0 0 0 .5 6.2 31.4 31.4 0 0 0 0 12a31.4 31.4 0 0 0 .5 5.8 3 3 0 0 0 2.1 2.1c1.9.6 9.4.6 9.4.6s7.5 0 9.4-.6a3 3 0 0 0 2.1-2.1A31.4 31.4 0 0 0 24 12a31.4 31.4 0 0 0-.5-5.8zM9.6 15.6V8.4l6.3 3.6-6.3 3.6z"/>',
    "instagram": '<path d="M12 2.2c3.2 0 3.6 0 4.9.1 1.2.1 1.8.2 2.2.4.6.2 1 .5 1.4.9.4.4.7.8.9 1.4.2.4.4 1.1.4 2.2.1 1.3.1 1.6.1 4.8s0 3.6-.1 4.9c-.1 1.2-.2 1.8-.4 2.2-.2.6-.5 1-.9 1.4-.4.4-.8.7-1.4.9-.4.2-1.1.4-2.2.4-1.3.1-1.6.1-4.9.1s-3.6 0-4.9-.1c-1.2-.1-1.8-.2-2.2-.4a3.9 3.9 0 0 1-1.4-.9c-.4-.4-.7-.8-.9-1.4-.2-.4-.4-1.1-.4-2.2-.1-1.3-.1-1.6-.1-4.9s0-3.6.1-4.9c.1-1.2.2-1.8.4-2.2.2-.6.5-1 .9-1.4.4-.4.8-.7 1.4-.9.4-.2 1.1-.4 2.2-.4 1.3-.1 1.6-.1 4.9-.1M12 0C8.7 0 8.3 0 7.1.1 5.8.1 4.9.3 4.1.6c-.8.3-1.5.7-2.2 1.4C1.2 2.7.8 3.4.5 4.2.2 5 .1 5.9 0 7.1 0 8.3 0 8.7 0 12s0 3.7.1 4.9c.1 1.3.2 2.2.5 2.9.3.8.7 1.5 1.4 2.2.7.7 1.3 1.1 2.2 1.4.8.3 1.6.5 2.9.5 1.2.1 1.6.1 4.9.1s3.7 0 4.9-.1c1.3-.1 2.2-.2 2.9-.5.8-.3 1.5-.7 2.2-1.4.7-.7 1.1-1.3 1.4-2.2.3-.8.5-1.6.5-2.9.1-1.2.1-1.6.1-4.9s0-3.7-.1-4.9c-.1-1.3-.2-2.2-.5-2.9-.3-.8-.7-1.5-1.4-2.2-.7-.7-1.3-1.1-2.2-1.4-.8-.3-1.6-.5-2.9-.5C15.7 0 15.3 0 12 0zm0 5.8a6.2 6.2 0 1 0 0 12.4 6.2 6.2 0 0 0 0-12.4zM12 16a4 4 0 1 1 0-8 4 4 0 0 1 0 8zm6.4-11.8a1.4 1.4 0 1 0 0 2.8 1.4 1.4 0 0 0 0-2.8z"/>',
    "facebook": '<path d="M22.7 0H1.3C.6 0 0 .6 0 1.3v21.3c0 .8.6 1.4 1.3 1.4h11.5v-9.3H9.7v-3.6h3.1V8.4c0-3.1 1.9-4.8 4.7-4.8 1.3 0 2.5.1 2.8.1v3.2h-1.9c-1.5 0-1.8.7-1.8 1.8v2.3h3.6l-.5 3.6h-3.1V24h6.1c.7 0 1.3-.6 1.3-1.3V1.3c0-.7-.6-1.3-1.3-1.3z"/>',
    "x": '<path d="M18.9 1.15h3.68l-8.04 9.19L24 22.85h-7.41l-5.8-7.58-6.64 7.58H.47l8.6-9.83L0 1.15h7.6l5.24 6.93L18.9 1.15zm-1.29 19.5h2.04L6.48 3.24H4.3L17.61 20.65z"/>',
    "twitter": '<path d="M18.9 1.15h3.68l-8.04 9.19L24 22.85h-7.41l-5.8-7.58-6.64 7.58H.47l8.6-9.83L0 1.15h7.6l5.24 6.93L18.9 1.15zm-1.29 19.5h2.04L6.48 3.24H4.3L17.61 20.65z"/>',
    "tiktok": '<path d="M19.59 6.69a4.83 4.83 0 0 1-3.77-4.25V2h-3.45v13.67a2.89 2.89 0 0 1-5.2 1.74 2.89 2.89 0 0 1 2.31-4.64 2.93 2.93 0 0 1 .88.13V9.4a6.84 6.84 0 0 0-1-.05A6.33 6.33 0 0 0 5 20.1a6.34 6.34 0 0 0 10.86-4.43v-7a8.16 8.16 0 0 0 4.77 1.52v-3.4a4.85 4.85 0 0 1-1-.1z"/>',
    "linkedin": '<path d="M20.45 20.45h-3.56v-5.57c0-1.33-.02-3.04-1.85-3.04-1.85 0-2.14 1.45-2.14 2.94v5.67H9.34V9h3.41v1.56h.05c.48-.9 1.64-1.85 3.37-1.85 3.6 0 4.27 2.37 4.27 5.46v6.28zM5.34 7.43a2.06 2.06 0 1 1 0-4.12 2.06 2.06 0 0 1 0 4.12zM7.12 20.45H3.56V9h3.56v11.45zM22.22 0H1.77C.79 0 0 .77 0 1.73v20.54C0 23.23.79 24 1.77 24h20.45c.98 0 1.78-.77 1.78-1.73V1.73C24 .77 23.2 0 22.22 0z"/>',
    "whatsapp": '<path d="M12.04 2C6.58 2 2.13 6.45 2.13 11.91c0 1.75.46 3.45 1.32 4.95L2.05 22l5.25-1.38c1.45.79 3.08 1.21 4.74 1.21 5.46 0 9.91-4.45 9.91-9.91C21.95 6.45 17.5 2 12.04 2zm5.82 14.01c-.24.68-1.41 1.3-1.95 1.38-.5.08-1.14.11-1.84-.11-.43-.14-.98-.32-1.68-.62-2.94-1.27-4.86-4.24-5.01-4.44-.15-.2-1.2-1.59-1.2-3.04 0-1.45.76-2.16 1.03-2.45.27-.29.59-.36.79-.36.2 0 .39 0 .56.01.18.01.42-.07.66.5.24.59.83 2.03.9 2.18.07.15.12.32.02.52-.1.2-.15.32-.3.49-.15.17-.31.38-.44.51-.15.15-.3.31-.13.61.17.29.76 1.25 1.63 2.02 1.12 1 2.06 1.31 2.36 1.46.29.15.46.12.63-.07.17-.2.73-.85.93-1.14.2-.29.39-.24.66-.15.27.1 1.72.81 2.01.96.29.15.49.22.56.34.07.12.07.71-.17 1.39z"/>',
    "telegram": '<path d="M11.94 0A12 12 0 0 0 0 12a12 12 0 0 0 12 12 12 12 0 0 0 12-12A12 12 0 0 0 12 0a12 12 0 0 0-.06 0zm4.96 7.22c.1-.01.32.03.47.14.14.09.18.21.2.27-.01.06.01.24 0 .38-.18 1.9-.96 6.51-1.36 8.63-.17.9-.5 1.2-.82 1.23-.7.06-1.23-.46-1.9-.9-1.06-.69-1.65-1.12-2.68-1.8-1.19-.78-.42-1.21.26-1.91.18-.18 3.25-2.98 3.31-3.23.01-.03.01-.15-.06-.21-.07-.06-.17-.04-.25-.02-.11.02-1.79 1.14-5.06 3.35-.48.33-.91.49-1.3.48-.43-.01-1.25-.24-1.87-.44-.75-.24-1.35-.37-1.3-.79.03-.22.32-.44.89-.67 3.5-1.52 5.83-2.53 7-3.02 3.33-1.39 4.03-1.63 4.48-1.64z"/>',
    "snapchat": '<path d="M12 2c2.8 0 5.1 1.8 5.5 4.7.1.8 0 1.9-.1 2.7.4.2.9.2 1.3.1.5-.1 1 .2 1.1.7.1.5-.2 1-.7 1.2-.6.2-1.2.4-1.6.7-.2.2-.2.5 0 .8.8 1.4 2.1 2.5 3.7 3 .4.1.7.5.6.9-.1.5-.7.9-1.6 1.1-.4.1-.6.3-.7.7-.1.4-.3.8-.8.8-.4 0-.9-.1-1.5-.1-.9 0-1.7.2-2.6.8-.9.6-1.8 1.1-3.1 1.1s-2.2-.5-3.1-1.1c-.9-.6-1.7-.8-2.6-.8-.6 0-1.1.1-1.5.1-.5 0-.7-.4-.8-.8-.1-.4-.3-.6-.7-.7-.9-.2-1.5-.6-1.6-1.1-.1-.4.2-.8.6-.9 1.6-.5 2.9-1.6 3.7-3 .2-.3.2-.6 0-.8-.4-.3-1-.5-1.6-.7-.5-.2-.8-.7-.7-1.2.1-.5.6-.8 1.1-.7.4.1.9.1 1.3-.1-.1-.8-.2-1.9-.1-2.7C6.9 3.8 9.2 2 12 2z"/>',
    "pinterest": '<path d="M12 0C5.37 0 0 5.37 0 12c0 5.08 3.16 9.43 7.63 11.17-.1-.95-.2-2.4.04-3.44.22-.94 1.4-5.94 1.4-5.94s-.36-.72-.36-1.78c0-1.67.97-2.91 2.17-2.91 1.02 0 1.52.77 1.52 1.69 0 1.03-.66 2.57-.99 4-.28 1.19.6 2.16 1.78 2.16 2.13 0 3.77-2.25 3.77-5.5 0-2.87-2.06-4.88-5.01-4.88-3.41 0-5.42 2.56-5.42 5.21 0 1.03.4 2.14.89 2.74.1.12.11.22.08.34-.09.38-.29 1.19-.33 1.36-.05.22-.18.27-.41.16-1.5-.7-2.44-2.89-2.44-4.65 0-3.78 2.75-7.26 7.93-7.26 4.16 0 7.4 2.97 7.4 6.93 0 4.14-2.61 7.47-6.23 7.47-1.22 0-2.36-.63-2.75-1.38l-.75 2.85c-.27 1.04-1 2.35-1.49 3.15A12 12 0 1 0 12 0z"/>',
    "reddit": '<path d="M12 0A12 12 0 0 0 0 12a12 12 0 0 0 12 12 12 12 0 0 0 12-12A12 12 0 0 0 12 0zm5.01 4.74c.69 0 1.25.56 1.25 1.25a1.25 1.25 0 0 1-2.5.06l-2.6-.55-.8 3.75c1.83.07 3.48.63 4.68 1.49.3-.31.73-.5 1.2-.5.97 0 1.75.78 1.75 1.75 0 .72-.43 1.33-1.05 1.6.04.22.06.45.06.68 0 3.04-3.13 5.5-7 5.5s-7-2.46-7-5.5c0-.23.02-.46.06-.68A1.75 1.75 0 0 1 4 11.99c0-.97.78-1.75 1.75-1.75.47 0 .9.19 1.2.5 1.2-.86 2.85-1.42 4.68-1.49l.92-4.32c.06-.28.33-.46.61-.4l3.15.67c.18-.27.49-.46.7-.46zM9.25 13a1.25 1.25 0 1 0 0 2.5 1.25 1.25 0 0 0 0-2.5zm5.5 0a1.25 1.25 0 1 0 0 2.5 1.25 1.25 0 0 0 0-2.5zm-5.47 3.97c-.15-.15-.15-.39 0-.54.15-.15.39-.15.54 0 .68.68 1.76.87 2.18.87.42 0 1.5-.19 2.18-.87.15-.15.39-.15.54 0 .15.15.15.39 0 .54-.86.86-2.1 1.09-2.72 1.09-.62 0-1.86-.23-2.72-1.09z"/>',
    "discord": '<path d="M20.32 4.37a19.8 19.8 0 0 0-4.89-1.52.07.07 0 0 0-.08.04c-.21.38-.45.87-.61 1.25a18.27 18.27 0 0 0-5.48 0 12.64 12.64 0 0 0-.62-1.25.08.08 0 0 0-.08-.04 19.74 19.74 0 0 0-4.89 1.52.07.07 0 0 0-.03.03C.53 9.05-.32 13.58.1 18.06a.08.08 0 0 0 .03.06 19.9 19.9 0 0 0 5.99 3.03.08.08 0 0 0 .08-.03c.46-.63.87-1.3 1.22-2a.08.08 0 0 0-.04-.11 13.1 13.1 0 0 1-1.87-.9.08.08 0 0 1-.01-.13c.13-.09.25-.19.37-.29a.08.08 0 0 1 .08-.01c3.93 1.79 8.18 1.79 12.07 0a.08.08 0 0 1 .08.01c.12.1.25.2.37.29a.08.08 0 0 1-.01.13c-.6.35-1.22.65-1.87.9a.08.08 0 0 0-.04.11c.36.7.77 1.37 1.22 2a.08.08 0 0 0 .08.03 19.83 19.83 0 0 0 6-3.03.08.08 0 0 0 .03-.06c.5-5.18-.84-9.68-3.55-13.66a.06.06 0 0 0-.03-.03zM8.02 15.33c-1.18 0-2.16-1.08-2.16-2.42 0-1.33.96-2.42 2.16-2.42 1.21 0 2.18 1.1 2.16 2.42 0 1.34-.96 2.42-2.16 2.42zm7.97 0c-1.18 0-2.16-1.08-2.16-2.42 0-1.33.96-2.42 2.16-2.42 1.21 0 2.18 1.1 2.16 2.42 0 1.34-.95 2.42-2.16 2.42z"/>',
    "twitch": '<path d="M11.57 4.71h1.71v5.15h-1.71zm4.72 0H18v5.15h-1.71zM6 0 1.71 4.29v15.42h5.15V24l4.28-4.29h3.43L22.29 12V0zm14.57 11.14-3.43 3.43h-3.43l-3 3v-3H6.86V1.71h13.71z"/>',
    "github": '<path d="M12 .3a12 12 0 0 0-3.8 23.4c.6.1.8-.3.8-.6v-2.2c-3.3.7-4-1.6-4-1.6-.6-1.4-1.4-1.8-1.4-1.8-1.1-.7.1-.7.1-.7 1.2.1 1.9 1.2 1.9 1.2 1.1 1.8 2.8 1.3 3.5 1 .1-.8.4-1.3.8-1.6-2.7-.3-5.5-1.3-5.5-5.9 0-1.3.5-2.4 1.2-3.2-.1-.3-.5-1.5.1-3.2 0 0 1-.3 3.3 1.2a11.5 11.5 0 0 1 6 0c2.3-1.5 3.3-1.2 3.3-1.2.7 1.7.2 2.9.1 3.2.8.8 1.2 1.9 1.2 3.2 0 4.6-2.8 5.6-5.5 5.9.4.4.8 1.1.8 2.2v3.3c0 .3.2.7.8.6A12 12 0 0 0 12 .3z"/>',
    "threads": '<path d="M12.19 24C5.4 24 0 18.62 0 12S5.4 0 12.19 0C18.88 0 24 5.05 24 11.75c0 4.29-2.87 7.12-6.37 7.12-1.85 0-3.32-.95-3.85-2.41-.86 1.48-2.29 2.41-4.07 2.41-2.66 0-4.64-1.94-4.64-4.58 0-3.39 2.55-5.95 5.93-5.95 1.46 0 2.7.46 3.57 1.27l.31-1.02h2.25l-1.46 6.26c-.26 1.12.23 1.82 1.14 1.82 2.13 0 3.88-1.98 3.88-4.92 0-5.41-4.18-9.5-9.66-9.5-5.56 0-9.94 4.35-9.94 9.75 0 5.44 4.34 9.75 9.94 9.75 2.46 0 4.71-.79 6.55-2.27l1.39 1.76A12.48 12.48 0 0 1 12.19 24zm-1.1-13.53c-2.06 0-3.64 1.59-3.64 3.74 0 1.48 1.03 2.53 2.49 2.53 1.98 0 3.55-1.64 3.55-3.74 0-1.48-1.01-2.53-2.4-2.53z"/>',
    "bluesky": '<path d="M12 10.8c-1.09-2.11-4.05-6.05-6.8-8C2.56.94 1.56 1.26.9 1.56.14 1.9 0 3.07 0 3.76c0 .69.38 5.65.62 6.48.81 2.73 3.68 3.66 6.32 3.36-4.46.66-8.38 2.29-3.21 8.05 5.69 5.89 7.8-1.26 8.27-4.89.47 3.63 1.72 10.52 8.27 4.89 4.84-4.89 1.33-7.39-3.13-8.05 2.64.3 5.51-.63 6.32-3.36.24-.83.62-5.79.62-6.48 0-.69-.14-1.86-.9-2.2-.66-.3-1.66-.62-4.3 1.24-2.75 1.95-5.71 5.89-6.8 8z"/>',
    "mastodon": '<path d="M23.27 14.13c-.35 1.8-3.14 3.77-6.34 4.15-1.67.2-3.31.38-5.06.3-2.86-.13-5.12-.68-5.12-.68 0 .28.02.54.05.79.37 2.83 2.81 3 5.12 3.08 2.33.08 4.41-.57 4.41-.57l.1 2.11s-1.63.88-4.54 1.04c-1.6.09-3.59-.04-5.91-.65-5.02-1.33-5.88-6.68-6.01-12.11-.04-1.61-.02-3.13-.02-4.41C1.95 2.09 5.6 0 5.6 0c1.84-.85 5-.96 8.29-.99h.08c3.29.03 6.45.14 8.29.99 0 0 3.65 2.09 3.65 7.67 0 0 .05 4.38-.64 6.46zM19.5 8.15c0-1.32-.34-2.37-1.01-3.15-.7-.78-1.61-1.18-2.75-1.18-1.31 0-2.3.5-2.96 1.51l-.64 1.07-.64-1.07C10.84 4.32 9.85 3.82 8.54 3.82c-1.14 0-2.05.4-2.75 1.18-.67.78-1.01 1.83-1.01 3.15v6.48h2.57V8.34c0-1.32.56-1.99 1.67-1.99 1.23 0 1.85.8 1.85 2.37v3.44h2.55V8.72c0-1.57.62-2.37 1.85-2.37 1.11 0 1.67.67 1.67 1.99v6.29h2.56V8.15z"/>',
    "wechat": '<path d="M8.69 14.33c-.43 0-.86-.05-1.27-.13l-2.66 1.33.76-2.29C3.65 11.96 2.5 10.15 2.5 8.1c0-3.59 3.44-6.5 7.69-6.5 3.84 0 7.03 2.38 7.59 5.5-.31-.04-.63-.06-.95-.06-3.79 0-6.86 2.63-6.86 5.88 0 .48.07.95.2 1.4-.49.01-.98.01-1.48.01zm-1.6-8.4a.95.95 0 1 0 0 1.9.95.95 0 0 0 0-1.9zm5.1 0a.95.95 0 1 0 0 1.9.95.95 0 0 0 0-1.9zm9.31 7.04c0-2.93-2.82-5.31-6.3-5.31s-6.3 2.38-6.3 5.31 2.82 5.31 6.3 5.31c.73 0 1.43-.11 2.09-.3l2.13 1.07-.6-1.83c1.61-1.02 2.68-2.46 2.68-4.25zm-8.33-.86a.78.78 0 1 1 0-1.56.78.78 0 0 1 0 1.56zm4.06 0a.78.78 0 1 1 0-1.56.78.78 0 0 1 0 1.56z"/>',
    "line": '<path d="M19.36 10.36c0-3.68-3.69-6.67-8.23-6.67S2.9 6.68 2.9 10.36c0 3.3 2.93 6.06 6.88 6.58.27.06.63.18.72.41.08.21.05.54.03.75l-.12.71c-.04.21-.17.82.72.45.89-.37 4.8-2.83 6.55-4.84 1.21-1.33 1.68-2.67 1.68-4.06zM8.1 12.53H6.38a.45.45 0 0 1-.45-.45V8.73c0-.25.2-.45.45-.45s.45.2.45.45v2.9H8.1c.25 0 .45.2.45.45s-.2.45-.45.45zm1.74-.45c0 .25-.2.45-.45.45s-.45-.2-.45-.45V8.73c0-.25.2-.45.45-.45s.45.2.45.45v3.35zm3.82 0c0 .2-.13.37-.31.43-.05.01-.09.02-.14.02-.14 0-.28-.07-.36-.18l-1.72-2.34v2.07c0 .25-.2.45-.45.45s-.45-.2-.45-.45V8.73c0-.2.13-.37.31-.43.18-.06.39 0 .5.15l1.72 2.34V8.73c0-.25.2-.45.45-.45s.45.2.45.45v3.35zm2.72-2.12c.25 0 .45.2.45.45s-.2.45-.45.45h-1.27v.77h1.27c.25 0 .45.2.45.45s-.2.45-.45.45h-1.72a.45.45 0 0 1-.45-.45V8.73c0-.25.2-.45.45-.45h1.72c.25 0 .45.2.45.45s-.2.45-.45.45h-1.27v.78h1.27z"/>',
    "behance": '<path d="M22 7h-7V5h7v2zm1.73 10c-.45 1.3-2.02 3-5.11 3-3.1 0-5.62-1.73-5.62-5.68 0-3.8 2.35-5.94 5.52-5.94 3.12 0 4.98 1.81 5.39 4.43.08.5.11 1.18.1 2.13h-8.03c.13 3.21 3.49 3.31 4.59 2.06h3.16zm-7.95-4h4.97c-.11-1.55-1.14-2.22-2.48-2.22-1.47 0-2.29.77-2.49 2.22zM6.47 19.99H0V5h6.95c5.48.08 5.58 5.44 2.72 6.91 3.46 1.26 3.57 8.08-3.2 8.08zM3 11h3.58c2.51 0 2.91-3-.31-3H3v3zm3.39 3H3v3.02h3.34c3.06 0 2.87-3.02.05-3.02z"/>',
}

SOCIAL_LABELS_MAP: dict[str, str] = {item["id"]: item["label"] for item in SOCIAL_NETWORKS_20}


def _ensure_plugin_locales(force: bool = False) -> None:
    """Registra los JSON de locales/ del plugin en el traductor global (frozendict)."""
    global _LOCALES_LOADED
    if _LOCALES_LOADED and not force:
        return

    locales_dir = Path(__file__).resolve().parent / "locales"
    if not locales_dir.is_dir():
        return

    for json_file in sorted(locales_dir.glob("*.json")):
        lang_code = json_file.stem.lower()
        try:
            entries = json.loads(json_file.read_text(encoding="utf-8"))
        except Exception as exc:
            logger.error(f"Error leyendo traducción {json_file.name}: {exc}")
            continue
        if isinstance(entries, dict):
            translator.register_translations(lang_code, entries)

    _LOCALES_LOADED = True


def render_social_icon_svg(network: str, size_cls: str = "w-4 h-4") -> str:
    key = (network or "").strip().lower()
    alias = {
        "x (twitter)": "x",
        "twitter": "x",
        "youtube": "youtube",
        "instagram": "instagram",
        "facebook": "facebook",
        "tiktok": "tiktok",
        "linkedin": "linkedin",
        "whatsapp": "whatsapp",
        "telegram": "telegram",
        "snapchat": "snapchat",
        "pinterest": "pinterest",
        "reddit": "reddit",
        "discord": "discord",
        "twitch": "twitch",
        "github": "github",
        "threads": "threads",
        "bluesky": "bluesky",
        "mastodon": "mastodon",
        "wechat": "wechat",
        "line": "line",
        "behance": "behance",
    }.get(key, key)
    inner = SOCIAL_SVG_PATHS.get(
        alias,
        '<circle cx="12" cy="12" r="9" fill="none" stroke="currentColor" stroke-width="2"/><path d="M3.6 9h16.8M3.6 15h16.8M12 3a14 14 0 0 1 0 18M12 3a14 14 0 0 0 0 18" fill="none" stroke="currentColor" stroke-width="1.6"/>',
    )
    return f'<svg class="{size_cls}" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">{inner}</svg>'


DEFAULT_CONFIG: dict[str, Any] = {
    "accent": "",
    "excludeSlugs": "login, install",
    "autoDisableHeaderOnMenuBuilder": True,
    "header": {
        "enabled": True,
        "brand": "PyCMS",
        "logoUrl": "",
        "logoHeight": 36,
        "sticky": True,
        "glass": True,
        "links": [
            {"label": "Inicio", "url": "/", "newTab": False},
            {"label": "Servicios", "url": "#servicios", "newTab": False},
            {"label": "Contacto", "url": "#contacto", "newTab": False},
        ],
        "btnText": "Comenzar",
        "btnUrl": "/login",
        "btnNewTab": False,
        "theme": "inherit",
        "bgColor": "",
        "textColor": "",
        "fontFamily": "",
        "fontSize": "1",
        "sectionBgUrl": "",
        "sectionBgOpacity": 25,
    },
    "footer": {
        "enabled": True,
        "brand": "PyCMS",
        "logoUrl": "",
        "logoHeight": 96,
        "address": "Ciudad de México, México",
        "privacyLabel": "Aviso de privacidad",
        "privacyUrl": "/terms-privacy",
        "quickLinks": [
            {"label": "Nosotros", "url": "/about-us"},
            {"label": "Servicios", "url": "/services"},
            {"label": "Contacto", "url": "/contact"},
        ],
        "contactTitle": "Contáctanos",
        "contactInfo": "contacto@tudominio.com\nLun - Vie: 9:00 - 18:00",
        "socialLinks": [
            {"network": "github", "url": "https://github.com"},
            {"network": "youtube", "url": "https://youtube.com"},
            {"network": "linkedin", "url": "https://linkedin.com"},
            {"network": "x", "url": "https://x.com"},
        ],
        "mediaUrl": "",
        "loopVideoBg": True,
        "copyright": "© 2026 PyCMS. Todos los derechos reservados.",
        "theme": "inherit",
        "bgColor": "",
        "textColor": "",
        "fontFamily": "",
        "fontSize": "1",
        "sectionBgUrl": "",
        "sectionBgOpacity": 25,
    },
}

ACCENT_BUTTONS: dict[str, str] = {
    "blue": "bg-blue-600 hover:bg-blue-500 text-white",
    "indigo": "bg-indigo-600 hover:bg-indigo-500 text-white",
    "emerald": "bg-emerald-600 hover:bg-emerald-500 text-white",
    "rose": "bg-rose-600 hover:bg-rose-500 text-white",
    "amber": "bg-amber-500 hover:bg-amber-400 text-slate-950",
    "cyan": "bg-cyan-600 hover:bg-cyan-500 text-slate-950",
    "sky": "bg-sky-600 hover:bg-sky-500 text-slate-950",
    "teal": "bg-teal-600 hover:bg-teal-500 text-white",
    "violet": "bg-violet-600 hover:bg-violet-500 text-white",
    "purple": "bg-purple-600 hover:bg-purple-500 text-white",
    "fuchsia": "bg-fuchsia-600 hover:bg-fuchsia-500 text-white",
    "pink": "bg-pink-600 hover:bg-pink-500 text-white",
    "red": "bg-red-600 hover:bg-red-500 text-white",
    "orange": "bg-orange-600 hover:bg-orange-500 text-slate-950",
    "lime": "bg-lime-500 hover:bg-lime-400 text-slate-950",
    "slate": "bg-slate-700 hover:bg-slate-600 text-white",
    "neon_cyan": "bg-[#00f5d4] hover:bg-[#38fff0] text-slate-950 shadow-[0_0_20px_rgba(0,245,212,0.55)]",
    "neon_pink": "bg-[#ff2a85] hover:bg-[#ff5ca1] text-white shadow-[0_0_20px_rgba(255,42,133,0.55)]",
    "neon_lime": "bg-[#b8ff2c] hover:bg-[#ccff66] text-slate-950 shadow-[0_0_20px_rgba(184,255,44,0.55)]",
    "neon_purple": "bg-[#b537f2] hover:bg-[#c864fa] text-white shadow-[0_0_20px_rgba(181,55,242,0.55)]",
}

ACCENT_GRADIENTS: dict[str, str] = {
    "blue": "from-blue-700 via-indigo-800 to-slate-950",
    "indigo": "from-indigo-700 via-purple-800 to-slate-950",
    "emerald": "from-emerald-700 via-teal-800 to-slate-950",
    "rose": "from-rose-700 via-pink-800 to-slate-950",
    "amber": "from-amber-600 via-orange-700 to-slate-950",
    "cyan": "from-cyan-700 via-sky-800 to-slate-950",
    "sky": "from-sky-700 via-blue-800 to-slate-950",
    "teal": "from-teal-700 via-emerald-800 to-slate-950",
    "violet": "from-violet-700 via-fuchsia-800 to-slate-950",
    "purple": "from-purple-700 via-violet-800 to-slate-950",
    "fuchsia": "from-fuchsia-700 via-pink-800 to-slate-950",
    "pink": "from-pink-700 via-rose-800 to-slate-950",
    "red": "from-red-700 via-rose-800 to-slate-950",
    "orange": "from-orange-600 via-amber-700 to-slate-950",
    "lime": "from-lime-600 via-emerald-700 to-slate-950",
    "slate": "from-slate-800 via-zinc-900 to-slate-950",
    "neon_cyan": "from-[#00bbf9] via-[#00f5d4] to-slate-950",
    "neon_pink": "from-[#ff2a85] via-[#a855f7] to-slate-950",
    "neon_lime": "from-[#84cc16] via-[#b8ff2c] to-slate-950",
    "neon_purple": "from-[#7c3aed] via-[#b537f2] to-slate-950",
}

FONT_STACKS: dict[str, str] = {
    "Inter": "'Inter', sans-serif",
    "Roboto": "'Roboto', sans-serif",
    "Open Sans": "'Open Sans', sans-serif",
    "Lato": "'Lato', sans-serif",
    "Montserrat": "'Montserrat', sans-serif",
    "Poppins": "'Poppins', sans-serif",
    "Source Sans 3": "'Source Sans 3', sans-serif",
    "Raleway": "'Raleway', sans-serif",
    "Nunito": "'Nunito', sans-serif",
    "Ubuntu": "'Ubuntu', sans-serif",
    "DM Sans": "'DM Sans', sans-serif",
    "Plus Jakarta Sans": "'Plus Jakarta Sans', sans-serif",
    "Playfair Display": "'Playfair Display', serif",
    "Merriweather": "'Merriweather', serif",
    "Lora": "'Lora', serif",
    "PT Serif": "'PT Serif', serif",
    "Libre Baskerville": "'Libre Baskerville', serif",
    "Oswald": "'Oswald', sans-serif",
    "Bebas Neue": "'Bebas Neue', sans-serif",
    "JetBrains Mono": "'JetBrains Mono', monospace",
}

def _get_active_tokens() -> dict[str, Any]:
    if hasattr(theme_manager, "get_active_theme_tokens"):
        tokens = theme_manager.get_active_theme_tokens()
        if isinstance(tokens, dict):
            return tokens
    return {"slug": "default"}


def _resolve_accent(cfg: dict[str, Any]) -> str:
    explicit = str(cfg.get("accent") or "").strip()
    if explicit:
        return explicit
    tokens = _get_active_tokens()
    return str(tokens.get("accent") or "blue").strip() or "blue"


def _is_menu_builder_active_globally() -> bool:
    try:
        from core.plugins import plugin_manager
        if not plugin_manager.is_active("menu_builder"):
            return False
    except Exception:
        pass

    for mod_name, mod in list(sys.modules.items()):
        if mod is None:
            continue
        if mod_name.endswith("menu_builder.main") or getattr(mod, "OPT_MENU_CONFIG", None) == "plugin_menu_builder_config":
            if not getattr(mod, "_PLUGIN_ENABLED", False):
                return False
            menu_cfg = getattr(mod, "_CACHED_MENU_CONFIG", None)
            if not isinstance(menu_cfg, dict):
                menu_cfg = getattr(mod, "DEFAULT_MENU_CONFIG", {}) or {}
            return bool(menu_cfg.get("enabled", True)) and bool(menu_cfg.get("injectGlobal", True))
    return False


def _normalize_social_links(raw_list: list[Any]) -> list[dict[str, str]]:
    normalized: list[dict[str, str]] = []
    for item in raw_list:
        if not isinstance(item, dict):
            continue
        net = str(item.get("network") or "").strip().lower()
        if net in ("x (twitter)", "twitter"):
            net = "x"
        url = str(item.get("url") or "").strip()
        if net:
            normalized.append({"network": net, "url": url})
    return normalized


def _merge_config(raw: dict[str, Any] | None) -> dict[str, Any]:
    cfg = json.loads(json.dumps(DEFAULT_CONFIG))
    if not isinstance(raw, dict):
        return cfg
    cfg["accent"] = raw.get("accent", cfg["accent"])
    cfg["excludeSlugs"] = raw.get("excludeSlugs", cfg["excludeSlugs"])
    if "autoDisableHeaderOnMenuBuilder" in raw:
        cfg["autoDisableHeaderOnMenuBuilder"] = bool(raw["autoDisableHeaderOnMenuBuilder"])
    if isinstance(raw.get("header"), dict):
        cfg["header"].update(raw["header"])
    if isinstance(raw.get("footer"), dict):
        cfg["footer"].update(raw["footer"])
    if isinstance(raw["footer"].get("socialLinks"), list):
        cfg["footer"]["socialLinks"] = _normalize_social_links(raw["footer"]["socialLinks"])
    return cfg


async def _load_config() -> dict[str, Any]:
    global _CACHED_CONFIG
    if _CACHED_CONFIG is not None:
        return _CACHED_CONFIG
    async with AsyncSessionLocal() as session:
        opt = await session.get(Option, OPT_HF_CONFIG)
        if opt and opt.value:
            try:
                _CACHED_CONFIG = _merge_config(json.loads(opt.value))
                return _CACHED_CONFIG
            except json.JSONDecodeError:
                pass
    _CACHED_CONFIG = _merge_config(None)
    return _CACHED_CONFIG


async def _save_config(new_cfg: dict[str, Any]) -> None:
    global _CACHED_CONFIG
    merged = _merge_config(new_cfg)
    async with AsyncSessionLocal() as session:
        opt = await session.get(Option, OPT_HF_CONFIG)
        if opt:
            opt.value = json.dumps(merged, ensure_ascii=False)
        else:
            session.add(Option(key=OPT_HF_CONFIG, value=json.dumps(merged, ensure_ascii=False)))
        await session.commit()
    _CACHED_CONFIG = merged


def _build_style_attr(d: dict[str, Any], extra: str = "") -> str:
    parts: list[str] = []
    if extra:
        parts.append(extra.rstrip(";"))

    tokens = _get_active_tokens()
    theme_mode = str(d.get("theme") or "inherit").strip()
    bg_color = str(d.get("bgColor") or "").strip()
    text_color = str(d.get("textColor") or "").strip()

    if theme_mode == "inherit":
        if not bg_color:
            bg_color = str(tokens.get("code_bg") or tokens.get("bg_surface") or "#020617").strip()
        if not text_color:
            text_color = str(tokens.get("code_fg") or tokens.get("text_main") or "#f8fafc").strip()

    if bg_color:
        parts.append(f"background-color:{html.escape(bg_color, quote=True)}")
    if text_color:
        parts.append(f"color:{html.escape(text_color, quote=True)}")

    raw_font = str(d.get("fontFamily") or "").strip()
    if raw_font.startswith("custom:"):
        custom_name = raw_font[7:].replace('"', "").replace("'", "").strip()
        if custom_name:
            parts.append(f"font-family:'{html.escape(custom_name, quote=True)}', sans-serif")
    elif raw_font in FONT_STACKS:
        parts.append(f"font-family:{FONT_STACKS[raw_font]}")
    else:
        default_font = str(tokens.get("font_family") or "").strip()
        if default_font:
            parts.append(f"font-family:{html.escape(default_font, quote=True)}")

    return f'style="{";".join(parts)}"' if parts else ""


def _render_bg_layer(d: dict[str, Any]) -> str:
    bg_url = str(d.get("sectionBgUrl") or "").strip()
    if not bg_url:
        return ""
    opacity = max(5, min(100, int(d.get("sectionBgOpacity") or 25))) / 100
    safe_url = html.escape(bg_url, quote=True)
    return (
        f'<div class="absolute inset-0 pointer-events-none z-0" '
        f"""style="background-image:url('{safe_url}');background-size:cover;background-position:center;opacity:{opacity:.2f};"></div>"""
    )


def _theme_classes(theme: str, has_custom_text: bool, accent: str = "blue", has_custom_bg: bool = False) -> str:
    if theme == "inherit":
        return ""
    if theme == "light":
        base = "" if has_custom_bg else "bg-white"
        return base if has_custom_text else f"{base} text-slate-900".strip()
    if theme == "gradient":
        grad = ACCENT_GRADIENTS.get(accent, ACCENT_GRADIENTS["blue"])
        base = "" if has_custom_bg else f"bg-gradient-to-r {grad}"
        return base if has_custom_text else f"{base} text-white".strip()
    base = "" if has_custom_bg else "bg-slate-950"
    return base if has_custom_text else f"{base} text-white".strip()


def render_global_header(cfg: dict[str, Any]) -> str:
    h = cfg.get("header", {})
    if not h.get("enabled", True):
        return ""

    _ensure_plugin_locales()
    accent = _resolve_accent(cfg)
    accent_btn = ACCENT_BUTTONS.get(accent, ACCENT_BUTTONS["blue"])
    has_text = bool(str(h.get("textColor") or "").strip())
    has_bg = bool(str(h.get("bgColor") or "").strip())
    cls = _theme_classes(h.get("theme", "inherit"), has_text, accent=accent, has_custom_bg=has_bg)
    sticky_cls = "sticky top-0 z-40" if h.get("sticky", True) else "relative z-30"
    glass_cls = "backdrop-blur-md bg-opacity-90" if h.get("glass", True) else ""
    style_attr = _build_style_attr(h)

    brand = html.escape(str(h.get("brand") or ""))
    logo_url = str(h.get("logoUrl") or "").strip()
    logo_h = max(20, min(160, int(h.get("logoHeight") or 36)))
    brand_html = (
        f'<img src="{html.escape(logo_url, quote=True)}" alt="{brand}" style="height:{logo_h}px;" class="w-auto object-contain">'
        if logo_url
        else f'<span class="text-xl font-extrabold tracking-tight text-inherit">{brand}</span>'
    )

    links_html = []
    for item in h.get("links") or []:
        lbl = html.escape(str(item.get("label") or "").strip())
        url = html.escape(str(item.get("url") or "#").strip(), quote=True)
        target = ' target="_blank" rel="noopener"' if item.get("newTab") else ""
        if lbl:
            links_html.append(f'<a href="{url}"{target} class="text-sm font-medium hover:opacity-80 transition text-inherit">{lbl}</a>')
    nav_str = "".join(links_html)

    btn_text = html.escape(str(h.get("btnText") or "").strip())
    btn_url = html.escape(str(h.get("btnUrl") or "#").strip(), quote=True)
    btn_target = ' target="_blank" rel="noopener"' if h.get("btnNewTab") else ""
    cta_desktop = (
        f'<a href="{btn_url}"{btn_target} class="px-4 py-2 rounded-lg text-sm font-semibold transition {accent_btn}">{btn_text}</a>'
        if btn_text
        else ""
    )
    cta_mobile = (
        f'<a href="{btn_url}"{btn_target} class="px-4 py-2 rounded-lg text-sm font-semibold text-center {accent_btn}">{btn_text}</a>'
        if btn_text
        else ""
    )

    return f"""
<header data-pycms-global="header" x-data="{{ open: false }}" class="{cls} {sticky_cls} {glass_cls} relative overflow-hidden border-b border-slate-800/30" {style_attr}>
  {_render_bg_layer(h)}
  <div class="relative z-10 max-w-6xl mx-auto px-6 h-16 flex items-center justify-between">
    <a href="/" class="flex items-center gap-2.5 text-inherit">{brand_html}</a>
    <nav class="hidden md:flex items-center gap-6">{nav_str}</nav>
    <div class="hidden md:block">{cta_desktop}</div>
    <button type="button" @click="open = !open" class="md:hidden p-2 rounded-lg border border-current/20 text-sm text-inherit" aria-label="{html.escape(_('hf_menu_aria'), quote=True)}">☰</button>
  </div>
  <div x-show="open" x-collapse class="relative z-10 md:hidden px-6 pb-4 flex flex-col gap-3">
    {nav_str}
    {cta_mobile}
  </div>
</header>""".strip()


def render_global_footer(cfg: dict[str, Any]) -> str:
    f = cfg.get("footer", {})
    if not f.get("enabled", True):
        return ""

    _ensure_plugin_locales()
    accent = _resolve_accent(cfg)
    has_text = bool(str(f.get("textColor") or "").strip())
    has_bg = bool(str(f.get("bgColor") or "").strip())
    theme_mode = f.get("theme", "inherit")
    cls = _theme_classes(theme_mode, has_text, accent=accent, has_custom_bg=has_bg)
    sub_cls = "opacity-80" if (has_text or theme_mode == "inherit") else ("text-slate-600" if theme_mode == "light" else "text-slate-300")
    style_attr = _build_style_attr(f)

    brand = html.escape(str(f.get("brand") or ""))
    logo_url = str(f.get("logoUrl") or "").strip()
    logo_h = max(24, min(200, int(f.get("logoHeight") or 96)))
    brand_html = (
        f'<img src="{html.escape(logo_url, quote=True)}" alt="{brand}" style="height:{logo_h}px;" class="w-auto object-contain">'
        if logo_url
        else f'<div class="font-bold text-lg text-inherit">{brand}</div>'
    )

    addr_html = html.escape(str(f.get("address") or "")).replace("\n", "<br>")
    contact_html = html.escape(str(f.get("contactInfo") or "")).replace("\n", "<br>")
    privacy_lbl = html.escape(str(f.get("privacyLabel") or _("hf_default_privacy_label")))
    privacy_url = html.escape(str(f.get("privacyUrl") or "").strip(), quote=True)
    contact_title = html.escape(str(f.get("contactTitle") or _("hf_default_contact_title")))
    copyright_txt = html.escape(str(f.get("copyright") or ""))

    qlinks = []
    for item in f.get("quickLinks") or []:
        lbl = html.escape(str(item.get("label") or "").strip())
        url = html.escape(str(item.get("url") or "#").strip(), quote=True)
        if lbl:
            qlinks.append(f'<li><a href="{url}" class="hover:underline text-inherit">{lbl}</a></li>')

    socials = []
    for s in f.get("socialLinks") or []:
        net = str(s.get("network") or "").strip().lower()
        url = str(s.get("url") or "").strip()
        if net and url:
            label = html.escape(SOCIAL_LABELS_MAP.get(net, net.capitalize()), quote=True)
            svg_icon = render_social_icon_svg(net, "w-4 h-4")
            socials.append(
                f'<a href="{html.escape(url, quote=True)}" target="_blank" rel="noopener" '
                f'aria-label="{label}" title="{label}" '
                f'class="w-9 h-9 rounded-full border border-current/25 hover:border-current/70 hover:bg-white/10 '
                f'inline-flex items-center justify-center transition text-inherit">{svg_icon}</a>'
            )
    socials_html = f'<div class="flex flex-wrap gap-2 pt-2">{"".join(socials)}</div>' if socials else ""

    media_url = str(f.get("mediaUrl") or "").strip()
    video_bg = ""
    if media_url and re.search(r"\.(mp4|webm|mov)(\?.*)?$", media_url, re.I):
        safe_vid = html.escape(media_url, quote=True)
        video_bg = (
            f'<div class="absolute inset-0 overflow-hidden pointer-events-none z-0">'
            f'<video src="{safe_vid}" autoplay muted loop playsinline class="w-full h-full object-cover"></video>'
            f'<div class="absolute inset-0 bg-slate-950/75"></div></div>'
        )

    return f"""
<footer data-pycms-global="footer" class="{cls} relative overflow-hidden py-14 px-6 border-t border-slate-800/30" {style_attr}>
  {_render_bg_layer(f)}
  {video_bg}
  <div class="relative z-10 max-w-6xl mx-auto space-y-10">
    <div class="grid grid-cols-1 md:grid-cols-4 gap-8 text-sm">
      <div class="space-y-3">
        {brand_html}
        {f'<p class="{sub_cls} leading-relaxed">{addr_html}</p>' if addr_html else ''}
        {socials_html}
      </div>
      <div class="space-y-2">
        <h3 class="font-bold text-base text-inherit">{privacy_lbl}</h3>
        {f'<a href="{privacy_url}" class="{sub_cls} hover:underline">{html.escape(_("hf_consult_doc"))}</a>' if privacy_url else ''}
      </div>
      <div class="space-y-2">
        <h3 class="font-bold text-base text-inherit">{html.escape(_("hf_quick_links"))}</h3>
        <ul class="space-y-1.5 {sub_cls}">{"".join(qlinks)}</ul>
      </div>
      <div class="space-y-2">
        <h3 class="font-bold text-base text-inherit">{contact_title}</h3>
        {f'<p class="{sub_cls} leading-relaxed">{contact_html}</p>' if contact_html else ''}
      </div>
    </div>
    <div class="pt-6 border-t border-current/15 text-center text-xs {sub_cls}">
      {copyright_txt}
    </div>
  </div>
</footer>""".strip()


def _strip_existing_header_footer(content_html: str, preserve_menu_builder: bool = False) -> str:
    if preserve_menu_builder:
        cleaned = re.sub(
            r"<header\b(?![^>]*\bdata-pycms-menu=)[^>]*>.*?</header>",
            "",
            content_html,
            count=1,
            flags=re.IGNORECASE | re.DOTALL,
        )
    else:
        cleaned = re.sub(
            r"<header\b[^>]*>.*?</header>",
            "",
            content_html,
            count=1,
            flags=re.IGNORECASE | re.DOTALL,
        )
    cleaned = re.sub(
        r"<footer\b[^>]*>.*?</footer>\s*$",
        "",
        cleaned,
        count=1,
        flags=re.IGNORECASE | re.DOTALL,
    )
    return cleaned.strip()


def _inject_global_header_footer(post_data: Any) -> Any:
    if not _PLUGIN_ENABLED or not isinstance(post_data, dict):
        return post_data

    cfg = _CACHED_CONFIG or _merge_config(None)
    slug = str(post_data.get("slug") or "").strip().lower()
    excluded = {s.strip().lower() for s in str(cfg.get("excludeSlugs") or "").split(",") if s.strip()}
    if slug in excluded:
        return post_data

    menu_builder_taking_over = bool(cfg.get("autoDisableHeaderOnMenuBuilder", True)) and _is_menu_builder_active_globally()
    raw_content = str(post_data.get("content") or "")
    body_without_dups = _strip_existing_header_footer(
        raw_content,
        preserve_menu_builder=menu_builder_taking_over,
    )

    header_html = "" if menu_builder_taking_over else render_global_header(cfg)
    footer_html = render_global_footer(cfg)

    parts = [p for p in (header_html, body_without_dups, footer_html) if p]
    updated = dict(post_data)
    updated["content"] = "\n".join(parts).strip()
    return updated


def _render_tools_submenu_item(_request=None) -> str:
    if not _PLUGIN_ENABLED:
        return ""
    _ensure_plugin_locales()
    return f'<li><a href="/admin/header-footer"><svg class="nav-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="3" y="3" width="18" height="18" rx="2"/><path d="M3 9h18"/><path d="M3 16h18"/></svg> {html.escape(_("hf_menu_title"))}</a></li>'


def _safe_json_for_script(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False).replace("</", "<\\/")


def register_routes(app: FastAPI) -> None:
    _ensure_plugin_locales()
    templates = Jinja2Templates(directory="core/admin/templates")
    templates.env.globals.update(
        {k: v for k, v in _ref_admin_templates.env.globals.items() if k not in templates.env.globals}
    )
    templates.env.globals["_"] = _
    templates.env.globals["get_lang"] = translator.get_lang
    templates.env.globals["available_langs"] = lambda: translator.available_languages
    templates.env.globals["lang_name"] = translator.get_lang_name
    templates.env.globals["hooks"] = hooks

    @app.get("/admin/header-footer", response_class=HTMLResponse, dependencies=[Depends(get_current_admin)])
    async def header_footer_designer_page(request: Request):
        _ensure_plugin_locales()
        lang_code = (translator.get_lang() or "es").lower()
        text_dir = "rtl" if lang_code in RTL_LANGS else "ltr"

        cfg = await _load_config()
        saved = request.query_params.get("saved") == "1"
        cfg_json = _safe_json_for_script(cfg)
        tokens = _get_active_tokens()
        tokens_json = _safe_json_for_script(tokens)
        socials_catalog_json = _safe_json_for_script(SOCIAL_NETWORKS_20)
        socials_svg_json = _safe_json_for_script(SOCIAL_SVG_PATHS)

        t = {
            k: html.escape(_(k), quote=True)
            for k in [
                "hf_doc_title", "hf_back_panel", "hf_brand_title", "hf_theme_label",
                "hf_accent_inherit", "hf_accent_blue", "hf_accent_indigo", "hf_accent_emerald",
                "hf_accent_rose", "hf_accent_amber", "hf_accent_cyan", "hf_accent_violet",
                "hf_accent_slate", "hf_accent_neon_cyan", "hf_accent_neon_pink",
                "hf_viewport_desktop", "hf_viewport_mobile", "hf_save_global",
                "hf_saved_banner", "hf_tab_header", "hf_tab_footer", "hf_tab_rules",
                "hf_header_cfg_title", "hf_header_enable", "hf_header_sticky", "hf_header_glass",
                "hf_field_brand_title", "hf_field_brand", "hf_field_logo_url", "hf_field_height_px",
                "hf_nav_links", "hf_add_link", "hf_new_link_label", "hf_new_qlink_label",
                "hf_ph_link_text", "hf_ph_link_url", "hf_btn_remove",
                "hf_field_cta_text", "hf_field_cta_url", "hf_field_base_theme",
                "hf_opt_inherit_theme", "hf_opt_dark", "hf_opt_light", "hf_opt_gradient",
                "hf_field_header_font", "hf_field_footer_font", "hf_field_bg_color",
                "hf_field_text_color", "hf_btn_clear", "hf_btn_inherit_all",
                "hf_footer_cfg_title", "hf_footer_enable", "hf_field_address",
                "hf_socials_title", "hf_add_social", "hf_remove_social_title",
                "hf_socials_empty_prefix", "hf_socials_empty_suffix",
                "hf_field_legal_title", "hf_field_privacy_url", "hf_quick_links",
                "hf_field_contact_info", "hf_field_copyright", "hf_rules_title",
                "hf_rules_desc", "hf_auto_disable_header", "hf_exclude_slugs",
                "hf_ph_exclude_slugs", "hf_preview_body_title", "hf_preview_body_desc",
                "media_title", "media_btn_upload", "media_uploading", "media_empty",
            ]
        }

        t_raw = {
            k: _(k)
            for k in [
                "hf_saved_banner", "hf_new_link_label", "hf_new_qlink_label",
                "hf_ph_link_text", "hf_ph_link_url", "hf_opt_inherit_theme",
                "hf_add_social", "hf_socials_empty_prefix", "hf_socials_empty_suffix",
                "hf_quick_links", "hf_ph_exclude_slugs",
            ]
        }
        i18n_js_json = _safe_json_for_script(t_raw)

        lang_options = []
        for code in translator.available_languages:
            selected_attr = " selected" if lang_code == code else ""
            label = html.escape(translator.get_lang_name(code))
            lang_options.append(f'<option value="{html.escape(code, quote=True)}"{selected_attr}>\U0001F310 {label}</option>')
        lang_select_html = f"""
        <select aria-label="Language" @change="changeLang($event.target.value)" class="admin-select-compact">
          {''.join(lang_options)}
        </select>"""

        designer_html = f"""<!DOCTYPE html>
<html lang="{html.escape(lang_code, quote=True)}" dir="{text_dir}">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{t["hf_doc_title"]}</title>
  <link rel="stylesheet" href="{static_url('/admin/static/admin.css')}">
  <link rel="stylesheet" href="{static_url('/admin/static/builder_theme.css')}">
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Bebas+Neue&family=DM+Sans:ital,opsz,wght@0,9..40,400..700;1,9..40,400..700&family=Inter:wght@300;400;500;600;700;800&family=JetBrains+Mono:wght@400;600&family=Lato:wght@300;400;700;900&family=Libre+Baskerville:wght@400;700&family=Lora:wght@400;600;700&family=Merriweather:wght@300;400;700&family=Montserrat:wght@400;600;700;800&family=Nunito:wght@400;600;700&family=Open+Sans:wght@400;600;700&family=Oswald:wght@400;600;700&family=PT+Serif:wght@400;700&family=Playfair+Display:wght@400;600;700;800&family=Plus+Jakarta+Sans:wght@400;600;700;800&family=Poppins:wght@300;400;500;600;700&family=Raleway:wght@400;600;700&family=Roboto:wght@300;400;500;700&family=Source+Sans+3:wght@400;600;700&family=Ubuntu:wght@400;500;700&display=swap">
  <link rel="stylesheet" href="/fonts/custom.css">
  <script src="https://cdn.tailwindcss.com?plugins=forms"></script>
  <script defer src="https://cdn.jsdelivr.net/npm/@alpinejs/collapse@3.14.8/dist/cdn.min.js"></script>
  <script defer src="https://cdn.jsdelivr.net/npm/alpinejs@3.14.8/dist/cdn.min.js"></script>
  <style>
      /* Sidebar unificado estilo Elementor + Mureka (sincronizado con page_builder.html) */
      .builder-sidebar {{
          width: 416px;
          background: #141619;
          border-inline-end: 1px solid #262930;
          font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
          font-size: 13px;
          color: #e2e8f0;
          padding: 16px;
          gap: 18px;
          overflow-x: hidden;
      }}
      .builder-section-label {{
          font-size: 11px;
          font-weight: 700;
          text-transform: uppercase;
          letter-spacing: 0.07em;
          color: #94a3b8;
          margin-bottom: 8px;
      }}
      .editor-meta-card {{
          background: #1b1e23;
          border: 1px solid #2a2e37;
          border-radius: 10px;
          padding: 14px;
      }}
      .editor-field label,
      .builder-gallery-title,
      .builder-field-label {{
          display: block;
          font-size: 12px;
          font-weight: 500;
          color: #cbd5e1;
          margin-bottom: 5px;
      }}
      .builder-sidebar input:not([type="checkbox"]):not([type="range"]):not([type="color"]),
      .builder-sidebar textarea,
      .builder-sidebar select {{
          background-color: #101215;
          color: #f8fafc;
          border: 1px solid #2e333d;
          border-radius: 7px;
          font-size: 13px;
          padding: 7px 10px;
          transition: border-color 0.15s ease, box-shadow 0.15s ease;
      }}
      .builder-sidebar input::placeholder,
      .builder-sidebar textarea::placeholder {{
          color: #64748b;
          opacity: 1;
      }}
      .builder-sidebar input:not([type="checkbox"]):not([type="range"]):not([type="color"]):focus,
      .builder-sidebar textarea:focus,
      .builder-sidebar select:focus {{
          border-color: #38bdf8;
          box-shadow: 0 0 0 1px rgba(56, 189, 248, 0.35);
          outline: none;
      }}
      .admin-select-compact option,
      .builder-sidebar select option {{
          background-color: #0f172a;
          color: #f8fafc;
      }}
      .builder-color-row {{
          display: flex;
          align-items: center;
          gap: 8px;
      }}
      .builder-color-input {{
          width: 38px;
          height: 32px;
          padding: 2px;
          border-radius: 6px;
          border: 1px solid #334155;
          background-color: #020617;
          cursor: pointer;
          flex-shrink: 0;
      }}
      .builder-clear-btn {{
          background: rgba(15, 23, 42, 0.8);
          color: #cbd5e1;
          border: 1px solid #334155;
          border-radius: 6px;
          padding: 4px 8px;
          font-size: 11px;
          cursor: pointer;
          flex-shrink: 0;
      }}
      .builder-clear-btn:hover {{
          border-color: #60a5fa;
          color: #ffffff;
      }}
      .hf-link-row {{
          display: flex;
          align-items: center;
          gap: 6px;
          width: 100%;
          min-width: 0;
      }}
      .hf-link-row input.hf-link-label {{
          flex: 0 0 36%;
          width: 36%;
          min-width: 0;
      }}
      .hf-link-row input.hf-link-url {{
          flex: 1 1 0%;
          width: 0;
          min-width: 0;
      }}
      .hf-link-row button,
      .hf-social-row button {{
          flex-shrink: 0;
      }}
      .hf-social-row {{
          display: flex;
          align-items: center;
          gap: 6px;
          width: 100%;
          min-width: 0;
      }}
      .hf-social-row select {{
          flex: 1 1 0%;
          width: 0;
          min-width: 0;
      }}
    .sr-only-input {{
      position: absolute;
      width: 1px;
      height: 1px;
      padding: 0;
      margin: -1px;
      overflow: hidden;
      clip: rect(0, 0, 0, 0);
      white-space: nowrap;
      border: 0;
    }}
    .builder-picker-row {{
      display: flex;
      align-items: center;
      gap: 6px;
      width: 100%;
    }}
    .builder-picker-row input {{
      flex: 1 1 auto;
      min-width: 0;
    }}
    .builder-picker-btn-img {{
      background: #1e293b;
      border: 1px solid #334155;
      color: #f8fafc;
      border-radius: 7px;
      padding: 6px 10px;
      font-size: 13px;
      cursor: pointer;
      flex-shrink: 0;
      transition: border-color 0.15s ease, background-color 0.15s ease;
    }}
    .builder-picker-btn-img:hover {{
      border-color: #38bdf8;
      background: #263348;
    }}
    .builder-upload-font-btn {{
      width: 100%;
      display: inline-flex;
      align-items: center;
      justify-content: center;
      gap: 8px;
      padding: 9px 12px;
      border-radius: 8px;
      border: 1px dashed rgba(56, 189, 248, 0.55);
      background: rgba(56, 189, 248, 0.08);
      color: #e0f2fe;
      font-size: 12px;
      font-weight: 600;
      cursor: pointer;
      transition: background-color 0.16s ease, border-color 0.16s ease, transform 0.16s ease;
    }}
    .builder-upload-font-btn:hover {{
      background: rgba(56, 189, 248, 0.18);
      border-color: #38bdf8;
      color: #ffffff;
      transform: translateY(-1px);
    }}
    .builder-upload-font-plus {{
      display: inline-flex;
      align-items: center;
      justify-content: center;
      width: 20px;
      height: 20px;
      border-radius: 6px;
      background: #0284c7;
      color: #ffffff;
      font-size: 14px;
      font-weight: 700;
      line-height: 1;
      flex-shrink: 0;
    }}
  </style>
</head>
<body class="editor-page" x-data="hfDesigner()">
  <header class="builder-topbar">
    <div class="editor-topbar-group">
      <a href="/admin/posts" class="editor-back">{t["hf_back_panel"]}</a>
      <span class="editor-brand">{t["hf_brand_title"]}</span>
      <span class="text-[11px] px-2.5 py-0.5 rounded-full bg-sky-500/15 text-sky-300 border border-sky-400/30">
        {t["hf_theme_label"]} <strong x-text="themeTokens.slug || 'default'"></strong>
      </span>
    </div>
    <div class="builder-topbar-controls">
      <select x-model="cfg.accent" class="admin-select-compact">
        <option value="">{t["hf_accent_inherit"]}</option>
        <option value="blue">{t["hf_accent_blue"]}</option>
        <option value="indigo">{t["hf_accent_indigo"]}</option>
        <option value="emerald">{t["hf_accent_emerald"]}</option>
        <option value="rose">{t["hf_accent_rose"]}</option>
        <option value="amber">{t["hf_accent_amber"]}</option>
        <option value="cyan">{t["hf_accent_cyan"]}</option>
        <option value="sky">Acento: Celeste</option>
        <option value="teal">Acento: Verde azulado</option>
        <option value="violet">{t["hf_accent_violet"]}</option>
        <option value="purple">Acento: Morado</option>
        <option value="fuchsia">Acento: Fucsia</option>
        <option value="pink">Acento: Rosado</option>
        <option value="red">Acento: Rojo</option>
        <option value="orange">Acento: Naranja</option>
        <option value="lime">Acento: Lima</option>
        <option value="slate">{t["hf_accent_slate"]}</option>
        <option value="neon_cyan">{t["hf_accent_neon_cyan"]}</option>
        <option value="neon_pink">{t["hf_accent_neon_pink"]}</option>
        <option value="neon_lime">Neón Lima ⚡</option>
        <option value="neon_purple">Neón Morado ⚡</option>
      </select>
      <div class="builder-viewport-toggle">
        <button type="button" @click="viewport = 'desktop'" :class="{{ 'is-active': viewport === 'desktop' }}" class="builder-viewport-btn">{t["hf_viewport_desktop"]}</button>
        <button type="button" @click="viewport = 'mobile'" :class="{{ 'is-active': viewport === 'mobile' }}" class="builder-viewport-btn">{t["hf_viewport_mobile"]}</button>
      </div>
    </div>
    <div class="builder-topbar-controls">
      {lang_select_html}
      <button type="button" @click="submitConfig()" class="btn btn-editor-save">{t["hf_save_global"]}</button>
    </div>
  </header>

  <div class="editor-shell">
    <aside class="builder-sidebar">
      {f"<div style='background:#065f46;color:#ecfdf5;padding:10px 12px;border-radius:8px;font-size:13px;'>{t['hf_saved_banner']}</div>" if saved else ""}

      <div class="grid grid-cols-3 gap-1.5 rounded-xl bg-slate-950/90 p-1 border border-slate-800">
        <button type="button" @click="tab = 'header'" :class="tab === 'header' ? 'bg-sky-600 text-white shadow' : 'text-slate-300 hover:text-white'" class="py-2 rounded-lg text-xs font-bold transition">{t["hf_tab_header"]}</button>
        <button type="button" @click="tab = 'footer'" :class="tab === 'footer' ? 'bg-sky-600 text-white shadow' : 'text-slate-300 hover:text-white'" class="py-2 rounded-lg text-xs font-bold transition">{t["hf_tab_footer"]}</button>
        <button type="button" @click="tab = 'rules'" :class="tab === 'rules' ? 'bg-sky-600 text-white shadow' : 'text-slate-300 hover:text-white'" class="py-2 rounded-lg text-xs font-bold transition">{t["hf_tab_rules"]}</button>
      </div>

      <!-- TAB HEADER -->
      <div x-show="tab === 'header'" class="editor-meta-card">
        <h3 class="builder-section-label" style="margin:0;">{t["hf_header_cfg_title"]}</h3>

        <label class="flex items-center gap-2 text-xs font-semibold text-slate-200">
          <input type="checkbox" x-model="cfg.header.enabled" class="rounded border-slate-600 bg-slate-950 text-sky-500"> {t["hf_header_enable"]}
        </label>
        <label class="flex items-center gap-2 text-xs text-slate-300">
          <input type="checkbox" x-model="cfg.header.sticky" class="rounded border-slate-600 bg-slate-950 text-sky-500"> {t["hf_header_sticky"]}
        </label>
        <label class="flex items-center gap-2 text-xs text-slate-300">
          <input type="checkbox" x-model="cfg.header.glass" class="rounded border-slate-600 bg-slate-950 text-sky-500"> {t["hf_header_glass"]}
        </label>

        <div>
          <label class="builder-field-label">{t["hf_field_brand_title"]}</label>
          <input type="text" x-model="cfg.header.brand">
        </div>

        <div class="grid grid-cols-3 gap-2">
          <div class="col-span-2">
            <label class="builder-field-label">{t["hf_field_logo_url"]}</label>
            <div class="builder-picker-row">
              <input type="text" x-model="cfg.header.logoUrl" placeholder="/uploads/logo.png">
                                <button type="button" @click="openMediaPicker(\'image\', url => cfg.header.logoUrl = url)"
                                        class="builder-picker-btn-img" title="Elegir logo" aria-label="Elegir logo">&#128444;&#65039;</button>
                            </div>
          </div>
          <div>
            <label class="builder-field-label">{t["hf_field_height_px"]}</label>
            <input type="number" min="20" max="160" x-model.number="cfg.header.logoHeight">
          </div>
        </div>
        <div class="border-t border-slate-800 pt-3 space-y-2">
          <div class="flex justify-between items-center">
            <span class="builder-section-label" style="margin:0;">{t["hf_nav_links"]}</span>
            <button type="button" @click="cfg.header.links.push({{label:i18n.hf_new_link_label, url:'/', newTab:false}})" class="text-xs bg-sky-600 hover:bg-sky-500 px-2 py-1 rounded text-white font-semibold">{t["hf_add_link"]}</button>
          </div>
          <template x-for="(lnk, i) in cfg.header.links" :key="i">
            <div class="hf-link-row">
              <input type="text" x-model="lnk.label" :placeholder="i18n.hf_ph_link_text" class="hf-link-label">
              <input type="text" x-model="lnk.url" :placeholder="i18n.hf_ph_link_url" class="hf-link-url">
              <button type="button" @click="cfg.header.links.splice(i, 1)" class="builder-mini-btn builder-mini-btn-danger">{t["hf_btn_remove"]}</button>
            </div>
          </template>
        </div>

        <div class="grid grid-cols-2 gap-2 border-t border-slate-800 pt-3">
          <div>
            <label class="builder-field-label">{t["hf_field_cta_text"]}</label>
            <input type="text" x-model="cfg.header.btnText">
          </div>
          <div>
            <label class="builder-field-label">{t["hf_field_cta_url"]}</label>
            <input type="text" x-model="cfg.header.btnUrl">
          </div>
        </div>

        <div class="border-t border-slate-800 pt-3 space-y-2.5">
          <div>
            <label class="builder-field-label">{t["hf_field_base_theme"]}</label>
            <select x-model="cfg.header.theme">
              <option value="inherit">{t["hf_opt_inherit_theme"]}</option>
              <option value="dark">{t["hf_opt_dark"]}</option>
              <option value="light">{t["hf_opt_light"]}</option>
              <option value="gradient">{t["hf_opt_gradient"]}</option>
            </select>
          </div>

          <div>
            <label class="builder-field-label">{t["hf_field_header_font"]}</label>
            <select x-model="cfg.header.fontFamily">
              <option value="">{t["hf_opt_inherit_theme"]}</option>
              <optgroup label="Tipografías personalizadas (Subidas)" x-show="customFonts.length > 0">
                <template x-for="cf in customFonts" :key="cf.filename">
                  <option :value="'custom:' + cf.family" x-text="cf.family"></option>
                </template>
              </optgroup>
              <optgroup label="Sans-Serif Modernas (Licencia Libre)">
                <option value="Inter">Inter</option>
                <option value="Roboto">Roboto</option>
                <option value="Open Sans">Open Sans</option>
                <option value="Lato">Lato</option>
                <option value="Montserrat">Montserrat</option>
                <option value="Poppins">Poppins</option>
                <option value="Source Sans 3">Source Sans 3</option>
                <option value="Raleway">Raleway</option>
                <option value="Nunito">Nunito</option>
                <option value="Ubuntu">Ubuntu</option>
                <option value="DM Sans">DM Sans</option>
                <option value="Plus Jakarta Sans">Plus Jakarta Sans</option>
              </optgroup>
              <optgroup label="Editorial / Serif (Licencia Libre)">
                <option value="Playfair Display">Playfair Display</option>
                <option value="Merriweather">Merriweather</option>
                <option value="Lora">Lora</option>
                <option value="PT Serif">PT Serif</option>
                <option value="Libre Baskerville">Libre Baskerville</option>
              </optgroup>
              <optgroup label="Display / Títulos y Técnica">
                <option value="Oswald">Oswald</option>
                <option value="Bebas Neue">Bebas Neue</option>
                <option value="JetBrains Mono">JetBrains Mono (Monospace)</option>
              </optgroup>
            </select>
          </div>

          <div>
            <label class="builder-upload-font-btn" title="Subir tipografía (.woff2, .woff, .ttf, .otf)">
              <span class="builder-upload-font-plus">+</span>
              <span x-show="!uploadingFont">Subir fuente (.woff2, .woff, .ttf, .otf)</span>
              <span x-show="uploadingFont">Subiendo tipografía...</span>
              <input type="file" accept=".woff2,.woff,.ttf,.otf" @change="uploadCustomFont($event, cfg.header)" class="sr-only-input">
            </label>
          </div>

          <div>
            <label class="builder-field-label">{t["hf_field_bg_color"]}</label>
            <div class="builder-color-row">
              <input type="color"
                     :value="validHex(cfg.header.bgColor, themeTokens.code_bg || themeTokens.bg_surface || '#020617')"
                     @input="cfg.header.bgColor = $event.target.value"
                     class="builder-color-input">
              <input type="text" x-model="cfg.header.bgColor" :placeholder="i18n.hf_opt_inherit_theme" class="min-w-0 flex-1">
              <button type="button" x-show="cfg.header.bgColor" @click="cfg.header.bgColor = ''" class="builder-clear-btn">{t["hf_btn_clear"]}</button>
            </div>
          </div>

          <div>
            <label class="builder-field-label">{t["hf_field_text_color"]}</label>
            <div class="builder-color-row">
              <input type="color"
                     :value="validHex(cfg.header.textColor, themeTokens.code_fg || themeTokens.text_main || '#f8fafc')"
                     @input="cfg.header.textColor = $event.target.value"
                     class="builder-color-input">
              <input type="text" x-model="cfg.header.textColor" :placeholder="i18n.hf_opt_inherit_theme" class="min-w-0 flex-1">
              <button type="button" x-show="cfg.header.textColor" @click="cfg.header.textColor = ''" class="builder-clear-btn">{t["hf_btn_clear"]}</button>
            </div>
          </div>

          <button type="button" @click="cfg.header.theme = 'inherit'; cfg.header.bgColor = ''; cfg.header.textColor = ''; cfg.header.fontFamily = ''"
                  class="w-full py-1.5 px-2.5 rounded-lg border border-slate-700 hover:border-sky-400 text-xs text-slate-200 transition">
            {t["hf_btn_inherit_all"]}
          </button>
        </div>
      </div>

      <!-- TAB FOOTER -->
      <div x-show="tab === 'footer'" class="editor-meta-card">
        <h3 class="builder-section-label" style="margin:0;">{t["hf_footer_cfg_title"]}</h3>

        <label class="flex items-center gap-2 text-xs font-semibold text-slate-200">
          <input type="checkbox" x-model="cfg.footer.enabled" class="rounded border-slate-600 bg-slate-950 text-sky-500"> {t["hf_footer_enable"]}
        </label>
        <div>
          <label class="builder-field-label">{t["hf_field_brand"]}</label>
          <input type="text" x-model="cfg.footer.brand">
        </div>
        <div class="grid grid-cols-3 gap-2">
          <div class="col-span-2">
            <label class="builder-field-label">{t["hf_field_logo_url"]}</label>
            <div class="builder-picker-row">
                                <input type="text" x-model="cfg.footer.logoUrl" placeholder="/uploads/logo-footer.png">
                                <button type="button" @click="openMediaPicker(\'image\', url => cfg.footer.logoUrl = url)"
                                        class="builder-picker-btn-img" title="Elegir logo" aria-label="Elegir logo">&#128444;&#65039;</button>
                            </div>
          </div>
          <div>
            <label class="builder-field-label">{t["hf_field_height_px"]}</label>
            <input type="number" min="24" max="200" x-model.number="cfg.footer.logoHeight">
          </div>
        </div>
        <div>
          <label class="builder-field-label">{t["hf_field_address"]}</label>
          <textarea rows="2" x-model="cfg.footer.address"></textarea>
        </div>

        <!-- REDES SOCIALES -->
        <div class="border-t border-slate-800 pt-2.5 space-y-2">
          <div class="flex justify-between items-center">
            <span class="builder-section-label" style="margin:0;">{t["hf_socials_title"]}</span>
            <button type="button" @click="addFooterSocial()" class="text-xs bg-sky-600 hover:bg-sky-500 px-2 py-1 rounded text-white font-semibold">{t["hf_add_social"]}</button>
          </div>
          <template x-for="(soc, sIdx) in (cfg.footer.socialLinks || [])" :key="sIdx">
            <div class="rounded-lg bg-slate-950/85 border border-slate-800 p-2 space-y-1.5">
              <div class="hf-social-row">
                <span class="w-7 h-7 rounded-md bg-slate-900 border border-slate-700 flex items-center justify-center text-sky-400 shrink-0"
                      x-html="socialSvg(soc.network, 'w-3.5 h-3.5')"></span>
                <select x-model="soc.network">
                  <template x-for="net in socialCatalog" :key="net.id">
                    <option :value="net.id" x-text="net.label" :selected="net.id === soc.network"></option>
                  </template>
                </select>
                <button type="button" @click="cfg.footer.socialLinks.splice(sIdx, 1)" class="builder-mini-btn builder-mini-btn-danger" title="{t['hf_remove_social_title']}">{t["hf_btn_remove"]}</button>
              </div>
              <input type="text" x-model="soc.url" :placeholder="socialPlaceholder(soc.network)">
            </div>
          </template>
          <p x-show="!(cfg.footer.socialLinks || []).length" class="text-[11px] text-slate-400">
            {t["hf_socials_empty_prefix"]} <strong>{t["hf_add_social"]}</strong> {t["hf_socials_empty_suffix"]}
          </p>
        </div>

        <div class="grid grid-cols-2 gap-2 border-t border-slate-800 pt-2.5">
          <div>
            <label class="builder-field-label">{t["hf_field_legal_title"]}</label>
            <input type="text" x-model="cfg.footer.privacyLabel">
          </div>
          <div>
            <label class="builder-field-label">{t["hf_field_privacy_url"]}</label>
            <input type="text" x-model="cfg.footer.privacyUrl">
          </div>
        </div>
        <div class="border-t border-slate-800 pt-2 space-y-2">
          <div class="flex justify-between items-center">
            <span class="builder-section-label" style="margin:0;">{t["hf_quick_links"]}</span>
            <button type="button" @click="cfg.footer.quickLinks.push({{label:i18n.hf_new_qlink_label, url:'/'}})" class="text-xs bg-sky-600 hover:bg-sky-500 px-2 py-1 rounded text-white font-semibold">{t["hf_add_link"]}</button>
          </div>
          <template x-for="(ql, i) in cfg.footer.quickLinks" :key="i">
            <div class="hf-link-row">
              <input type="text" x-model="ql.label" class="hf-link-label">
              <input type="text" x-model="ql.url" class="hf-link-url">
              <button type="button" @click="cfg.footer.quickLinks.splice(i, 1)" class="builder-mini-btn builder-mini-btn-danger">{t["hf_btn_remove"]}</button>
            </div>
          </template>
        </div>
        <div>
          <label class="builder-field-label">{t["hf_field_contact_info"]}</label>
          <textarea rows="2" x-model="cfg.footer.contactInfo"></textarea>
        </div>
        <div>
          <label class="builder-field-label">{t["hf_field_copyright"]}</label>
          <input type="text" x-model="cfg.footer.copyright">
        </div>
        <div>
          <label class="builder-field-label">Fondo multimedia (Imagen o Video MP4)</label>
          <div class="builder-picker-row">
            <input type="text" x-model="cfg.footer.mediaUrl" placeholder="/uploads/fondo.mp4">
            <button type="button" @click="openMediaPicker('all', url => cfg.footer.mediaUrl = url)"
                    class="builder-picker-btn-img" title="Elegir medio de fondo" aria-label="Elegir medio de fondo">&#128194;</button>
          </div>
        </div>
        <div class="border-t border-slate-800 pt-2 space-y-2.5">
          <div>
            <label class="builder-field-label">{t["hf_field_base_theme"]}</label>
            <select x-model="cfg.footer.theme">
              <option value="inherit">{t["hf_opt_inherit_theme"]}</option>
              <option value="dark">{t["hf_opt_dark"]}</option>
              <option value="light">{t["hf_opt_light"]}</option>
              <option value="gradient">{t["hf_opt_gradient"]}</option>
            </select>
          </div>
          <div>
            <label class="builder-field-label">{t["hf_field_footer_font"]}</label>
            <select x-model="cfg.footer.fontFamily">
              <option value="">{t["hf_opt_inherit_theme"]}</option>
              <optgroup label="Tipografías personalizadas (Subidas)" x-show="customFonts.length > 0">
                <template x-for="cf in customFonts" :key="cf.filename">
                  <option :value="'custom:' + cf.family" x-text="cf.family"></option>
                </template>
              </optgroup>
              <optgroup label="Sans-Serif Modernas (Licencia Libre)">
                <option value="Inter">Inter</option>
                <option value="Roboto">Roboto</option>
                <option value="Open Sans">Open Sans</option>
                <option value="Lato">Lato</option>
                <option value="Montserrat">Montserrat</option>
                <option value="Poppins">Poppins</option>
                <option value="Source Sans 3">Source Sans 3</option>
                <option value="Raleway">Raleway</option>
                <option value="Nunito">Nunito</option>
                <option value="Ubuntu">Ubuntu</option>
                <option value="DM Sans">DM Sans</option>
                <option value="Plus Jakarta Sans">Plus Jakarta Sans</option>
              </optgroup>
              <optgroup label="Editorial / Serif (Licencia Libre)">
                <option value="Playfair Display">Playfair Display</option>
                <option value="Merriweather">Merriweather</option>
                <option value="Lora">Lora</option>
                <option value="PT Serif">PT Serif</option>
                <option value="Libre Baskerville">Libre Baskerville</option>
              </optgroup>
              <optgroup label="Display / Títulos y Técnica">
                <option value="Oswald">Oswald</option>
                <option value="Bebas Neue">Bebas Neue</option>
                <option value="JetBrains Mono">JetBrains Mono (Monospace)</option>
              </optgroup>
            </select>
          </div>

          <div>
            <label class="builder-upload-font-btn" title="Subir tipografía (.woff2, .woff, .ttf, .otf)">
              <span class="builder-upload-font-plus">+</span>
              <span x-show="!uploadingFont">Subir fuente (.woff2, .woff, .ttf, .otf)</span>
              <span x-show="uploadingFont">Subiendo tipografía...</span>
              <input type="file" accept=".woff2,.woff,.ttf,.otf" @change="uploadCustomFont($event, cfg.footer)" class="sr-only-input">
            </label>
          </div>

          <div>
            <label class="builder-field-label">{t["hf_field_bg_color"]}</label>
            <div class="builder-color-row">
              <input type="color"
                     :value="validHex(cfg.footer.bgColor, themeTokens.code_bg || themeTokens.bg_surface || '#020617')"
                     @input="cfg.footer.bgColor = $event.target.value"
                     class="builder-color-input">
              <input type="text" x-model="cfg.footer.bgColor" :placeholder="i18n.hf_opt_inherit_theme" class="min-w-0 flex-1">
              <button type="button" x-show="cfg.footer.bgColor" @click="cfg.footer.bgColor = ''" class="builder-clear-btn">{t["hf_btn_clear"]}</button>
            </div>
          </div>

          <div>
            <label class="builder-field-label">{t["hf_field_text_color"]}</label>
            <div class="builder-color-row">
              <input type="color"
                     :value="validHex(cfg.footer.textColor, themeTokens.code_fg || themeTokens.text_main || '#f8fafc')"
                     @input="cfg.footer.textColor = $event.target.value"
                     class="builder-color-input">
              <input type="text" x-model="cfg.footer.textColor" :placeholder="i18n.hf_opt_inherit_theme" class="min-w-0 flex-1">
              <button type="button" x-show="cfg.footer.textColor" @click="cfg.footer.textColor = ''" class="builder-clear-btn">{t["hf_btn_clear"]}</button>
            </div>
          </div>

          <button type="button" @click="cfg.footer.theme = 'inherit'; cfg.footer.bgColor = ''; cfg.footer.textColor = ''; cfg.footer.fontFamily = ''"
                  class="w-full py-1.5 px-2.5 rounded-lg border border-slate-700 hover:border-sky-400 text-xs text-slate-200 transition">
            {t["hf_btn_inherit_all"]}
          </button>
        </div>
      </div>

      <!-- TAB REGLAS -->
      <div x-show="tab === 'rules'" class="editor-meta-card">
        <h3 class="builder-section-label" style="margin:0;">{t["hf_rules_title"]}</h3>
        <p class="text-xs text-slate-300 leading-relaxed">
          {t["hf_rules_desc"]}
        </p>
        <label class="flex items-center gap-2 text-xs text-slate-200">
          <input type="checkbox" x-model="cfg.autoDisableHeaderOnMenuBuilder" class="rounded border-slate-600 bg-slate-950 text-sky-500">
          {t["hf_auto_disable_header"]}
        </label>
        <div>
          <label class="builder-field-label">{t["hf_exclude_slugs"]}</label>
          <input type="text" x-model="cfg.excludeSlugs" :placeholder="i18n.hf_ph_exclude_slugs">
        </div>
      </div>
    </aside>

    <!-- VISTA PREVIA EN VIVO -->
    <main class="builder-preview-wrap circuit-preview-canvas">
      <div :style="viewport === 'mobile' ? 'max-width:390px;margin:0 auto;' : 'width:100%;'" class="rounded-2xl overflow-hidden shadow-2xl border border-sky-200/90 bg-white/90 backdrop-blur-sm">
        <header
          :class="previewClasses(cfg.header)"
          :style="previewStyle(cfg.header)"
          class="px-6 h-16 flex items-center justify-between border-b border-slate-800/30"
          x-show="cfg.header.enabled">
          <div class="flex items-center gap-2">
            <template x-if="cfg.header.logoUrl">
              <img :src="cfg.header.logoUrl" :style="`height:${{cfg.header.logoHeight}}px`" class="w-auto object-contain">
            </template>
            <template x-if="!cfg.header.logoUrl">
              <span class="font-extrabold text-xl" x-text="cfg.header.brand"></span>
            </template>
          </div>
          <nav class="flex items-center gap-5" x-show="viewport === 'desktop'">
            <template x-for="(lnk, i) in cfg.header.links" :key="i">
              <span class="text-sm font-medium" x-text="lnk.label"></span>
            </template>
          </nav>
          <div x-show="cfg.header.btnText && viewport === 'desktop'">
            <span :class="accentBtnClass()" class="px-4 py-2 rounded-lg text-sm font-semibold" x-text="cfg.header.btnText"></span>
          </div>
        </header>

        <div class="py-24 px-6 text-center bg-slate-100/80 text-slate-600">
          <p class="text-sm uppercase tracking-wider font-semibold">{t["hf_preview_body_title"]}</p>
          <p class="text-xs mt-1">{t["hf_preview_body_desc"]}</p>
        </div>

        <footer
                    :class="previewClasses(cfg.footer)"
                    :style="previewStyle(cfg.footer)"
                    class="relative overflow-hidden py-12 px-6 border-t border-slate-800/30"
                    x-show="cfg.footer.enabled">
                    <template x-if="cfg.footer.mediaUrl && isVideoMedia(cfg.footer.mediaUrl)">
                        <div class="absolute inset-0 overflow-hidden pointer-events-none z-0">
                            <video :src="cfg.footer.mediaUrl" autoplay muted loop playsinline class="w-full h-full object-cover"></video>
                            <div class="absolute inset-0 bg-slate-950/75"></div>
                        </div>
                    </template>
                    <template x-if="cfg.footer.mediaUrl && !isVideoMedia(cfg.footer.mediaUrl)">
                        <div class="absolute inset-0 overflow-hidden pointer-events-none z-0">
                            <img :src="cfg.footer.mediaUrl" alt="" class="w-full h-full object-cover opacity-30">
                        </div>
                    </template>
                    <div class="relative z-10 max-w-5xl mx-auto grid grid-cols-1 md:grid-cols-4 gap-6 text-sm">
                        <div>
                            <template x-if="cfg.footer.logoUrl">
                                <img :src="cfg.footer.logoUrl" :alt="cfg.footer.brand" :style="`height:${{cfg.footer.logoHeight || 96}}px`" class="w-auto object-contain mb-2">
                            </template>
                            <template x-if="!cfg.footer.logoUrl">
                                <div class="font-bold text-lg" x-text="cfg.footer.brand"></div>
                            </template>
              <p class="text-xs opacity-80 mt-2 whitespace-pre-line" x-text="cfg.footer.address"></p>
              <div class="flex flex-wrap gap-2 pt-3" x-show="activeFooterSocials().length > 0">
                <template x-for="(soc, idx) in activeFooterSocials()" :key="idx">
                  <span :title="socialLabel(soc.network)"
                        class="w-8 h-8 rounded-full border border-current/25 inline-flex items-center justify-center opacity-90"
                        x-html="socialSvg(soc.network, 'w-3.5 h-3.5')"></span>
                </template>
              </div>
            </div>
            <div>
              <div class="font-bold" x-text="cfg.footer.privacyLabel"></div>
            </div>
            <div>
              <div class="font-bold mb-1" x-text="i18n.hf_quick_links"></div>
              <ul class="space-y-1 text-xs opacity-80">
                <template x-for="(ql, i) in cfg.footer.quickLinks" :key="i">
                  <li x-text="ql.label"></li>
                </template>
              </ul>
            </div>
            <div>
              <div class="font-bold mb-1" x-text="cfg.footer.contactTitle"></div>
              <p class="text-xs opacity-80 whitespace-pre-line" x-text="cfg.footer.contactInfo"></p>
            </div>
          </div>
          <div class="relative z-10 text-center text-xs opacity-70 mt-8 pt-4 border-t border-current/15" x-text="cfg.footer.copyright"></div>
        </footer>
      </div>
    </main>
  </div>

  <form id="hf-save-form" method="POST" action="/admin/header-footer/save">
    <input type="hidden" name="config_json" id="hf-config-json">
  </form>

  <script id="hf-initial-config" type="application/json">{cfg_json}</script>
  <script id="hf-theme-tokens" type="application/json">{tokens_json}</script>
  <script id="hf-social-catalog" type="application/json">{socials_catalog_json}</script>
  <script id="hf-social-svg" type="application/json">{socials_svg_json}</script>
  <script id="hf-i18n-strings" type="application/json">{i18n_js_json}</script>
  <script>
    const PREVIEW_ACCENT_BTNS = {{
      blue: "bg-blue-600 text-white",
      indigo: "bg-indigo-600 text-white",
      emerald: "bg-emerald-600 text-white",
      rose: "bg-rose-600 text-white",
      amber: "bg-amber-500 text-slate-950",
      cyan: "bg-cyan-600 text-slate-950",
      sky: "bg-sky-600 text-slate-950",
      teal: "bg-teal-600 text-white",
      violet: "bg-violet-600 text-white",
      purple: "bg-purple-600 text-white",
      fuchsia: "bg-fuchsia-600 text-white",
      pink: "bg-pink-600 text-white",
      red: "bg-red-600 text-white",
      orange: "bg-orange-600 text-slate-950",
      lime: "bg-lime-500 text-slate-950",
      slate: "bg-slate-700 text-white",
      neon_cyan: "bg-[#00f5d4] text-slate-950 shadow-[0_0_20px_rgba(0,245,212,0.55)]",
      neon_pink: "bg-[#ff2a85] text-white shadow-[0_0_20px_rgba(255,42,133,0.55)]",
      neon_lime: "bg-[#b8ff2c] text-slate-950 shadow-[0_0_20px_rgba(184,255,44,0.55)]",
      neon_purple: "bg-[#b537f2] text-white shadow-[0_0_20px_rgba(181,55,242,0.55)]",
    }};
    const PREVIEW_ACCENT_GRADS = {{
      blue: "bg-gradient-to-r from-blue-700 via-indigo-800 to-slate-950",
      indigo: "bg-gradient-to-r from-indigo-700 via-purple-800 to-slate-950",
      emerald: "bg-gradient-to-r from-emerald-700 via-teal-800 to-slate-950",
      rose: "bg-gradient-to-r from-rose-700 via-pink-800 to-slate-950",
      amber: "bg-gradient-to-r from-amber-600 via-orange-700 to-slate-950",
      cyan: "bg-gradient-to-r from-cyan-700 via-sky-800 to-slate-950",
      sky: "bg-gradient-to-r from-sky-700 via-blue-800 to-slate-950",
      teal: "bg-gradient-to-r from-teal-700 via-emerald-800 to-slate-950",
      violet: "bg-gradient-to-r from-violet-700 via-fuchsia-800 to-slate-950",
      purple: "bg-gradient-to-r from-purple-700 via-violet-800 to-slate-950",
      fuchsia: "bg-gradient-to-r from-fuchsia-700 via-pink-800 to-slate-950",
      pink: "bg-gradient-to-r from-pink-700 via-rose-800 to-slate-950",
      red: "bg-gradient-to-r from-red-700 via-rose-800 to-slate-950",
      orange: "bg-gradient-to-r from-orange-600 via-amber-700 to-slate-950",
      lime: "bg-gradient-to-r from-lime-600 via-emerald-700 to-slate-950",
      slate: "bg-gradient-to-r from-slate-800 via-zinc-900 to-slate-950",
      neon_cyan: "bg-gradient-to-r from-[#00bbf9] via-[#00f5d4] to-slate-950",
      neon_pink: "bg-gradient-to-r from-[#ff2a85] via-[#a855f7] to-slate-950",
      neon_lime: "bg-gradient-to-r from-[#84cc16] via-[#b8ff2c] to-slate-950",
      neon_purple: "bg-gradient-to-r from-[#7c3aed] via-[#b537f2] to-slate-950",
    }};
    const PREVIEW_FONT_STACKS = {{
      "Inter": "'Inter', sans-serif",
      "Roboto": "'Roboto', sans-serif",
      "Open Sans": "'Open Sans', sans-serif",
      "Lato": "'Lato', sans-serif",
      "Montserrat": "'Montserrat', sans-serif",
      "Poppins": "'Poppins', sans-serif",
      "Source Sans 3": "'Source Sans 3', sans-serif",
      "Raleway": "'Raleway', sans-serif",
      "Nunito": "'Nunito', sans-serif",
      "Ubuntu": "'Ubuntu', sans-serif",
      "DM Sans": "'DM Sans', sans-serif",
      "Plus Jakarta Sans": "'Plus Jakarta Sans', sans-serif",
      "Playfair Display": "'Playfair Display', serif",
      "Merriweather": "'Merriweather', serif",
      "Lora": "'Lora', serif",
      "PT Serif": "'PT Serif', serif",
      "Libre Baskerville": "'Libre Baskerville', serif",
      "Oswald": "'Oswald', sans-serif",
      "Bebas Neue": "'Bebas Neue', sans-serif",
      "JetBrains Mono": "'JetBrains Mono', monospace",
    }};

    function hfDesigner() {{
      const initial = JSON.parse(document.getElementById("hf-initial-config").textContent || "{{}}");
      const tokens = JSON.parse(document.getElementById("hf-theme-tokens").textContent || "{{}}");
      const catalog = JSON.parse(document.getElementById("hf-social-catalog").textContent || "[]");
      const svgPaths = JSON.parse(document.getElementById("hf-social-svg").textContent || "{{}}");
      const i18n = JSON.parse(document.getElementById("hf-i18n-strings").textContent || "{{}}");

      if (!Array.isArray(initial.footer?.socialLinks)) {{
        initial.footer.socialLinks = [];
      }}
      initial.footer.socialLinks.forEach((s) => {{
        if (s && s.network) s.network = String(s.network).trim().toLowerCase();
      }});

      return {{
        tab: "header",
        viewport: "desktop",
        themeTokens: tokens,
        socialCatalog: catalog,
        i18n,
        cfg: initial,
        customFonts: [],
        uploadingFont: false,
        mediaModal: {{ open: false, items: [], filter: "all", uploading: false, onSelect: null }},

        init() {{
          [this.cfg.header?.fontFamily, this.cfg.footer?.fontFamily].forEach((raw) => {{
            if (raw && String(raw).startsWith("custom:")) {{
              const fam = String(raw).slice(7).trim();
              if (fam && !this.customFonts.some((f) => f.family === fam)) {{
                this.customFonts.push({{ family: fam, filename: fam }});
              }}
            }}
          }});
        }},

        async openMediaPicker(filter, callback) {{
          this.mediaModal.filter = filter;
          this.mediaModal.onSelect = callback;
          this.mediaModal.open = true;
          const query = filter === "all" ? "" : `?media_type=${{filter}}`;
          const res = await fetch(`/admin/media/api${{query}}`);
          const data = await res.json();
          this.mediaModal.items = data.items || [];
        }},

        async uploadInModal(event) {{
          const file = event.target.files[0];
          if (!file) return;
          this.mediaModal.uploading = true;
          const fd = new FormData();
          fd.append("file", file);
          const res = await fetch("/admin/media/upload", {{ method: "POST", body: fd }});
          this.mediaModal.uploading = false;
          event.target.value = "";
          if (res.ok) {{
            const uploaded = await res.json();
            this.mediaModal.items.unshift(uploaded);
          }}
        }},

        selectMedia(item) {{
          if (typeof this.mediaModal.onSelect === "function") {{
            this.mediaModal.onSelect(item.url, item.media_type);
          }}
          this.mediaModal.open = false;
        }},

        async uploadCustomFont(event, targetSec) {{
          const file = event?.target?.files?.[0];
          if (!file) return;
          this.uploadingFont = true;
          try {{
            const fd = new FormData();
            fd.append("file", file);
            const res = await fetch("/admin/fonts/upload", {{ method: "POST", body: fd }});
            if (res.ok) {{
              const data = await res.json().catch(() => ({{}}));
              const rawName = data.family || file.name.replace(/\.[^.]+$/, "");
              const cleanName = String(rawName).trim();
              if (cleanName) {{
                if (!this.customFonts.some((f) => f.family === cleanName)) {{
                  this.customFonts.push({{ family: cleanName, filename: data.filename || file.name }});
                }}
                if (targetSec) {{
                  targetSec.fontFamily = "custom:" + cleanName;
                }}
                const customCssLink = document.querySelector('link[href^="/fonts/custom.css"]');
                if (customCssLink) {{
                  customCssLink.href = "/fonts/custom.css?v=" + Date.now();
                }}
              }}
            }}
          }} finally {{
            this.uploadingFont = false;
            if (event && event.target) event.target.value = "";
          }}
        }},
        async changeLang(code) {{
          const fd = new FormData();
          fd.append("lang", code);
          await fetch("/admin/settings/lang", {{ method: "POST", body: fd }});
          const u = new URL(window.location.href);
          u.searchParams.set("lang", code);
          window.location.assign(u.toString());
        }},
        socialSvg(net, sizeCls = "w-4 h-4") {{
          const key = (net || "").trim().toLowerCase();
          const path = svgPaths[key] || '<circle cx="12" cy="12" r="9" fill="none" stroke="currentColor" stroke-width="2"/>';
          return `<svg class="${{sizeCls}}" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">${{path}}</svg>`;
        }},
        socialLabel(net) {{
          const key = (net || "").trim().toLowerCase();
          const found = catalog.find((c) => c.id === key);
          return found ? found.label : key;
        }},
        socialPlaceholder(net) {{
          const key = (net || "").trim().toLowerCase();
          const found = catalog.find((c) => c.id === key);
          return found ? found.placeholder : "https://...";
        }},
        addFooterSocial() {{
          if (!Array.isArray(this.cfg.footer.socialLinks)) this.cfg.footer.socialLinks = [];
          const used = new Set(this.cfg.footer.socialLinks.map((s) => (s.network || "").toLowerCase()));
          const next = catalog.find((c) => !used.has(c.id)) || catalog[0];
          this.cfg.footer.socialLinks.push({{ network: next.id, url: "" }});
        }},
        activeFooterSocials() {{
          return (this.cfg.footer.socialLinks || []).filter((s) => (s.network || "").trim() && (s.url || "").trim());
        }},
        validHex(val, fallback) {{
          const clean = (val || "").trim();
          return /^#[0-9a-fA-F]{{6}}$/.test(clean) ? clean : (fallback || "#020617");
        }},
        resolvedAccent() {{
          return (this.cfg.accent || this.themeTokens.accent || "blue").trim();
        }},
        accentBtnClass() {{
          return PREVIEW_ACCENT_BTNS[this.resolvedAccent()] || PREVIEW_ACCENT_BTNS.blue;
        }},
        previewClasses(sec) {{
          const s = sec || {{}};
          const hasBg = Boolean((s.bgColor || "").trim());
          const hasText = Boolean((s.textColor || "").trim());
          const theme = s.theme || "inherit";
          if (theme === "inherit") return "";
          let bgCls = "";
          if (!hasBg) {{
            if (theme === "light") bgCls = "bg-white";
            else if (theme === "gradient") bgCls = PREVIEW_ACCENT_GRADS[this.resolvedAccent()] || PREVIEW_ACCENT_GRADS.blue;
            else bgCls = "bg-slate-950";
          }}
          let txtCls = "";
          if (!hasText) {{
            txtCls = theme === "light" ? "text-slate-900" : "text-white";
          }}
          return `${{bgCls}} ${{txtCls}}`.trim();
        }},
        previewStyle(sec) {{
          const s = sec || {{}};
          const parts = [];
          const theme = s.theme || "inherit";
          let bg = (s.bgColor || "").trim();
          let txt = (s.textColor || "").trim();
          if (theme === "inherit") {{
            if (!bg) bg = (this.themeTokens.code_bg || this.themeTokens.bg_surface || "#020617").trim();
            if (!txt) txt = (this.themeTokens.code_fg || this.themeTokens.text_main || "#f8fafc").trim();
          }}
          if (bg) parts.push(`background-color:${{bg}}`);
          if (txt) parts.push(`color:${{txt}}`);
          const rawFont = (s.fontFamily || "").trim();
          if (rawFont.startsWith("custom:")) {{
            const customName = rawFont.slice(7).replace(/["']/g, "").trim();
            if (customName) parts.push(`font-family:'${{customName}}', sans-serif`);
          }} else {{
            const resolvedFont = rawFont ? (PREVIEW_FONT_STACKS[rawFont] || rawFont) : (this.themeTokens.font_family || "");
            if (resolvedFont) parts.push(`font-family:${{resolvedFont}}`);
          }}
          return parts.join(";");
        }},
        isVideoMedia(url) {{
            return /\\.(mp4|webm|mov)(\\?.*)?$/i.test(String(url || "").trim());
        }},
        submitConfig() {{
            const input = document.getElementById("hf-config-json");
            const form = document.getElementById("hf-save-form");
            if (input && form) {{
                input.value = JSON.stringify(this.cfg);
                form.submit();
            }}
        }},
      }};
    }}
  </script>
  <!-- Modal Galería Media -->
  <div x-show="mediaModal.open" x-cloak class="builder-modal-backdrop">
    <div @click.outside="mediaModal.open = false" class="builder-modal-card">
      <div class="builder-modal-header">
        <h3 class="builder-modal-title">&#128444;&#65039; {t["media_title"]}</h3>
        <div class="builder-modal-actions">
          <label class="builder-upload-btn">
            <span x-show="!mediaModal.uploading">+ {t["media_btn_upload"]}</span>
            <span x-show="mediaModal.uploading">{t["media_uploading"]}</span>
            <input type="file" accept="image/*,video/*" @change="uploadInModal($event)" class="sr-only-input">
          </label>
          <button type="button" @click="mediaModal.open = false" class="builder-close-btn" aria-label="Close">✕</button>
        </div>
      </div>

      <div class="builder-modal-grid">
        <template x-for="m in mediaModal.items" :key="m.filename">
          <button type="button" @click="selectMedia(m)" class="builder-media-card">
            <div class="builder-media-thumb">
              <template x-if="m.media_type === 'image'">
                <img :src="m.url" :alt="m.filename">
              </template>
              <template x-if="m.media_type === 'video'">
                <video :src="m.url" muted preload="metadata"></video>
              </template>
            </div>
            <div class="builder-media-name" x-text="m.filename"></div>
          </button>
        </template>
        <p x-show="mediaModal.items.length === 0" class="builder-media-empty">
          {t["media_empty"]}
        </p>
      </div>
    </div>
  </div>
</body>
</html>"""

        return HTMLResponse(content=designer_html)

    @app.post("/admin/header-footer/save", dependencies=[Depends(get_current_admin)])
    async def save_header_footer_config(config_json: str = Form("{}")):
        try:
            parsed = json.loads(config_json)
        except json.JSONDecodeError:
            parsed = {}
        await _save_config(parsed)
        return RedirectResponse(url="/admin/header-footer?saved=1", status_code=303)


def on_activate() -> None:
    global _PLUGIN_ENABLED
    _ensure_plugin_locales(force=True)
    _PLUGIN_ENABLED = True
    logger.info(_("hf_log_activated"))


def on_deactivate() -> None:
    global _PLUGIN_ENABLED
    _PLUGIN_ENABLED = False
    logger.info(_("hf_log_deactivated"))


def register(app: FastAPI) -> None:
    """Punto de entrada estándar llamado por PluginManager al activar el plugin."""
    _ensure_plugin_locales(force=True)
    if not getattr(app, "_hf_builder_routes_added", False):
        register_routes(app)
        app._hf_builder_routes_added = True


def _bootstrap() -> None:
    _ensure_plugin_locales()
    if not getattr(hooks, "_hf_builder_hooks_added", False):
        hooks._hf_builder_hooks_added = True
        hooks.add_action("admin_tools_submenu", _render_tools_submenu_item, priority=10)
        hooks.add_filter("the_post_data", _inject_global_header_footer, priority=10)

    for mod_name in ("__main__", "main"):
        mod = sys.modules.get(mod_name)
        app_instance = getattr(mod, "app", None)
        if isinstance(app_instance, FastAPI) and not getattr(app_instance, "_hf_builder_routes_added", False):
            register_routes(app_instance)
            app_instance._hf_builder_routes_added = True
            break


_bootstrap()
