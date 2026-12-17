# content/plugins/menu_builder/main.py
import html
import json
import re
import sys
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from core.db import AsyncSessionLocal
from core.hooks import hooks
from core.i18n import _, translator
from core.logger import get_logger
from core.models import Option
from core.security import get_current_admin
from core.themes import theme_manager
from core.admin import admin_templates as _ref_admin_templates

logger = get_logger("MenuBuilder")

__plugin_meta__ = {
    "name": "Menu Builder",
    "version": "1.3.1",
    "author": "PyCMS",
    "description": _("mb_plugin_desc"),
    "settings_url": "/admin/menu-builder",
}

OPT_MENU_CONFIG = "plugin_menu_builder_config"
_PLUGIN_ENABLED: bool = False
_CACHED_MENU_CONFIG: dict[str, Any] | None = None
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
    """Registra los JSON de locales/ del plugin en el traductor global."""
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



def _render_social_svg(network: str, size_cls: str = "w-3.5 h-3.5") -> str:
    key = (network or "").strip().lower()
    if key in ("x (twitter)", "twitter"):
        key = "x"
    inner = SOCIAL_SVG_PATHS.get(
        key,
        '<circle cx="12" cy="12" r="9" fill="none" stroke="currentColor" stroke-width="2"/><path d="M3.6 9h16.8M3.6 15h16.8M12 3a14 14 0 0 1 0 18M12 3a14 14 0 0 0 0 18" fill="none" stroke="currentColor" stroke-width="1.6"/>',
    )
    return f'<svg class="{size_cls}" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">{inner}</svg>'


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


def get_default_menu_config() -> dict[str, Any]:
    return {
        "enabled": True,
        "injectGlobal": True,
        "excludeSlugs": "install",
        "brand": "PyCMS",
        "logoUrl": "",
        "logoHeight": 28,
        "surfaceBg": "",
        "surfaceText": "",
        "fontFamily": "",
        "glassEnabled": True,
        "glassOpacity": 0.68,
        "glassBlur": 16,
        "ctaText": "Login",
        "ctaUrl": "/login",
        "ctaNewTab": False,
        "showDropdownSocials": True,
        "socialLinks": [
            {"network": "github", "url": "https://github.com"},
            {"network": "youtube", "url": "https://youtube.com"},
            {"network": "linkedin", "url": "https://linkedin.com"},
            {"network": "x", "url": "https://x.com"},
        ],
        "items": [
            {
                "label": "PyCMS",
                "url": "#pycms",
                "arrow": "chevron",
                "newTab": False,
                "columns": [
                    {
                        "title": _("mb_default_col_platform"),
                        "cards": [
                            {
                                "icon": "⚡",
                                "title": _("mb_default_card_arch_title"),
                                "subtitle": _("mb_default_card_arch_sub"),
                                "url": "/pycms/arquitectura",
                                "badge": "",
                            },
                            {
                                "icon": "🧩",
                                "title": _("mb_default_card_plugins_title"),
                                "subtitle": _("mb_default_card_plugins_sub"),
                                "url": "/pycms/plugins",
                                "badge": "",
                            },
                            {
                                "icon": "🎨",
                                "title": _("mb_default_card_themes_title"),
                                "subtitle": _("mb_default_card_themes_sub"),
                                "url": "/pycms/temas",
                                "badge": "",
                            },
                        ],
                    },
                    {
                        "title": _("mb_default_col_dev"),
                        "cards": [
                            {
                                "icon": "🐍",
                                "title": _("mb_default_card_py_title"),
                                "subtitle": _("mb_default_card_py_sub"),
                                "url": "/desarrollo/python",
                                "badge": "",
                            },
                            {
                                "icon": "🌐",
                                "title": _("mb_default_card_web_title"),
                                "subtitle": _("mb_default_card_web_sub"),
                                "url": "/desarrollo/arquitectura-web",
                                "badge": "",
                            },
                            {
                                "icon": "🐳",
                                "title": _("mb_default_card_devops_title"),
                                "subtitle": _("mb_default_card_devops_sub"),
                                "url": "/desarrollo/devops",
                                "badge": "",
                            },
                            {
                                "icon": "🤖",
                                "title": _("mb_default_card_ai_title"),
                                "subtitle": _("mb_default_card_ai_sub"),
                                "url": "/desarrollo/ia",
                                "badge": _("mb_default_badge_new"),
                            },
                        ],
                    },
                    {
                        "title": _("mb_default_col_oss"),
                        "cards": [
                            {
                                "icon": "🔓",
                                "title": _("mb_default_card_oss_title"),
                                "subtitle": _("mb_default_card_oss_sub"),
                                "url": "/open-source/licencias",
                                "badge": "",
                            },
                            {
                                "icon": "🤝",
                                "title": _("mb_default_card_contrib_title"),
                                "subtitle": _("mb_default_card_contrib_sub"),
                                "url": "/open-source/contribuir",
                                "badge": "",
                            },
                        ],
                    },
                ],
            },
            {
                "label": _("mb_default_item_eco"),
                "url": "/ecosistema",
                "arrow": "chevron",
                "newTab": False,
                "columns": [
                    {
                        "title": _("mb_default_col_eco"),
                        "cards": [
                            {
                                "icon": "🔌",
                                "title": _("mb_default_card_dir_title"),
                                "subtitle": _("mb_default_card_dir_sub"),
                                "url": "/ecosistema/plugins",
                                "badge": "",
                            },
                            {
                                "icon": "🛠️",
                                "title": _("mb_default_card_cli_title"),
                                "subtitle": _("mb_default_card_cli_sub"),
                                "url": "/ecosistema/cli",
                                "badge": "",
                            },
                        ],
                    }
                ],
            },
            {
                "label": _("mb_default_item_docs"),
                "url": "/documentacion",
                "arrow": "none",
                "newTab": False,
                "columns": [],
            },
            {
                "label": _("mb_default_item_community"),
                "url": "/comunidad",
                "arrow": "chevron",
                "newTab": False,
                "columns": [
                    {
                        "title": _("mb_default_col_open_proj"),
                        "cards": [
                            {
                                "icon": "📄",
                                "title": _("mb_default_card_about_title"),
                                "subtitle": _("mb_default_card_about_sub"),
                                "url": "/nosotros",
                                "badge": "",
                            },
                            {
                                "icon": "📰",
                                "title": _("mb_default_card_blog_title"),
                                "subtitle": _("mb_default_card_blog_sub"),
                                "url": "/blog",
                                "badge": "",
                            },
                        ],
                    }
                ],
            },
            {
                "label": _("mb_default_item_support"),
                "url": "/soporte",
                "arrow": "chevron",
                "newTab": False,
                "columns": [
                    {
                        "title": _("mb_default_col_help"),
                        "cards": [
                            {
                                "icon": "❓",
                                "title": _("mb_default_card_faq_title"),
                                "subtitle": _("mb_default_card_faq_sub"),
                                "url": "/faq",
                                "badge": "",
                            },
                            {
                                "icon": "💬",
                                "title": _("mb_default_card_contact_title"),
                                "subtitle": _("mb_default_card_contact_sub"),
                                "url": "/contacto",
                                "badge": "",
                            },
                        ],
                    }
                ],
            },
            {
                "label": _("mb_default_item_repo"),
                "url": "https://github.com/DevSACO/PyCMS",
                "arrow": "arrow",
                "newTab": True,
                "columns": [],
            },
        ],
    }


DEFAULT_MENU_CONFIG: dict[str, Any] = get_default_menu_config()


def _merge_menu_config(raw: dict[str, Any] | None) -> dict[str, Any]:
    cfg = json.loads(json.dumps(get_default_menu_config()))
    if not isinstance(raw, dict):
        return cfg
    for key in (
        "enabled",
        "injectGlobal",
        "excludeSlugs",
        "brand",
        "logoUrl",
        "logoHeight",
        "surfaceBg",
        "surfaceText",
        "fontFamily",
        "glassEnabled",
        "glassOpacity",
        "glassBlur",
        "ctaText",
        "ctaUrl",
        "ctaNewTab",
        "showDropdownSocials",
    ):
        if key in raw:
            cfg[key] = raw[key]
    if isinstance(raw.get("items"), list):
        cfg["items"] = raw["items"]
    if isinstance(raw.get("socialLinks"), list):
        norm_socials: list[dict[str, str]] = []
        for s in raw["socialLinks"]:
            if isinstance(s, dict):
                net = str(s.get("network") or "").strip().lower()
                if net in ("x (twitter)", "twitter"):
                    net = "x"
                if net:
                    norm_socials.append({"network": net, "url": str(s.get("url") or "").strip()})
        cfg["socialLinks"] = norm_socials
    return cfg


async def _load_menu_config() -> dict[str, Any]:
    global _CACHED_MENU_CONFIG
    if _CACHED_MENU_CONFIG is not None:
        return _CACHED_MENU_CONFIG
    async with AsyncSessionLocal() as session:
        opt = await session.get(Option, OPT_MENU_CONFIG)
        if opt and opt.value:
            try:
                _CACHED_MENU_CONFIG = _merge_menu_config(json.loads(opt.value))
                return _CACHED_MENU_CONFIG
            except json.JSONDecodeError:
                pass
    _CACHED_MENU_CONFIG = _merge_menu_config(None)
    return _CACHED_MENU_CONFIG


async def _save_menu_config(new_cfg: dict[str, Any]) -> None:
    global _CACHED_MENU_CONFIG
    merged = _merge_menu_config(new_cfg)
    async with AsyncSessionLocal() as session:
        opt = await session.get(Option, OPT_MENU_CONFIG)
        if opt:
            opt.value = json.dumps(merged, ensure_ascii=False)
        else:
            session.add(Option(key=OPT_MENU_CONFIG, value=json.dumps(merged, ensure_ascii=False)))
        await session.commit()
    _CACHED_MENU_CONFIG = merged


def _hex_to_rgb(hex_color: str, fallback: tuple[int, int, int] = (22, 23, 24)) -> tuple[int, int, int]:
    raw = (hex_color or "").strip().lstrip("#")
    if len(raw) == 3:
        raw = "".join(ch * 2 for ch in raw)
    if len(raw) != 6:
        return fallback
    try:
        return (int(raw[0:2], 16), int(raw[2:4], 16), int(raw[4:6], 16))
    except ValueError:
        return fallback


def _resolve_menu_theme_defaults(cfg: dict[str, Any]) -> tuple[str, str, str]:
    tokens = theme_manager.get_active_theme_tokens() if hasattr(theme_manager, "get_active_theme_tokens") else {}
    default_bg = tokens.get("bg_surface") or tokens.get("bg_page") or "#161718"
    default_fg = tokens.get("code_fg") or tokens.get("text_main") or "#f3f4f6"
    default_font = tokens.get("font_family") or ""

    surface_bg = str(cfg.get("surfaceBg") or "").strip() or default_bg
    surface_txt = str(cfg.get("surfaceText") or "").strip() or default_fg
    raw_font = str(cfg.get("fontFamily") or "").strip()
    if raw_font.startswith("custom:"):
        custom_name = raw_font[7:].replace('"', "").replace("'", "").strip()
        font_family = f"'{custom_name}', sans-serif" if custom_name else default_font
    elif raw_font:
        font_family = FONT_STACKS.get(raw_font, raw_font)
    else:
        font_family = default_font
    return surface_bg, surface_txt, font_family


def _surface_inline_style(cfg: dict[str, Any]) -> str:
    surface_bg, surface_txt, font_family = _resolve_menu_theme_defaults(cfg)
    glass_enabled = bool(cfg.get("glassEnabled", False))
    try:
        opacity = float(cfg.get("glassOpacity", 0.68))
    except (TypeError, ValueError):
        opacity = 0.68
    opacity = max(0.20, min(0.95, opacity))

    try:
        blur = int(cfg.get("glassBlur", 16))
    except (TypeError, ValueError):
        blur = 16
    blur = max(4, min(32, blur))

    if glass_enabled:
        r, g, b = _hex_to_rgb(surface_bg)
        bg_css = f"rgba({r}, {g}, {b}, {opacity:.2f})"
        blur_css = (
            f"backdrop-filter:blur({blur}px) saturate(160%);"
            f"-webkit-backdrop-filter:blur({blur}px) saturate(160%);"
        )
    else:
        bg_css = surface_bg
        blur_css = ""

    font_css = f"font-family:{html.escape(font_family, quote=True)};" if font_family else ""

    return (
        f"background-color:{html.escape(bg_css, quote=True)};"
        f"color:{html.escape(surface_txt, quote=True)};"
        f"{font_css}"
        f"{html.escape(blur_css, quote=True)}"
    )


def render_capsule_menu(cfg: dict[str, Any]) -> str:
    if not cfg.get("enabled", True):
        return ""

    surface_style = _surface_inline_style(cfg)
    brand = html.escape(str(cfg.get("brand") or "PyCMS"))
    logo_url = str(cfg.get("logoUrl") or "").strip()
    logo_h = max(20, min(90, int(cfg.get("logoHeight") or 28)))

    brand_html = (
        f'<img src="{html.escape(logo_url, quote=True)}" alt="{brand}" style="height:{logo_h}px;" class="w-auto object-contain">'
        if logo_url
        else f'<span class="text-xl md:text-2xl font-bold tracking-tight text-inherit">{brand}</span>'
    )

    cta_text = html.escape(str(cfg.get("ctaText") or "").strip())
    cta_url = html.escape(str(cfg.get("ctaUrl") or "#").strip(), quote=True)
    cta_target = ' target="_blank" rel="noopener"' if cfg.get("ctaNewTab") else ""
    cta_desktop = (
        f'<a href="{cta_url}"{cta_target} class="px-5 py-2 rounded-full text-xs md:text-sm font-medium border border-current/25 hover:border-white/75 text-inherit transition whitespace-nowrap">{cta_text}</a>'
        if cta_text
        else ""
    )
    cta_mobile = (
        f'<a href="{cta_url}"{cta_target} class="mt-2 block w-full text-center px-4 py-2.5 rounded-full text-sm font-medium border border-current/25 hover:border-white/75 text-inherit transition">{cta_text}</a>'
        if cta_text
        else ""
    )

    socials_html = ""
    if cfg.get("showDropdownSocials", True):
        s_items = []
        for s in cfg.get("socialLinks") or []:
            net = str(s.get("network") or "").strip().lower()
            url = str(s.get("url") or "").strip()
            if net and url:
                label = html.escape(SOCIAL_LABELS_MAP.get(net, net.capitalize()), quote=True)
                svg_icon = _render_social_svg(net, "w-3.5 h-3.5")
                s_items.append(
                    f'<a href="{html.escape(url, quote=True)}" target="_blank" rel="noopener" '
                    f'aria-label="{label}" title="{label}" '
                    f'class="w-8 h-8 rounded-full border border-white/25 hover:border-white/70 hover:bg-white/10 inline-flex items-center justify-center text-inherit transition">'
                    f'{svg_icon}</a>'
                )
        if s_items:
            socials_html = f'<div class="flex flex-wrap items-center justify-end gap-2.5 pt-4 mt-4 border-t border-white/10">{"".join(s_items)}</div>'

    items = cfg.get("items") or []
    nav_buttons_html = []
    panels_html = []
    mobile_items_html = []

    for idx, it in enumerate(items):
        lbl = html.escape(str(it.get("label") or "").strip())
        url = html.escape(str(it.get("url") or "#").strip(), quote=True)
        arrow = str(it.get("arrow") or "chevron")
        new_tab = bool(it.get("newTab"))
        target_attr = ' target="_blank" rel="noopener"' if new_tab else ""
        cols = it.get("columns") or []
        has_mega = len(cols) > 0

        arrow_svg = ""
        if arrow == "chevron":
            arrow_svg = (
                f'<svg :class="openIdx === {idx} ? \'rotate-180\' : \'\'" '
                f'class="w-3.5 h-3.5 transition-transform duration-200 opacity-80" viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.8">'
                f'<path d="M5 7.5L10 12.5L15 7.5" stroke-linecap="round" stroke-linejoin="round"/></svg>'
            )
        elif arrow == "arrow":
            arrow_svg = (
                '<svg class="w-3.5 h-3.5 opacity-80" viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.8">'
                '<path d="M4 10H16M11.5 5.5L16 10L11.5 14.5" stroke-linecap="round" stroke-linejoin="round"/></svg>'
            )

        if has_mega:
            nav_buttons_html.append(
                f'<button type="button" @click="toggleMega({idx})" '
                f':class="openIdx === {idx} ? \'text-sky-400\' : \'opacity-90 hover:opacity-100\'" '
                f'class="inline-flex items-center gap-1 text-xs lg:text-sm font-medium text-inherit transition cursor-pointer whitespace-nowrap">'
                f'<span>{lbl}</span>{arrow_svg}</button>'
            )
        else:
            nav_buttons_html.append(
                f'<a href="{url}"{target_attr} @click="openIdx = null" '
                f'class="inline-flex items-center gap-1 text-xs lg:text-sm font-medium opacity-90 hover:opacity-100 text-inherit transition whitespace-nowrap">'
                f'<span>{lbl}</span>{arrow_svg}</a>'
            )

        if has_mega:
            col_blocks = []
            for col in cols:
                c_title = html.escape(str(col.get("title") or "").strip())
                card_blocks = []
                for card in col.get("cards") or []:
                    c_icon = html.escape(str(card.get("icon") or "•").strip())
                    c_h = html.escape(str(card.get("title") or "").strip())
                    c_sub = html.escape(str(card.get("subtitle") or "").strip())
                    c_url = html.escape(str(card.get("url") or "#").strip(), quote=True)
                    c_badge = html.escape(str(card.get("badge") or "").strip())
                    badge_el = (
                        f'<span class="px-2 py-0.5 text-[10px] font-semibold rounded bg-sky-500/20 text-sky-300 border border-sky-400/30">{c_badge}</span>'
                        if c_badge
                        else ""
                    )
                    sub_el = (
                        f'<span class="block text-xs opacity-65 mt-0.5 leading-snug">{c_sub}</span>'
                        if c_sub
                        else ""
                    )
                    card_blocks.append(
                        f'<a href="{c_url}" @click="openIdx = null" class="group flex items-start gap-3 p-2.5 rounded-xl hover:bg-white/5 transition">'
                        f'<span class="w-7 h-7 rounded-lg bg-white/10 flex items-center justify-center text-sm shrink-0 mt-0.5">{c_icon}</span>'
                        f'<span class="min-w-0 flex-1">'
                        f'<span class="flex items-center gap-2 flex-wrap">'
                        f'<span class="text-xs md:text-sm font-semibold text-inherit group-hover:text-sky-300 transition">{c_h}</span>'
                        f'{badge_el}'
                        f'</span>'
                        f'{sub_el}'
                        f'</span></a>'
                    )
                title_el = (
                    f'<h3 class="text-xs font-semibold opacity-70 px-2.5">{c_title}</h3>'
                    if c_title
                    else ""
                )
                col_blocks.append(
                    f'<div class="space-y-2.5">'
                    f'{title_el}'
                    f'<div class="space-y-1">{"".join(card_blocks)}</div>'
                    f'</div>'
                )

            col_count = max(1, min(4, len(col_blocks)))
            grid_cls = {
                1: "grid-cols-1",
                2: "grid-cols-1 md:grid-cols-2",
                3: "grid-cols-1 md:grid-cols-3",
                4: "grid-cols-1 sm:grid-cols-2 lg:grid-cols-4",
            }[col_count]

            panels_html.append(
                f'<div x-show="openIdx === {idx}" x-cloak '
                f'x-transition:enter="pycms-mega-enter" '
                f'x-transition:enter-start="pycms-mega-enter-start" '
                f'x-transition:enter-end="pycms-mega-enter-end" '
                f'x-transition:leave="pycms-mega-leave" '
                f'x-transition:leave-start="pycms-mega-leave-start" '
                f'x-transition:leave-end="pycms-mega-leave-end" '
                f'style="{surface_style}" '
                f'class="pycms-mega-panel mt-2.5 rounded-3xl border border-current/15 shadow-2xl p-6 md:p-8">'
                f'<div class="relative z-10 grid {grid_cls} gap-6 md:gap-8">{"".join(col_blocks)}</div>'
                f'<div class="relative z-10">{socials_html}</div>'
                f'</div>'
            )

        if has_mega:
            sub_links = []
            for col in cols:
                for card in col.get("cards") or []:
                    c_h = html.escape(str(card.get("title") or "").strip())
                    c_url = html.escape(str(card.get("url") or "#").strip(), quote=True)
                    if c_h:
                        sub_links.append(f'<a href="{c_url}" class="block py-1.5 pl-4 text-xs opacity-80 hover:opacity-100 text-inherit">{c_h}</a>')
            mobile_items_html.append(
                f'<div class="border-b border-white/10 pb-2">'
                f'<div class="py-1.5 text-sm font-semibold text-inherit">{lbl}</div>'
                f'{"".join(sub_links)}'
                f'</div>'
            )
        else:
            mobile_items_html.append(
                f'<a href="{url}"{target_attr} class="block py-2 border-b border-white/10 text-sm font-medium text-inherit">{lbl}</a>'
            )

    open_menu_aria = html.escape(_("mb_open_menu_aria"), quote=True)

    capsule_css = """<style>
[data-pycms-menu="capsule"] [x-cloak] { display: none !important; }
[data-pycms-menu="capsule"] .pycms-mega-panel {
  position: relative;
  overflow: hidden;
  transform-origin: top center;
  will-change: transform, opacity, filter;
}
[data-pycms-menu="capsule"] .pycms-mega-panel::before {
  content: "";
  position: absolute;
  inset: 0;
  pointer-events: none;
  z-index: 1;
  opacity: 0.08;
  mix-blend-mode: overlay;
  background-image: url("data:image/svg+xml,%3Csvg xmlns=\'http://www.w3.org/2000/svg\' width=\'140\' height=\'140\' viewBox=\'0 0 140 140\'%3E%3Cfilter id=\'n\'%3E%3CfeTurbulence type=\'fractalNoise\' baseFrequency=\'0.85\' numOctaves=\'3\' stitchTiles=\'stitch\'/%3E%3C/filter%3E%3Crect width=\'140\' height=\'140\' filter=\'url(%23n)\' opacity=\'0.9\'/%3E%3C/svg%3E");
  background-repeat: repeat;
  background-size: 140px 140px;
}
.pycms-mega-enter {
  transition: opacity 260ms cubic-bezier(0.16, 1, 0.3, 1),
              transform 280ms cubic-bezier(0.16, 1, 0.3, 1),
              filter 260ms cubic-bezier(0.16, 1, 0.3, 1);
}
.pycms-mega-enter-start {
  opacity: 0;
  transform: translateY(-12px) scale(0.985);
  filter: blur(8px);
}
.pycms-mega-enter-end {
  opacity: 1;
  transform: translateY(0) scale(1);
  filter: blur(0);
}
.pycms-mega-leave {
  transition: opacity 170ms cubic-bezier(0.4, 0, 1, 1),
              transform 180ms cubic-bezier(0.4, 0, 1, 1),
              filter 170ms cubic-bezier(0.4, 0, 1, 1);
}
.pycms-mega-leave-start {
  opacity: 1;
  transform: translateY(0) scale(1);
  filter: blur(0);
}
.pycms-mega-leave-end {
  opacity: 0;
  transform: translateY(-8px) scale(0.99);
  filter: blur(6px);
}
</style>
"""
    return capsule_css + f"""
<header data-pycms-menu="capsule"
        x-data="{{ openIdx: null, mobileOpen: false, toggleMega(i) {{ this.openIdx = this.openIdx === i ? null : i; }} }}"
        @click.outside="openIdx = null"
        @keydown.escape.window="openIdx = null; mobileOpen = false"
        class="fixed top-0 left-0 right-0 w-full max-w-full z-40 px-3 md:px-6 pt-3 pb-2 pointer-events-none box-border">
  <div class="w-full max-w-6xl mx-auto pointer-events-auto min-w-0">
    <div style="{surface_style}"
         class="w-full min-w-0 rounded-full border border-current/15 shadow-xl px-4 md:px-7 h-14 md:h-16 flex items-center justify-between gap-3">
      <a href="/" @click="openIdx = null" class="flex items-center gap-2 text-inherit shrink-0">{brand_html}</a>
      <nav class="hidden md:flex items-center gap-5 lg:gap-7 overflow-x-auto no-scrollbar">{"".join(nav_buttons_html)}</nav>
      <div class="hidden md:flex items-center shrink-0">{cta_desktop}</div>
      <button type="button" @click="mobileOpen = !mobileOpen"
              class="md:hidden p-2 rounded-full border border-white/20 text-sm text-inherit"
              aria-label="{open_menu_aria}">☰</button>
    </div>

    <div class="hidden md:block">{"".join(panels_html)}</div>

    <div x-show="mobileOpen" x-collapse
         style="{surface_style}"
         class="md:hidden mt-2 rounded-3xl border border-current/15 shadow-2xl p-5 space-y-1">
      {"".join(mobile_items_html)}
      {cta_mobile}
    </div>
  </div>
</header>""".strip()


def _strip_existing_header(content_html: str) -> str:
    return re.sub(r"<header\b[^>]*>.*?</header>", "", content_html, count=1, flags=re.IGNORECASE | re.DOTALL).strip()


def _inject_menu_in_post(post_data: Any) -> Any:
    if not _PLUGIN_ENABLED or not isinstance(post_data, dict):
        return post_data
    cfg = _CACHED_MENU_CONFIG or _merge_menu_config(None)
    if not cfg.get("enabled", True) or not cfg.get("injectGlobal", True):
        return post_data

    slug = str(post_data.get("slug") or "").strip().lower()
    excluded = {s.strip().lower() for s in str(cfg.get("excludeSlugs") or "").split(",") if s.strip()}
    if slug in excluded:
        return post_data

    menu_html = render_capsule_menu(cfg)
    if not menu_html:
        return post_data

    raw_content = str(post_data.get("content") or "")
    cleaned_body = _strip_existing_header(raw_content)
    updated = dict(post_data)
    updated["content"] = f"{menu_html}\n{cleaned_body}".strip()
    return updated


def _render_tools_submenu_item(_request=None) -> str:
    if not _PLUGIN_ENABLED:
        return ""
    title = html.escape(_("mb_menu_title"))
    return f'<li><a href="/admin/menu-builder"><svg class="nav-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="9"/><polygon points="16.24 7.76 14.12 14.12 7.76 16.24 9.88 9.88 16.24 7.76"/></svg> {title}</a></li>'


def _build_alpine_template_expr(tpl: str, placeholder: str, js_expr: str) -> str:
    """Construye de forma segura una expresión x-text válida para Alpine.js."""
    raw_tpl = str(tpl or "")
    if placeholder in raw_tpl:
        before, after = raw_tpl.split(placeholder, 1)
        parts: list[str] = []
        if before:
            parts.append(json.dumps(before, ensure_ascii=False))
        parts.append(f"({js_expr})")
        if after:
            parts.append(json.dumps(after, ensure_ascii=False))
        expr = " + ".join(parts) if parts else "''"
    else:
        expr = json.dumps(raw_tpl, ensure_ascii=False)
    return html.escape(expr, quote=True)


def safe_json_for_script(data) -> str:
    return json.dumps(data, ensure_ascii=False).replace("</", "<\\/")


def register_routes(app: FastAPI) -> None:
    templates = Jinja2Templates(directory="core/admin/templates")
    templates.env.globals.update(
        {k: v for k, v in _ref_admin_templates.env.globals.items() if k not in templates.env.globals}
    )
    templates.env.globals["_"] = _
    templates.env.globals["get_lang"] = translator.get_lang
    templates.env.globals["hooks"] = hooks

    @app.get("/admin/menu-builder", response_class=HTMLResponse, dependencies=[Depends(get_current_admin)])
    async def menu_builder_page(request: Request):
        _ensure_plugin_locales()
        lang_code = (translator.get_lang() or "es").lower()
        text_dir = "rtl" if lang_code in RTL_LANGS else "ltr"
        cfg = await _load_menu_config()
        saved = request.query_params.get("saved") == "1"
        cfg_json = safe_json_for_script(cfg)
        tokens = theme_manager.get_active_theme_tokens() if hasattr(theme_manager, "get_active_theme_tokens") else {"slug": "default"}
        tokens_json = safe_json_for_script(tokens)
        socials_catalog_json = safe_json_for_script(SOCIAL_NETWORKS_20)
        socials_svg_json = safe_json_for_script(SOCIAL_SVG_PATHS)
        lang_options = []
        for code in translator.available_languages:
            selected_attr = " selected" if lang_code == code else ""
            label = html.escape(translator.get_lang_name(code))
            lang_options.append(
                f'<option value="{html.escape(code, quote=True)}"{selected_attr}>🌐 {label}</option>'
            )
        lang_select_html = f"""
        <select aria-label="Language" @change="changeLang($event.target.value)" class="admin-select-compact">
            {''.join(lang_options)}
        </select>"""

        i18n_js = {
            "defaultItemLabel": _("mb_default_item_label"),
            "newLinkLabel": _("mb_new_link_label"),
            "newLinkUrl": _("mb_new_link_url"),
            "defaultColTitle": _("mb_default_col_title"),
            "defaultCardTitle": _("mb_default_card_title"),
            "newCardTitle": _("mb_new_card_title"),
            "defaultCardSub": _("mb_default_card_subtitle"),
        }
        i18n_js_json = safe_json_for_script(i18n_js)

        page_title = html.escape(_("mb_menu_title"))
        back_panel = html.escape(_("mb_back_panel"))
        theme_label_prefix = html.escape(_("mb_theme_badge", theme="").replace(": ", "").replace("{theme}", "").strip() or _("mb_theme_badge", theme=""))
        viewport_desktop = html.escape(_("mb_viewport_desktop"))
        viewport_mobile = html.escape(_("mb_viewport_mobile"))
        save_menu_txt = html.escape(_("mb_save_menu"))
        saved_notice_txt = html.escape(_("mb_saved_notice"))
        general_config_txt = html.escape(_("mb_general_config"))
        enable_capsule_txt = html.escape(_("mb_enable_capsule"))
        inject_global_txt = html.escape(_("mb_inject_global"))
        brand_txt = html.escape(_("mb_brand"))
        logo_url_txt = html.escape(_("mb_logo_url"))
        logo_height_txt = html.escape(_("mb_logo_height"))
        cta_text_txt = html.escape(_("mb_cta_text"))
        cta_url_txt = html.escape(_("mb_cta_url"))
        surface_bg_txt = html.escape(_("mb_surface_bg"))
        surface_text_txt = html.escape(_("mb_surface_text"))
        inherit_theme_ph = html.escape(_("mb_inherit_theme"), quote=True)
        clear_txt = html.escape(_("mb_clear"))
        font_family_txt = html.escape(_("mb_font_family"))
        glass_enable_txt = html.escape(_("mb_glass_enable"))
        glass_opacity_tpl = _("mb_glass_opacity", opacity="__OPACITY__")
        glass_blur_tpl = _("mb_glass_blur", blur="__BLUR__")
        socials_toggle_txt = html.escape(_("mb_socials_toggle"))
        add_social_txt = html.escape(_("mb_add_social"))
        remove_social_title = html.escape(_("mb_remove_social"), quote=True)
        exclude_slugs_txt = html.escape(_("mb_exclude_slugs"))
        items_heading_tpl = _("mb_items_heading", count="__COUNT__")
        add_item_txt = html.escape(_("mb_add_item"))
        move_up_title = html.escape(_("mb_move_up"), quote=True)
        move_down_title = html.escape(_("mb_move_down"), quote=True)
        remove_item_title = html.escape(_("mb_remove_item"), quote=True)
        field_label_txt = html.escape(_("mb_field_label"))
        label_ph = html.escape(_("mb_label_placeholder"), quote=True)
        field_url_txt = html.escape(_("mb_field_url"))
        url_ph = html.escape(_("mb_url_placeholder"), quote=True)
        field_icon_txt = html.escape(_("mb_field_icon"))
        icon_chevron_txt = html.escape(_("mb_icon_chevron"))
        icon_arrow_txt = html.escape(_("mb_icon_arrow"))
        icon_none_txt = html.escape(_("mb_icon_none"))
        new_tab_txt = html.escape(_("mb_new_tab"))
        mega_cols_tpl = _("mb_mega_columns_label", count="__COUNT__")
        add_column_txt = html.escape(_("mb_add_column"))
        col_title_ph = html.escape(_("mb_col_title_placeholder"), quote=True)
        add_card_txt = html.escape(_("mb_add_card"))
        remove_col_title = html.escape(_("mb_remove_column"), quote=True)
        card_title_ph = html.escape(_("mb_card_title_placeholder"), quote=True)
        card_badge_ph = html.escape(_("mb_card_badge_placeholder"), quote=True)
        card_sub_ph = html.escape(_("mb_card_subtitle_placeholder"), quote=True)
        card_url_ph = html.escape(_("mb_card_url_placeholder"), quote=True)
        remove_card_txt = html.escape(_("mb_remove_card"))

        saved_banner = (
            f"<div style='background:#065f46;color:#ecfdf5;padding:10px 12px;border-radius:8px;font-size:13px;'>✅ {saved_notice_txt}</div>"
            if saved
            else ""
        )

        items_count_expr = _build_alpine_template_expr(items_heading_tpl, "__COUNT__", "(cfg.items || []).length")
        opacity_expr = _build_alpine_template_expr(glass_opacity_tpl, "__OPACITY__", "Math.round((cfg.glassOpacity ?? 0.68) * 100)")
        blur_expr = _build_alpine_template_expr(glass_blur_tpl, "__BLUR__", "cfg.glassBlur ?? 16")
        mega_cols_expr = _build_alpine_template_expr(mega_cols_tpl, "__COUNT__", "(it.columns || []).length")

        page_html = f"""<!DOCTYPE html>
<html lang="{html.escape(lang_code, quote=True)}" dir="{text_dir}">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{page_title} | PyCMS</title>
  <link rel="stylesheet" href="/admin/static/admin.css">
<link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800&display=swap">
  <link rel="stylesheet" href="/fonts/custom.css">
  <link rel="stylesheet" href="/admin/static/tailwind.css">
  <script defer src="https://cdn.jsdelivr.net/npm/@alpinejs/collapse@3.14.8/dist/cdn.min.js"></script>
  <script defer src="https://cdn.jsdelivr.net/npm/alpinejs@3.14.8/dist/cdn.min.js"></script>
    <style>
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
            width: 100%;
        }}
        .builder-color-row {{ display: flex; align-items: center; gap: 8px; }}
        .builder-color-input {{
            width: 38px; height: 32px; padding: 2px; border-radius: 6px;
            border: 1px solid #334155; background-color: #020617; cursor: pointer; flex-shrink: 0;
        }}
        .builder-clear-btn {{
            background: rgba(15, 23, 42, 0.8); color: #cbd5e1; border: 1px solid #334155;
            border-radius: 6px; padding: 4px 8px; font-size: 11px; cursor: pointer; flex-shrink: 0;
        }}
        .builder-picker-row {{ display: flex; align-items: center; gap: 6px; width: 100%; }}
        .builder-picker-row input {{ flex: 1 1 auto; min-width: 0; }}
        .builder-picker-btn-img {{
            background: #1e293b; border: 1px solid #334155; color: #f8fafc;
            border-radius: 7px; padding: 6px 10px; font-size: 13px; cursor: pointer; flex-shrink: 0;
        }}
        .builder-picker-btn-img:hover {{ border-color: #38bdf8; background: #263348; }}
        .sr-only-input {{
            position: absolute; width: 1px; height: 1px; padding: 0; margin: -1px;
            overflow: hidden; clip: rect(0, 0, 0, 0); white-space: nowrap; border: 0;
        }}
    </style>
    <style id="pycms-mb-sidebar-fix-v6">
        /* pycms-mb-dnd-cards-v6 */
        aside.builder-sidebar input:not([type="checkbox"]):not([type="range"]):not([type="color"]),
        aside.builder-sidebar textarea,
        aside.builder-sidebar select {{
            background-color: #101215 !important;
            color: #f8fafc !important;
            border: 1px solid #2e333d !important;
            border-radius: 7px !important;
            font-size: 13px !important;
            padding: 7px 10px !important;
            width: 100%;
            min-width: 0 !important;
            box-sizing: border-box;
        }}
        aside.builder-sidebar input:focus,
        aside.builder-sidebar textarea:focus,
        aside.builder-sidebar select:focus {{
            border-color: #38bdf8 !important;
            outline: none !important;
            box-shadow: 0 0 0 1px rgba(56, 189, 248, 0.35) !important;
        }}
        aside.builder-sidebar .builder-block-item {{
            background: #181b20 !important;
            border: 1px solid #2b303b !important;
            border-radius: 10px !important;
            overflow: hidden !important;
            transition: border-color 0.15s ease, background-color 0.15s ease, opacity 0.15s ease;
        }}
        aside.builder-sidebar .builder-block-item:hover {{
            border-color: #3b4252 !important;
        }}
        aside.builder-sidebar .builder-block-item.is-active {{
            background: #141e2b !important;
            border-color: #0284c7 !important;
            box-shadow: 0 0 0 1px rgba(2, 132, 199, 0.35) !important;
        }}
        aside.builder-sidebar .builder-block-item.is-drag-over {{
            border-color: #38bdf8 !important;
            box-shadow: 0 -2px 0 0 #38bdf8 !important;
        }}
        aside.builder-sidebar .builder-block-item.is-dragging {{
            opacity: 0.45 !important;
        }}
        aside.builder-sidebar .builder-block-header {{
            display: flex !important;
            align-items: center !important;
            justify-content: space-between !important;
            gap: 8px !important;
            padding: 9px 10px !important;
            width: 100% !important;
            min-width: 0 !important;
        }}
        aside.builder-sidebar .builder-block-item.is-active .builder-block-header {{
            border-bottom: 1px solid rgba(56, 189, 248, 0.2) !important;
            background: rgba(14, 165, 233, 0.08) !important;
        }}
        aside.builder-sidebar .builder-drag-handle {{
            color: #64748b !important;
            cursor: grab !important;
            user-select: none !important;
            font-size: 13px !important;
            line-height: 1 !important;
            padding: 3px 4px !important;
            flex-shrink: 0 !important;
        }}
        aside.builder-sidebar .builder-drag-handle:hover {{
            color: #cbd5e1 !important;
        }}
        aside.builder-sidebar .builder-drag-handle:active {{
            cursor: grabbing !important;
        }}
        aside.builder-sidebar .builder-block-title-btn {{
            flex: 1 1 auto !important;
            min-width: 0 !important;
            display: flex !important;
            align-items: center !important;
            justify-content: flex-start !important;
            gap: 6px !important;
            text-align: left !important;
            background: transparent !important;
            border: 0 !important;
            padding: 2px 4px !important;
            color: #f1f5f9 !important;
            font-size: 13px !important;
            font-weight: 700 !important;
            overflow: hidden !important;
            cursor: pointer !important;
        }}
        aside.builder-sidebar .builder-block-title-btn span {{
            overflow: hidden !important;
            text-overflow: ellipsis !important;
            white-space: nowrap !important;
        }}
        aside.builder-sidebar .builder-block-title-btn span:nth-of-type(2) {{
            font-weight: 400 !important;
            color: #94a3b8 !important;
            font-size: 12px !important;
        }}
        aside.builder-sidebar .builder-block-actions {{
            display: inline-flex !important;
            align-items: center !important;
            gap: 4px !important;
            flex-shrink: 0 !important;
        }}
        aside.builder-sidebar .builder-mini-btn {{
            display: inline-flex !important;
            align-items: center !important;
            justify-content: center !important;
            width: 24px !important;
            height: 24px !important;
            border-radius: 6px !important;
            background: #262b35 !important;
            border: 1px solid #353c49 !important;
            color: #cbd5e1 !important;
            font-size: 11px !important;
            line-height: 1 !important;
            cursor: pointer !important;
        }}
        aside.builder-sidebar .builder-mini-btn:hover:not(:disabled) {{
            background: #334155 !important;
            color: #ffffff !important;
        }}
        aside.builder-sidebar .builder-mini-btn:disabled {{
            opacity: 0.35 !important;
            cursor: not-allowed !important;
        }}
        aside.builder-sidebar .builder-mini-btn-danger {{
            background: rgba(127, 29, 29, 0.55) !important;
            border-color: rgba(185, 28, 28, 0.65) !important;
            color: #fca5a5 !important;
        }}
        aside.builder-sidebar .builder-mini-btn-danger:hover {{
            background: #991b1b !important;
            color: #ffffff !important;
        }}
        aside.builder-sidebar .builder-block-body {{
            padding: 12px !important;
            background: #13171f !important;
        }}
        aside.builder-sidebar .editor-meta-card .grid,
        aside.builder-sidebar .editor-meta-card .flex {{
            min-width: 0 !important;
        }}
        aside.builder-sidebar .editor-meta-card .grid > div,
        aside.builder-sidebar .editor-meta-card .flex > div {{
            min-width: 0 !important;
        }}
    </style>
</head>
<body class="editor-page" x-data="menuBuilderApp()">
  <header class="builder-topbar">
    <div class="editor-topbar-group">
      <a href="/admin/posts" class="editor-back">← {back_panel}</a>
      <span class="editor-brand">{page_title}</span>
      <span class="text-[11px] px-2.5 py-0.5 rounded-full bg-sky-500/15 text-sky-300 border border-sky-400/30">
        {theme_label_prefix}: <strong x-text="themeTokens.slug || 'default'"></strong>
      </span>
    </div>
    <div class="builder-topbar-controls">
      <div class="builder-viewport-toggle">
        <button type="button" @click="viewport = 'desktop'" :class="{{ 'is-active': viewport === 'desktop' }}" class="builder-viewport-btn">{viewport_desktop}</button>
        <button type="button" @click="viewport = 'mobile'" :class="{{ 'is-active': viewport === 'mobile' }}" class="builder-viewport-btn">{viewport_mobile}</button>
      </div>
    </div>
    <div class="builder-topbar-controls">
      {lang_select_html}
      <button type="button" @click="saveMenu()" class="btn btn-editor-save">💾 {save_menu_txt}</button>
    </div>
  </header>

  <div class="editor-shell">
    <aside class="builder-sidebar">
      {saved_banner}

      <div class="editor-meta-card">
        <h3 class="builder-section-label" style="margin:0;">{general_config_txt}</h3>

        <label class="flex items-center gap-2 text-xs font-semibold text-slate-200">
          <input type="checkbox" x-model="cfg.enabled" class="rounded border-slate-600 bg-slate-950 text-sky-500"> {enable_capsule_txt}
        </label>
        <label class="flex items-center gap-2 text-xs text-slate-300">
          <input type="checkbox" x-model="cfg.injectGlobal" class="rounded border-slate-600 bg-slate-950 text-sky-500"> {inject_global_txt}
        </label>

        <div class="grid grid-cols-4 gap-2">
          <div>
            <label class="builder-field-label">{brand_txt}</label>
            <input type="text" x-model="cfg.brand">
          </div>
          <div class="col-span-2">
            <label class="builder-field-label">{logo_url_txt}</label>
            <div class="builder-picker-row">
                <input type="text" x-model="cfg.logoUrl" placeholder="/uploads/logo.svg">
                <button type="button" @click="openMediaPicker(\'image\', url => cfg.logoUrl = url)"
                        class="builder-picker-btn-img" title="Elegir logo" aria-label="Elegir logo">&#128444;&#65039;</button>
            </div>
</div>
          <div>
            <label class="builder-field-label">{logo_height_txt}</label>
            <input type="number" min="20" max="90" x-model.number="cfg.logoHeight">
          </div>
        </div>

        <div class="grid grid-cols-2 gap-2">
          <div>
            <label class="builder-field-label">{cta_text_txt}</label>
            <input type="text" x-model="cfg.ctaText">
          </div>
          <div>
            <label class="builder-field-label">{cta_url_txt}</label>
            <input type="text" x-model="cfg.ctaUrl">
          </div>
        </div>

        <div>
          <label class="builder-field-label">{surface_bg_txt}</label>
          <div class="builder-color-row">
            <input type="color"
                   :value="cfg.surfaceBg || themeTokens.code_bg || themeTokens.bg_surface || '#161718'"
                   @input="cfg.surfaceBg = $event.target.value"
                   class="builder-color-input">
            <input type="text" x-model="cfg.surfaceBg" placeholder="{inherit_theme_ph}">
            <button type="button" x-show="cfg.surfaceBg" @click="cfg.surfaceBg = ''" class="builder-clear-btn">{clear_txt}</button>
          </div>
        </div>

        <div>
          <label class="builder-field-label">{surface_text_txt}</label>
          <div class="builder-color-row">
            <input type="color"
                   :value="cfg.surfaceText || themeTokens.code_fg || themeTokens.text_main || '#f3f4f6'"
                   @input="cfg.surfaceText = $event.target.value"
                   class="builder-color-input">
            <input type="text" x-model="cfg.surfaceText" placeholder="{inherit_theme_ph}">
            <button type="button" x-show="cfg.surfaceText" @click="cfg.surfaceText = ''" class="builder-clear-btn">{clear_txt}</button>
          </div>
        </div>

        <div>
          <label class="builder-field-label">{font_family_txt}</label>
          <select x-model="cfg.fontFamily">
    <option value="">{inherit_theme_ph}</option>
    <optgroup label="Tipografías personalizadas" x-show="customFonts.length > 0">
        <template x-for="cf in customFonts" :key="cf">
            <option :value="\'custom:\' + cf" x-text="cf"></option>
        </template>
    </optgroup>
    <optgroup label="Sans-Serif Modernas">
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
    <optgroup label="Editorial / Serif">
        <option value="Playfair Display">Playfair Display</option>
        <option value="Merriweather">Merriweather</option>
        <option value="Lora">Lora</option>
        <option value="PT Serif">PT Serif</option>
        <option value="Libre Baskerville">Libre Baskerville</option>
    </optgroup>
    <optgroup label="Display / Técnica">
        <option value="Oswald">Oswald</option>
        <option value="Bebas Neue">Bebas Neue</option>
        <option value="JetBrains Mono">JetBrains Mono</option>
    </optgroup>
</select>
        </div>

        <div class="rounded-lg border border-slate-800 bg-slate-950/60 p-2.5 space-y-2.5">
          <label class="flex items-center gap-2 text-xs font-semibold text-slate-200">
            <input type="checkbox" x-model="cfg.glassEnabled" class="rounded border-slate-600 bg-slate-950 text-sky-500">
            {glass_enable_txt}
          </label>
          <div x-show="cfg.glassEnabled" class="grid grid-cols-2 gap-2 pt-1">
            <div>
              <label class="block text-[11px] text-slate-400 mb-1" x-text="{opacity_expr}"></label>
              <input type="range" min="0.2" max="0.95" step="0.02"
                     x-model.number="cfg.glassOpacity"
                     class="w-full accent-sky-500">
            </div>
            <div>
              <label class="block text-[11px] text-slate-400 mb-1" x-text="{blur_expr}"></label>
              <input type="range" min="4" max="32" step="1"
                     x-model.number="cfg.glassBlur"
                     class="w-full accent-sky-500">
            </div>
          </div>
        </div>

        <!-- REDES SOCIALES (TOP 20 MUNDIAL CON LOGO AUTOMÁTICO SVG) -->
        <div class="rounded-lg border border-slate-800 bg-slate-950/60 p-2.5 space-y-2">
          <div class="flex items-center justify-between gap-2">
            <label class="flex items-center gap-2 text-xs font-semibold text-slate-200">
              <input type="checkbox" x-model="cfg.showDropdownSocials" class="rounded border-slate-600 bg-slate-950 text-sky-500"> {socials_toggle_txt}
            </label>
            <button type="button" x-show="cfg.showDropdownSocials" @click="addMenuSocial()" class="text-[11px] bg-sky-600 hover:bg-sky-500 px-2 py-0.5 rounded text-white font-semibold shrink-0">{add_social_txt}</button>
          </div>
          <div x-show="cfg.showDropdownSocials" class="space-y-1.5 pt-1">
            <template x-for="(soc, sIdx) in (cfg.socialLinks || [])" :key="sIdx">
              <div class="rounded bg-slate-900 border border-slate-800 p-1.5 space-y-1">
                <div class="flex items-center gap-1.5">
                  <span class="w-6 h-6 rounded bg-slate-950 border border-slate-700 flex items-center justify-center text-sky-400 shrink-0"
                        x-html="socialSvg(soc.network, 'w-3.5 h-3.5')"></span>
                  <select x-model="soc.network" class="flex-1">
                    <template x-for="net in socialCatalog" :key="net.id">
                      <option :value="net.id" x-text="net.label" :selected="net.id === soc.network"></option>
                    </template>
                  </select>
                  <button type="button" @click="cfg.socialLinks.splice(sIdx, 1)" class="builder-mini-btn builder-mini-btn-danger" title="{remove_social_title}">✕</button>
                </div>
                <input type="text" x-model="soc.url" :placeholder="socialPlaceholder(soc.network)">
              </div>
            </template>
          </div>
        </div>

        <div>
          <label class="builder-field-label">{exclude_slugs_txt}</label>
          <input type="text" x-model="cfg.excludeSlugs">
        </div>
      </div>

      <div>
        <div class="flex items-center justify-between mb-2">
          <h3 class="builder-section-label" style="margin:0;" x-text="{items_count_expr}"></h3>
          <button type="button" @click="addTopItem()"
                  class="text-xs bg-sky-600 hover:bg-sky-500 px-2.5 py-1 rounded-md text-white font-semibold">
            {add_item_txt}
          </button>
        </div>

        <div class="builder-tabs-stack">
          <template x-for="(it, i) in cfg.items" :key="i">
            <div class="builder-block-item"
                     :class="{{ 'is-active': activeItemIdx === i, 'is-dragging': dragItemIdx === i, 'is-drag-over': dragOverItemIdx === i }}"
                     @dragover.prevent="onItemDragOver(i)"
                     @dragleave="onItemDragLeave(i)"
                     @drop.prevent="onItemDrop(i)">
                    <div class="builder-block-header">
                        <span class="builder-drag-handle"
                              draggable="true"
                              title="Arrastrar para reordenar"
                              @dragstart="onItemDragStart(i, $event)"
                              @dragend="onItemDragEnd()">⋮⋮</span>
                        <button type="button"
                                class="builder-block-title-btn"
                                @click="activeItemIdx = (activeItemIdx === i ? -1 : i)">
                            <span x-text="(activeItemIdx === i ? '▾ ' : '▸ ') + (it.label || 'Ítem')"></span>
                            <span x-text="it.url || ''"></span>
                        </button>
                        <div class="builder-block-actions">
                            <button type="button" class="builder-mini-btn" @click="moveItem(i, -1)" :disabled="i === 0" title="Subir">↑</button>
                            <button type="button" class="builder-mini-btn" @click="moveItem(i, 1)" :disabled="i === cfg.items.length - 1" title="Bajar">↓</button>
                            <button type="button" class="builder-mini-btn builder-mini-btn-danger" @click="removeItem(i)" title="Eliminar">✕</button>
                        </div>
                    </div>

              <div x-show="activeItemIdx === i" x-collapse class="builder-block-body builder-tab-body">
                <div class="grid grid-cols-2 gap-2">
                  <div>
                    <label class="builder-field-label">{field_label_txt}</label>
                    <input type="text" x-model="it.label" placeholder="{label_ph}">
                  </div>
                  <div>
                    <label class="builder-field-label">{field_url_txt}</label>
                    <input type="text" x-model="it.url" placeholder="{url_ph}">
                  </div>
                </div>

                <div class="grid grid-cols-2 gap-2 items-end">
                  <div>
                    <label class="builder-field-label">{field_icon_txt}</label>
                    <select x-model="it.arrow">
                      <option value="chevron">{icon_chevron_txt}</option>
                      <option value="arrow">{icon_arrow_txt}</option>
                      <option value="none">{icon_none_txt}</option>
                    </select>
                  </div>
                  <label class="flex items-center gap-2 text-xs text-slate-300 pb-2">
                    <input type="checkbox" x-model="it.newTab" class="rounded border-slate-600 bg-slate-950 text-sky-500"> {new_tab_txt}
                  </label>
                </div>

                <div class="space-y-2 pt-2 border-t border-slate-700/70">
                  <div class="flex items-center justify-between">
                    <span class="text-[11px] font-semibold text-slate-400" x-text="{mega_cols_expr}"></span>
                    <button type="button" @click="addColumn(it)" class="text-[11px] bg-slate-800 hover:bg-slate-700 px-2 py-0.5 rounded text-sky-300">{add_column_txt}</button>
                  </div>

                  <template x-for="(col, cIdx) in (it.columns || [])" :key="cIdx">
                    <div class="rounded-lg bg-slate-950/90 border border-slate-800 p-2.5 space-y-2">
                      <div class="flex items-center gap-1.5">
                        <input type="text" x-model="col.title" placeholder="{col_title_ph}" class="flex-1">
                        <button type="button" @click="addCard(col)" class="text-[11px] bg-emerald-700/80 hover:bg-emerald-600 px-2 py-1 rounded text-white shrink-0">{add_card_txt}</button>
                        <button type="button" @click="it.columns.splice(cIdx, 1)" class="builder-mini-btn builder-mini-btn-danger" title="{remove_col_title}">✕</button>
                      </div>

                      <template x-for="(card, cardIdx) in (col.cards || [])" :key="cardIdx">
                        <div class="rounded bg-slate-900 border border-slate-800/90 p-2 space-y-1.5">
                          <div class="grid grid-cols-4 gap-1.5">
                            <input type="text" x-model="card.icon" placeholder="⚡" class="text-center">
                            <input type="text" x-model="card.title" placeholder="{card_title_ph}" class="col-span-2">
                            <input type="text" x-model="card.badge" placeholder="{card_badge_ph}">
                          </div>
                          <div class="grid grid-cols-2 gap-1.5">
                            <input type="text" x-model="card.subtitle" placeholder="{card_sub_ph}">
                            <input type="text" x-model="card.url" placeholder="{card_url_ph}">
                          </div>
                          <div class="flex justify-end">
                            <button type="button" @click="col.cards.splice(cardIdx, 1)" class="text-[11px] text-rose-400 hover:underline">{remove_card_txt}</button>
                          </div>
                        </div>
                      </template>
                    </div>
                  </template>
                </div>
              </div>
            </div>
          </template>
        </div>
      </div>
    </aside>

    <main class="builder-preview-wrap circuit-preview-canvas">
      <div :style="viewport === 'mobile' ? 'max-width:410px;margin:0 auto;' : 'width:100%;'" class="min-h-[540px] rounded-2xl border border-sky-200/90 p-4 md:p-6">
        <div class="max-w-6xl mx-auto" x-data="{{ activePreviewIdx: 0, mobilePreviewOpen: false }}">
                <div :style="surfaceStyle()"
                     class="rounded-full border border-current/15 shadow-xl px-5 md:px-7 h-14 md:h-16 flex items-center justify-between gap-4">
                    <div class="flex items-center gap-2 shrink-0">
                        <template x-if="cfg.logoUrl">
                            <img :src="cfg.logoUrl" :alt="cfg.brand || 'PyCMS'" :style="`height:${{cfg.logoHeight || 28}}px`" class="w-auto object-contain">
                        </template>
                        <template x-if="!cfg.logoUrl">
                            <span class="font-bold text-lg md:text-2xl tracking-tight shrink-0" x-text="cfg.brand || 'PyCMS'"></span>
                        </template>
                    </div>
                    <nav x-show="viewport === 'desktop'" class="flex items-center gap-5 lg:gap-7 overflow-x-auto">
                        <template x-for="(it, idx) in cfg.items" :key="idx">
                            <button type="button"
                                    @click="activePreviewIdx = (activePreviewIdx === idx ? null : idx)"
                                    :class="activePreviewIdx === idx ? 'text-sky-400' : 'opacity-90 hover:opacity-100'"
                                    class="inline-flex items-center gap-1 text-xs lg:text-sm font-medium transition whitespace-nowrap">
                                <span x-text="it.label"></span>
                                <span x-show="it.arrow === 'chevron'" class="text-[11px] opacity-80">⌄</span>
                                <span x-show="it.arrow === 'arrow'" class="text-xs opacity-80">→</span>
                            </button>
                        </template>
                    </nav>
                    <span x-show="cfg.ctaText && viewport === 'desktop'" class="px-4 py-1.5 rounded-full text-xs md:text-sm font-medium border border-current/25 whitespace-nowrap" x-text="cfg.ctaText"></span>
                    <button type="button" x-show="viewport === 'mobile'" @click="mobilePreviewOpen = !mobilePreviewOpen"
                            class="p-2 rounded-full border border-white/20 text-sm text-inherit">☰</button>
                </div>

                <div x-show="viewport === 'mobile' && mobilePreviewOpen" x-collapse
                     :style="surfaceStyle()"
                     class="mt-2 rounded-3xl border border-current/15 shadow-2xl p-5 space-y-1">
                    <template x-for="(it, idx) in cfg.items" :key="'mob-' + idx">
                        <div class="border-b border-white/10 pb-2">
                            <div class="py-1.5 text-sm font-semibold" x-text="it.label"></div>
                            <template x-for="(col, cIdx) in (it.columns || [])" :key="'mc-' + cIdx">
                                <div>
                                    <template x-for="(card, cardIdx) in (col.cards || [])" :key="'mcard-' + cardIdx">
                                        <div class="py-1 pl-4 text-xs opacity-80" x-text="card.title"></div>
                                    </template>
                                </div>
                            </template>
                        </div>
                    </template>
                    <div x-show="cfg.ctaText" class="mt-2 block w-full text-center px-4 py-2.5 rounded-full text-sm font-medium border border-current/25" x-text="cfg.ctaText"></div>
                </div>

          <template x-for="(it, idx) in cfg.items" :key="'panel-' + idx">
            <div x-show="viewport === 'desktop' && activePreviewIdx === idx && (it.columns || []).length > 0"
                 x-transition:enter="pycms-mega-enter"
                 x-transition:enter-start="pycms-mega-enter-start"
                 x-transition:enter-end="pycms-mega-enter-end"
                 x-transition:leave="pycms-mega-leave"
                 x-transition:leave-start="pycms-mega-leave-start"
                 x-transition:leave-end="pycms-mega-leave-end"
                 :style="surfaceStyle()"
                 class="preview-mega-panel mt-2.5 rounded-3xl border border-current/15 shadow-2xl p-6 md:p-8">
              <div class="grid grid-cols-1 md:grid-cols-3 gap-6">
                <template x-for="(col, cIdx) in (it.columns || [])" :key="cIdx">
                  <div class="space-y-2.5">
                    <h3 class="text-xs font-semibold opacity-70 px-2" x-text="col.title"></h3>
                    <div class="space-y-1">
                      <template x-for="(card, cardIdx) in (col.cards || [])" :key="cardIdx">
                        <div class="flex items-start gap-3 p-2 rounded-xl hover:bg-white/5">
                          <span class="w-7 h-7 rounded-lg bg-white/10 flex items-center justify-center text-sm shrink-0" x-text="card.icon || '•'"></span>
                          <div class="min-w-0 flex-1">
                            <div class="flex items-center gap-2 flex-wrap">
                              <span class="text-xs md:text-sm font-semibold" x-text="card.title"></span>
                              <span x-show="card.badge" class="px-2 py-0.5 text-[10px] font-semibold rounded bg-sky-500/20 text-sky-300 border border-sky-400/30" x-text="card.badge"></span>
                            </div>
                            <p x-show="card.subtitle" class="text-xs opacity-65 mt-0.5" x-text="card.subtitle"></p>
                          </div>
                        </div>
                      </template>
                    </div>
                  </div>
                </template>
              </div>
              <div x-show="cfg.showDropdownSocials && activeMenuSocials().length > 0" class="flex items-center justify-end gap-2 pt-4 mt-4 border-t border-white/10">
                <template x-for="(soc, sIdx) in activeMenuSocials()" :key="sIdx">
                  <span :title="socialLabel(soc.network)"
                        class="w-7 h-7 rounded-full border border-white/25 inline-flex items-center justify-center opacity-90"
                        x-html="socialSvg(soc.network, 'w-3.5 h-3.5')"></span>
                </template>
              </div>
            </div>
          </template>
        </div>
      </div>
    </main>
  </div>

  <form id="menu-save-form" method="POST" action="/admin/menu-builder/save">
    <input type="hidden" name="menu_json" id="menu-config-json">
  </form>

  <script id="menu-initial-config" type="application/json">{cfg_json}</script>
  <script id="menu-theme-tokens" type="application/json">{tokens_json}</script>
  <script id="menu-social-catalog" type="application/json">{socials_catalog_json}</script>
  <script id="menu-social-svg" type="application/json">{socials_svg_json}</script>
  <script id="menu-i18n-strings" type="application/json">{i18n_js_json}</script>
  <script>
    function menuBuilderApp() {{
      const initial = JSON.parse(document.getElementById("menu-initial-config").textContent || "{{}}");
      const tokens = JSON.parse(document.getElementById("menu-theme-tokens").textContent || "{{}}");
      const catalog = JSON.parse(document.getElementById("menu-social-catalog").textContent || "[]");
      const svgPaths = JSON.parse(document.getElementById("menu-social-svg").textContent || "{{}}");
      const i18n = JSON.parse(document.getElementById("menu-i18n-strings").textContent || "{{}}");
      if (!Array.isArray(initial.socialLinks)) initial.socialLinks = [];
      initial.socialLinks.forEach((s) => {{
        if (s && s.network) s.network = String(s.network).trim().toLowerCase();
      }});

      const fontStacks = {{
        "Inter": "'Inter', sans-serif",
        "Roboto": "'Roboto', sans-serif",
        "Open Sans": "'Open Sans', sans-serif",
        "Lato": "'Lato', sans-serif",
        "Montserrat": "'Montserrat', sans-serif",
        "Poppins": "'Poppins', sans-serif",
        "DM Sans": "'DM Sans', sans-serif",
        "Plus Jakarta Sans": "'Plus Jakarta Sans', sans-serif",
        "JetBrains Mono": "'JetBrains Mono', monospace",
      }};

      const fallbackSvg = '<circle cx="12" cy="12" r="9" fill="none" stroke="currentColor" stroke-width="2"/><path d="M3.6 9h16.8M3.6 15h16.8M12 3a14 14 0 0 1 0 18M12 3a14 14 0 0 0 0 18" fill="none" stroke="currentColor" stroke-width="1.6"/>';

      const detectedCustomFonts = [];
            if (initial.fontFamily && String(initial.fontFamily).startsWith("custom:")) {{
                const fam = String(initial.fontFamily).slice(7).trim();
                if (fam) detectedCustomFonts.push(fam);
            }}

            return {{
                viewport: "desktop",
                activeItemIdx: 0,
                dragItemIdx: null,
                dragOverItemIdx: null,
                themeTokens: tokens,
                socialCatalog: catalog,
                i18n: i18n,
                cfg: initial,
                customFonts: detectedCustomFonts,
                mediaModal: {{ open: false, items: [], filter: "all", uploading: false, onSelect: null }},
                async openMediaPicker(filter, callback) {{
                    this.mediaModal.filter = filter;
                    this.mediaModal.onSelect = callback;
                    this.mediaModal.open = true;
                    const query = filter === "all" ? "" : `?media_type=${{filter}}`;
                    const res = await fetch(`/admin/media/api${{query}}`);
                    if (res.ok) {{
                        const data = await res.json();
                        this.mediaModal.items = data.items || [];
                    }}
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
        async changeLang(code) {{
          const fd = new FormData();
          fd.append("lang", code);
          await fetch("/admin/settings/lang", {{ method: "POST", body: fd }});
          const u = new URL(window.location.href);
          u.searchParams.set("lang", code);
          window.location.assign(u.toString());
        }},
        socialSvg(net, sizeCls = "w-3.5 h-3.5") {{
          const key = (net || "").trim().toLowerCase();
          const path = svgPaths[key] || fallbackSvg;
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
        addMenuSocial() {{
          if (!Array.isArray(this.cfg.socialLinks)) this.cfg.socialLinks = [];
          const used = new Set(this.cfg.socialLinks.map((s) => (s.network || "").toLowerCase()));
          const next = catalog.find((c) => !used.has(c.id)) || catalog[0];
          this.cfg.socialLinks.push({{ network: next.id, url: "" }});
        }},
        activeMenuSocials() {{
          return (this.cfg.socialLinks || []).filter((s) => (s.network || "").trim() && (s.url || "").trim());
        }},
        surfaceStyle() {{
          const fallbackBg = (this.themeTokens.code_bg || this.themeTokens.bg_surface || "#161718").trim();
          const fallbackFg = (this.themeTokens.code_fg || this.themeTokens.text_main || "#f3f4f6").trim();
          const bgHex = (this.cfg.surfaceBg || fallbackBg).trim();
          const fgHex = (this.cfg.surfaceText || fallbackFg).trim();
          const rawFont = (this.cfg.fontFamily || "").trim();
          let resolvedFont = "";
                    if (rawFont.startsWith("custom:")) {{
                        const cName = rawFont.slice(7).replace(/["']/g, "").trim();
                        if (cName) resolvedFont = `'${{cName}}', sans-serif`;
                    }} else {{
                        resolvedFont = rawFont ? (fontStacks[rawFont] || rawFont) : (this.themeTokens.font_family || "");
                    }}
          const fontCss = resolvedFont ? `font-family:${{resolvedFont}};` : "";

          if (!this.cfg.glassEnabled) {{
            return `background-color:${{bgHex}};color:${{fgHex}};${{fontCss}}`;
          }}
          let hex = bgHex.replace("#", "");
          if (hex.length === 3) hex = hex.split("").map((c) => c + c).join("");
          const valid = /^[0-9a-fA-F]{{6}}$/.test(hex);
          const r = valid ? parseInt(hex.slice(0, 2), 16) : 22;
          const g = valid ? parseInt(hex.slice(2, 4), 16) : 23;
          const b = valid ? parseInt(hex.slice(4, 6), 16) : 24;
          const alpha = Math.min(0.95, Math.max(0.2, Number(this.cfg.glassOpacity ?? 0.68)));
          const blur = Math.min(32, Math.max(4, Number(this.cfg.glassBlur ?? 16)));
          return `background-color:rgba(${{r}}, ${{g}}, ${{b}}, ${{alpha}});color:${{fgHex}};${{fontCss}}backdrop-filter:blur(${{blur}}px) saturate(160%);-webkit-backdrop-filter:blur(${{blur}}px) saturate(160%);`;
        }},
        addTopItem() {{
          if (!Array.isArray(this.cfg.items)) this.cfg.items = [];
          this.cfg.items.push({{
            label: this.i18n.newLinkLabel || "New link",
            url: this.i18n.newLinkUrl || "/new",
            arrow: "chevron",
            newTab: false,
            columns: []
          }});
          this.activeItemIdx = this.cfg.items.length - 1;
        }},
        moveItem(index, delta) {{
          const target = index + delta;
          if (target < 0 || target >= this.cfg.items.length) return;
          const items = [...this.cfg.items];
          const [moved] = items.splice(index, 1);
          items.splice(target, 0, moved);
          this.cfg.items = items;
          this.activeItemIdx = target;
        }},
        removeItem(index) {{
          this.cfg.items.splice(index, 1);
          if (this.activeItemIdx === index) this.activeItemIdx = null;
          else if (this.activeItemIdx > index) this.activeItemIdx -= 1;
        }},
        addColumn(item) {{
          if (!Array.isArray(item.columns)) item.columns = [];
          item.columns.push({{
            title: this.i18n.defaultColTitle || "Column",
            cards: [{{
              icon: "✨",
              title: this.i18n.defaultCardTitle || "Option",
              subtitle: this.i18n.defaultCardSub || "Description",
              url: "/",
              badge: ""
            }}]
          }});
        }},
        addCard(col) {{
          if (!Array.isArray(col.cards)) col.cards = [];
          col.cards.push({{
            icon: "•",
            title: this.i18n.newCardTitle || "New option",
            subtitle: "",
            url: "/",
            badge: ""
          }});
        }},
        saveMenu() {{
          document.getElementById("menu-config-json").value = JSON.stringify(this.cfg);
          document.getElementById("menu-save-form").submit();
        }}
      }};
    }}
  </script>
    <!-- Modal Galería Media -->
    <div x-show="mediaModal.open" x-cloak class="builder-modal-backdrop">
        <div @click.outside="mediaModal.open = false" class="builder-modal-card">
            <div class="builder-modal-header">
                <h3 class="builder-modal-title">&#128444;&#65039; Galería Multimedia</h3>
                <div class="builder-modal-actions">
                    <label class="builder-upload-btn">
                        <span x-show="!mediaModal.uploading">+ Subir archivo</span>
                        <span x-show="mediaModal.uploading">Subiendo...</span>
                        <input type="file" accept="image/*" @change="uploadInModal($event)" class="sr-only-input">
                    </label>
                    <button type="button" @click="mediaModal.open = false" class="builder-close-btn" aria-label="Close">✕</button>
                </div>
            </div>
            <div class="builder-modal-grid">
                <template x-for="m in mediaModal.items" :key="m.filename">
                    <button type="button" @click="selectMedia(m)" class="builder-media-card">
                        <div class="builder-media-thumb">
                            <img :src="m.url" :alt="m.filename">
                        </div>
                        <div class="builder-media-name" x-text="m.filename"></div>
                    </button>
                </template>
                <p x-show="mediaModal.items.length === 0" class="builder-media-empty">
                    No hay archivos multimedia disponibles.
                </p>
            </div>
        </div>
    </div>
</body>
</html>"""
        return HTMLResponse(content=page_html)

    @app.post("/admin/menu-builder/save", dependencies=[Depends(get_current_admin)])
    async def save_menu_builder_config(menu_json: str = Form("{}")):
        try:
            parsed = json.loads(menu_json)
        except json.JSONDecodeError:
            parsed = {}
        await _save_menu_config(parsed)
        return RedirectResponse(url="/admin/menu-builder?saved=1", status_code=303)


def on_activate() -> None:
    global _PLUGIN_ENABLED
    _ensure_plugin_locales(force=True)
    _PLUGIN_ENABLED = True
    logger.info("Plugin Menu Builder ACTIVADO.")


def on_deactivate() -> None:
    global _PLUGIN_ENABLED
    _PLUGIN_ENABLED = False
    logger.info("Plugin Menu Builder DESACTIVADO.")


def register(app: FastAPI) -> None:
    """Punto de entrada estándar llamado por PluginManager al activar el plugin."""
    _ensure_plugin_locales(force=True)
    if not getattr(app, "_menu_builder_routes_added", False):
        register_routes(app)
        app._menu_builder_routes_added = True


def _bootstrap() -> None:
    _ensure_plugin_locales()
    if not getattr(hooks, "_menu_builder_hooks_added", False):
        hooks._menu_builder_hooks_added = True
        hooks.add_action("admin_tools_submenu", _render_tools_submenu_item, priority=15)
        hooks.add_filter("the_post_data", _inject_menu_in_post, priority=5)

    for mod_name in ("__main__", "main"):
        mod = sys.modules.get(mod_name)
        app_instance = getattr(mod, "app", None)
        if isinstance(app_instance, FastAPI) and not getattr(app_instance, "_menu_builder_routes_added", False):
            register_routes(app_instance)
            app_instance._menu_builder_routes_added = True


_bootstrap()
