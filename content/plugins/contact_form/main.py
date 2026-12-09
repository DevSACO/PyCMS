import asyncio
import html
import json
import smtplib
import urllib.error
import urllib.request
import uuid
import os
import sys
import tempfile
import threading
from datetime import datetime, timezone
from email.message import EmailMessage
from pathlib import Path

from fastapi import Depends, FastAPI, Form, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from core.db import AsyncSessionLocal
from core.hooks import hooks
from core.i18n import _, translator
from core.logger import get_logger
from core.models import Option
from core.security import get_current_admin

logger = get_logger("ContactFormPlugin")

BASE_DIR = Path(__file__).resolve().parent.parent.parent
MESSAGES_JSON_PATH = BASE_DIR / "content" / "contact_messages.json"

OPT_TO_EMAIL = "contact_plugin_to_email"
OPT_AUTO_SEND = "contact_plugin_auto_send"
OPT_THANK_YOU_MSG = "contact_plugin_thank_you_msg"
OPT_MAIL_PROVIDER = "contact_plugin_mail_provider"  # "smtp" | "msal_graph"

# SMTP tradicional
OPT_SMTP_HOST = "contact_plugin_smtp_host"
OPT_SMTP_PORT = "contact_plugin_smtp_port"
OPT_SMTP_USER = "contact_plugin_smtp_user"
OPT_SMTP_PASS = "contact_plugin_smtp_pass"
OPT_SMTP_FROM = "contact_plugin_smtp_from"
OPT_SMTP_TLS = "contact_plugin_smtp_tls"

# Microsoft 365: MSAL + Graph API
OPT_MS_TENANT_ID = "contact_plugin_ms_tenant_id"
OPT_MS_CLIENT_ID = "contact_plugin_ms_client_id"
OPT_MS_CLIENT_SECRET = "contact_plugin_ms_client_secret"
OPT_MS_SENDER_EMAIL = "contact_plugin_ms_sender_email"
OPT_MS_SAVE_SENT = "contact_plugin_ms_save_sent"


def _attach_plugin_routes() -> None:
    for mod_name in ("__main__", "main"):
        mod = sys.modules.get(mod_name)
        app_instance = getattr(mod, "app", None)
        if isinstance(app_instance, FastAPI):
            if not getattr(app_instance, "_contact_form_loaded", False):
                register_routes(app_instance)
                app_instance._contact_form_loaded = True
            return

def _load_messages_json() -> list[dict]:
    if not MESSAGES_JSON_PATH.exists():
        return []
    try:
        raw = MESSAGES_JSON_PATH.read_text(encoding="utf-8").strip()
        if not raw:
            return []
        data = json.loads(raw)
        return data if isinstance(data, list) else []
    except Exception as exc:
        logger.error(f"Error leyendo {MESSAGES_JSON_PATH}: {exc}")
        return []


_MESSAGES_JSON_LOCK = threading.Lock()


def _save_messages_json(items: list[dict]) -> None:
    MESSAGES_JSON_PATH.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(items, ensure_ascii=False, indent=2)
    with _MESSAGES_JSON_LOCK:
        tmp_path: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                dir=str(MESSAGES_JSON_PATH.parent),
                prefix=f".{MESSAGES_JSON_PATH.name}.",
                suffix=".tmp",
                delete=False,
            ) as tmp_file:
                tmp_path = Path(tmp_file.name)
                tmp_file.write(payload)
                tmp_file.flush()
                os.fsync(tmp_file.fileno())
            os.replace(tmp_path, MESSAGES_JSON_PATH)
        except Exception:
            if tmp_path is not None:
                try:
                    tmp_path.unlink(missing_ok=True)
                except OSError:
                    pass
            raise

def build_elaborated_html(record: dict) -> str:
    """Genera el HTML formateado listo para visualizarse o enviarse por correo."""
    safe_name = html.escape(record.get("name", ""))
    safe_email = html.escape(record.get("email", ""))
    safe_message = html.escape(record.get("message", "")).replace("\n", "<br>")
    safe_date = html.escape(record.get("created_at", ""))
    safe_id = html.escape(record.get("id", ""))

    return f"""<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="UTF-8">
<title>Nuevo mensaje de contacto - {safe_name}</title>
</head>
<body style="margin:0;padding:24px;background:#f8fafc;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;color:#0f172a;">
  <div style="max-width:600px;margin:0 auto;background:#ffffff;border:1px solid #e2e8f0;border-radius:12px;overflow:hidden;">
    <div style="background:#0f172a;color:#ffffff;padding:18px 24px;">
      <h2 style="margin:0;font-size:18px;">Nuevo mensaje desde PyCMS</h2>
      <p style="margin:4px 0 0;font-size:12px;color:#94a3b8;">ID: {safe_id} · {safe_date}</p>
    </div>
    <div style="padding:24px;">
      <table style="width:100%;border-collapse:collapse;margin-bottom:16px;font-size:14px;">
        <tr>
          <td style="padding:6px 0;color:#64748b;width:110px;"><strong>Nombre:</strong></td>
          <td style="padding:6px 0;">{safe_name}</td>
        </tr>
        <tr>
          <td style="padding:6px 0;color:#64748b;"><strong>Correo:</strong></td>
          <td style="padding:6px 0;"><a href="mailto:{safe_email}" style="color:#2563eb;">{safe_email}</a></td>
        </tr>
      </table>
      <div style="border-top:1px solid #e2e8f0;padding-top:14px;">
        <div style="font-size:12px;text-transform:uppercase;letter-spacing:0.05em;color:#64748b;margin-bottom:8px;">Mensaje</div>
        <div style="background:#f8fafc;border:1px solid #e2e8f0;border-radius:8px;padding:14px;font-size:14px;line-height:1.6;">
          {safe_message}
        </div>
      </div>
    </div>
  </div>
</body>
</html>"""


def _parse_bool(raw: str | None, default: bool = False) -> bool:
    if raw is None:
        return default
    return raw.strip().lower() in ("1", "true", "yes", "on")


async def _get_plugin_config() -> dict:
    cfg = {
        "to_email": "",
        "auto_send": True,
        "thank_you_msg": 'Muchas gracias por sus comentarios, de ser necesario me pondré en contacto con usted',
        "mail_provider": "msal_graph",
        "smtp_host": "",
        "smtp_port": "587",
        "smtp_user": "",
        "smtp_pass": "",
        "smtp_from": "",
        "smtp_tls": True,
        "ms_tenant_id": "",
        "ms_client_id": "",
        "ms_client_secret": "",
        "ms_sender_email": "",
        "ms_save_sent": True,
    }
    async with AsyncSessionLocal() as session:
        for k in list(cfg.keys()):
            opt = await session.get(Option, f"contact_plugin_{k}")
            if opt is not None and opt.value is not None:
                if k in ("auto_send", "smtp_tls", "ms_save_sent"):
                    cfg[k] = _parse_bool(opt.value, cfg[k])
                elif k == "mail_provider":
                    provider = opt.value.strip().lower()
                    cfg[k] = provider if provider in ("smtp", "msal_graph") else "msal_graph"
                elif k == "smtp_port":
                    cfg[k] = opt.value.strip() or "587"
                elif k == "ms_client_secret":
                    cfg[k] = opt.value
                else:
                    cfg[k] = opt.value.strip()
    return cfg


async def _save_plugin_config(data: dict) -> None:
    async with AsyncSessionLocal() as session:
        for key, val in data.items():
            str_val = (
                "1"
                if isinstance(val, bool) and val
                else ("0" if isinstance(val, bool) else str(val))
            )
            opt = await session.get(Option, key)
            if opt:
                opt.value = str_val
            else:
                session.add(Option(key=key, value=str_val))
        await session.commit()


def _send_via_smtp_sync(cfg: dict, record: dict, to_email: str, html_body: str) -> tuple[bool, str]:
    smtp_host = (cfg.get("smtp_host") or "").strip()
    if not smtp_host:
        return False, "No se ha configurado el servidor SMTP."

    port = int(cfg.get("smtp_port") or 587)
    sender = (cfg.get("smtp_from") or cfg.get("smtp_user") or to_email).strip()

    msg = EmailMessage()
    msg["Subject"] = f"Nuevo mensaje de contacto: {record.get('name', '')}"
    msg["From"] = sender
    msg["To"] = to_email
    if record.get("email"):
        msg["Reply-To"] = record["email"]

    plain_text = (
        f"Nombre: {record.get('name', '')}\n"
        f"Correo: {record.get('email', '')}\n"
        f"Fecha: {record.get('created_at', '')}\n\n"
        f"{record.get('message', '')}"
    )
    msg.set_content(plain_text)
    msg.add_alternative(html_body, subtype="html")

    try:
        with smtplib.SMTP(smtp_host, port, timeout=15) as server:
            if cfg.get("smtp_tls", True):
                server.starttls()
            if cfg.get("smtp_user"):
                server.login(cfg["smtp_user"], cfg.get("smtp_pass", ""))
            server.send_message(msg)
        return True, f"Enviado (SMTP) a {to_email}"
    except Exception as exc:
        logger.error(f"Error enviando correo SMTP: {exc}")
        return False, f"Error SMTP: {exc}"


def _send_via_msal_graph_sync(cfg: dict, record: dict, to_email: str, html_body: str) -> tuple[bool, str]:
    tenant_id = (cfg.get("ms_tenant_id") or "").strip()
    client_id = (cfg.get("ms_client_id") or "").strip()
    client_secret = cfg.get("ms_client_secret") or ""
    sender_email = (cfg.get("ms_sender_email") or "").strip()

    if not tenant_id or not client_id or not client_secret:
        return False, "Faltan Tenant ID, Client ID o Client Secret de Microsoft Entra ID."
    if not sender_email:
        return False, "Falta el correo remitente de Microsoft 365 (ej. no-reply@example.com)."

    try:
        import msal
    except ImportError:
        return False, "La librería 'msal' no está instalada. Ejecuta: pip install msal"

    authority = f"https://login.microsoftonline.com/{tenant_id}"
    app = msal.ConfidentialClientApplication(
        client_id=client_id,
        client_credential=client_secret,
        authority=authority,
    )
    token_result = app.acquire_token_for_client(scopes=["https://graph.microsoft.com/.default"])
    access_token = token_result.get("access_token")
    if not access_token:
        err = (
            token_result.get("error_description")
            or token_result.get("error")
            or "No se pudo obtener el token OAuth2 con MSAL."
        )
        logger.error(f"Error MSAL: {err}")
        return False, f"Error MSAL: {err}"

    message_obj: dict = {
        "subject": f"Nuevo mensaje de contacto: {record.get('name', '')}",
        "body": {
            "contentType": "HTML",
            "content": html_body,
        },
        "toRecipients": [
            {"emailAddress": {"address": to_email}},
        ],
    }
    if record.get("email"):
        message_obj["replyTo"] = [{"emailAddress": {"address": record["email"]}}]

    payload = {
        "message": message_obj,
        "saveToSentItems": bool(cfg.get("ms_save_sent", True)),
    }

    url = f"https://graph.microsoft.com/v1.0/users/{sender_email}/sendMail"
    req = urllib.request.Request(
        url=url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json",
        },
        method="POST",
    )

    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            status = resp.getcode()
            if status in (200, 202):
                return True, f"Enviado (MSAL + Graph) a {to_email}"
            return False, f"Respuesta inesperada de Graph API: HTTP {status}"
    except urllib.error.HTTPError as exc:
        body_err = exc.read().decode("utf-8", errors="replace")
        logger.error(f"Error Graph API HTTP {exc.code}: {body_err}")
        return False, f"Error Graph API ({exc.code}): {body_err}"
    except Exception as exc:
        logger.error(f"Error de red al llamar a Graph API: {exc}")
        return False, f"Error de conexión con Graph API: {exc}"


def _send_email_sync(cfg: dict, record: dict) -> tuple[bool, str]:
    to_email = (cfg.get("to_email") or "").strip()
    if not to_email:
        return False, "No se ha configurado un correo destino."

    html_body = record.get("html_body") or build_elaborated_html(record)
    provider = (cfg.get("mail_provider") or "msal_graph").strip().lower()

    if provider == "smtp":
        return _send_via_smtp_sync(cfg, record, to_email, html_body)
    return _send_via_msal_graph_sync(cfg, record, to_email, html_body)


def register_routes(app: FastAPI) -> None:
    admin_templates = Jinja2Templates(directory="core/admin/templates")
    admin_templates.env.globals["_"] = _
    admin_templates.env.globals["get_lang"] = translator.get_lang
    admin_templates.env.globals["available_langs"] = lambda: translator.available_languages
    admin_templates.env.globals["lang_name"] = translator.get_lang_name

    @app.post("/contact/submit")
    async def submit_contact_form(
        request: Request,
        name: str = Form(...),
        email: str = Form(...),
        message: str = Form(...),
    ):
        clean_name = name.strip()
        clean_email = email.strip()
        clean_message = message.strip()

        if not clean_name or not clean_email or not clean_message:
            return JSONResponse(
                {"ok": False, "error": "Todos los campos son obligatorios."},
                status_code=400,
            )

        record = {
            "id": str(uuid.uuid4())[:8],
            "created_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
            "name": clean_name,
            "email": clean_email,
            "message": clean_message,
            "html_body": "",
            "email_sent": False,
            "email_status": "Pendiente",
        }
        record["html_body"] = build_elaborated_html(record)

        cfg = await _get_plugin_config()
        if cfg.get("auto_send"):
            ok, status_msg = await asyncio.to_thread(_send_email_sync, cfg, record)
            record["email_sent"] = ok
            record["email_status"] = status_msg

        items = _load_messages_json()
        items.insert(0, record)
        _save_messages_json(items)

        accept = request.headers.get("accept", "")
        if "application/json" in accept and "text/html" not in accept:
            return JSONResponse(
                {"ok": True, "id": record["id"], "email_sent": record["email_sent"], "thank_you_msg": cfg.get("thank_you_msg") or 'Muchas gracias por sus comentarios, de ser necesario me pondré en contacto con usted'},
            )

        referer = request.headers.get("referer") or "/"
        sep = "&" if "?" in referer else "?"
        return RedirectResponse(url=f"{referer}{sep}contact_sent=1", status_code=303)

    @app.get("/admin/messages", response_class=HTMLResponse, dependencies=[Depends(get_current_admin)])
    async def admin_messages_page(request: Request):
        cfg = await _get_plugin_config()
        items = _load_messages_json()

        rows_html = ""
        for item in items:
            m_id = html.escape(item.get("id", ""))
            m_date = html.escape(item.get("created_at", ""))
            m_name = html.escape(item.get("name", ""))
            m_email = html.escape(item.get("email", ""))
            m_msg = html.escape(item.get("message", "")).replace("\n", "<br>")
            m_status = html.escape(item.get("email_status", ""))
            badge_bg = "#dcfce7;color:#166534" if item.get("email_sent") else "#fef3c7;color:#92400e"
            m_json_pretty = html.escape(json.dumps(item, ensure_ascii=False, indent=2))
            m_html_elaborated = html.escape(item.get("html_body") or build_elaborated_html(item))

            rows_html += f"""
            <div style="background:#ffffff;border:1px solid #e2e8f0;border-radius:10px;padding:16px;margin-bottom:14px;">
              <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;margin-bottom:8px;">
                <div>
                  <strong>{m_name}</strong> &lt;<a href="mailto:{m_email}">{m_email}</a>&gt;
                  <span style="color:#64748b;font-size:12px;margin-left:8px;">{m_date} · #{m_id}</span>
                </div>
                <div style="display:flex;align-items:center;gap:8px;">
                  <span style="background:{badge_bg};padding:3px 8px;border-radius:999px;font-size:12px;">{m_status}</span>
                  <form method="POST" action="/admin/messages/{m_id}/send-email" style="display:inline;">
                    <button type="submit" style="background:#2563eb;color:#fff;border:0;border-radius:6px;padding:5px 10px;cursor:pointer;font-size:12px;">Enviar HTML por correo</button>
                  </form>
                  <form method="POST" action="/admin/messages/{m_id}/delete" style="display:inline;">
                    <button type="submit" style="background:#dc2626;color:#fff;border:0;border-radius:6px;padding:5px 10px;cursor:pointer;font-size:12px;">Eliminar</button>
                  </form>
                </div>
              </div>
              <p style="margin:8px 0 12px;font-size:14px;">{m_msg}</p>
              <details style="margin-bottom:8px;">
                <summary style="cursor:pointer;font-size:13px;font-weight:600;color:#334155;">Ver HTML formateado</summary>
                <div style="margin-top:8px;border:1px solid #e2e8f0;border-radius:8px;padding:12px;background:#f8fafc;">
                  <iframe srcdoc="{m_html_elaborated}" style="width:100%;height:260px;border:0;background:#fff;"></iframe>
                </div>
              </details>
              <details>
                <summary style="cursor:pointer;font-size:13px;font-weight:600;color:#334155;">Ver JSON</summary>
                <pre style="margin-top:8px;background:#0f172a;color:#e2e8f0;padding:12px;border-radius:8px;font-size:12px;overflow:auto;">{m_json_pretty}</pre>
              </details>
            </div>
            """

        if not rows_html:
            rows_html = '<p style="color:#64748b;">No hay mensajes recibidos todavía.</p>'

        saved_banner = ""
        if request.query_params.get("saved") == "1":
            saved_banner = '<div style="background:#dcfce7;color:#166534;padding:10px 14px;border-radius:8px;margin-bottom:16px;">Configuración guardada.</div>'
        elif request.query_params.get("email_status"):
            saved_banner = f'<div style="background:#e0f2fe;color:#075985;padding:10px 14px;border-radius:8px;margin-bottom:16px;">{html.escape(request.query_params["email_status"])}</div>'

        is_smtp = cfg["mail_provider"] == "smtp"
        is_graph = cfg["mail_provider"] == "msal_graph"

        body_html = f"""
        <div style="max-width:980px;">
          <h1 style="margin-top:0;">Mensajes de contacto</h1>
          {saved_banner}
          <form method="POST" action="/admin/messages/settings" style="background:#ffffff;border:1px solid #e2e8f0;border-radius:10px;padding:18px;margin-bottom:24px;display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:12px;">
            <div style="grid-column:1/-1;"><strong>Ajustes generales de recepción</strong></div>
            <div>
              <label style="display:block;font-size:12px;margin-bottom:4px;">Correo destino</label>
              <input type="email" name="to_email" value="{html.escape(cfg['to_email'])}" placeholder="contacto@example.com" style="width:100%;padding:8px;border:1px solid #cbd5e1;border-radius:6px;">
            </div>
            <div>
              <label style="display:block;font-size:12px;margin-bottom:4px;">Método de envío</label>
              <select name="mail_provider" style="width:100%;padding:8px;border:1px solid #cbd5e1;border-radius:6px;background:#fff;">
                <option value="msal_graph" {"selected" if is_graph else ""}>Microsoft 365 (MSAL + Graph API)</option>
                <option value="smtp" {"selected" if is_smtp else ""}>SMTP tradicional</option>
              </select>
            </div>
            <div style="display:flex;align-items:end;padding-bottom:6px;">
              <label style="font-size:13px;"><input type="checkbox" name="auto_send" {"checked" if cfg["auto_send"] else ""}> Enviar HTML automáticamente al recibir</label>
            </div>

            <div id="m365-provider-fields" style="grid-column:1/-1;display:{'grid' if is_graph else 'none'};grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:12px;border-top:1px solid #e2e8f0;padding-top:10px;margin-top:4px;">
              <div style="grid-column:1/-1;"><strong>Microsoft 365 — MSAL + Graph API (recomendado con 2FA/MFA)</strong></div>
              <div>
                <label style="display:block;font-size:12px;margin-bottom:4px;">Remitente M365 (Sender Email)</label>
                <input type="email" name="ms_sender_email" value="{html.escape(cfg['ms_sender_email'])}" placeholder="no-reply@example.com" style="width:100%;padding:8px;border:1px solid #cbd5e1;border-radius:6px;">
              </div>
              <div>
                <label style="display:block;font-size:12px;margin-bottom:4px;">Tenant ID (Directory ID)</label>
                <input type="text" name="ms_tenant_id" value="{html.escape(cfg['ms_tenant_id'])}" placeholder="xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx" style="width:100%;padding:8px;border:1px solid #cbd5e1;border-radius:6px;">
              </div>
              <div>
                <label style="display:block;font-size:12px;margin-bottom:4px;">Client ID (Application ID)</label>
                <input type="text" name="ms_client_id" value="{html.escape(cfg['ms_client_id'])}" placeholder="xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx" style="width:100%;padding:8px;border:1px solid #cbd5e1;border-radius:6px;">
              </div>
              <div>
                <label style="display:block;font-size:12px;margin-bottom:4px;">Client Secret</label>
                <input type="password" name="ms_client_secret" value="{html.escape(cfg['ms_client_secret'])}" placeholder="Valor del secreto de cliente" style="width:100%;padding:8px;border:1px solid #cbd5e1;border-radius:6px;">
              </div>
              <div style="grid-column:1/-1;">
                <label style="font-size:13px;"><input type="checkbox" name="ms_save_sent" {"checked" if cfg["ms_save_sent"] else ""}> Guardar copia en Elementos enviados del buzón remitente</label>
              </div>
            </div>

            <div id="smtp-provider-fields" style="grid-column:1/-1;display:{'grid' if is_smtp else 'none'};grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:12px;border-top:1px solid #e2e8f0;padding-top:10px;margin-top:4px;">
              <div style="grid-column:1/-1;"><strong>SMTP tradicional</strong></div>
              <div>
                <label style="display:block;font-size:12px;margin-bottom:4px;">SMTP Host</label>
                <input type="text" name="smtp_host" value="{html.escape(cfg['smtp_host'])}" placeholder="smtp.tuproveedor.com" style="width:100%;padding:8px;border:1px solid #cbd5e1;border-radius:6px;">
              </div>
              <div>
                <label style="display:block;font-size:12px;margin-bottom:4px;">SMTP Puerto</label>
                <input type="text" name="smtp_port" value="{html.escape(cfg['smtp_port'])}" placeholder="587" style="width:100%;padding:8px;border:1px solid #cbd5e1;border-radius:6px;">
              </div>
              <div>
                <label style="display:block;font-size:12px;margin-bottom:4px;">SMTP Usuario</label>
                <input type="text" name="smtp_user" value="{html.escape(cfg['smtp_user'])}" style="width:100%;padding:8px;border:1px solid #cbd5e1;border-radius:6px;">
              </div>
              <div>
                <label style="display:block;font-size:12px;margin-bottom:4px;">SMTP Contraseña</label>
                <input type="password" name="smtp_pass" value="{html.escape(cfg['smtp_pass'])}" style="width:100%;padding:8px;border:1px solid #cbd5e1;border-radius:6px;">
              </div>
              <div>
                <label style="display:block;font-size:12px;margin-bottom:4px;">Remitente SMTP (From)</label>
                <input type="text" name="smtp_from" value="{html.escape(cfg['smtp_from'])}" placeholder="no-reply@example.com" style="width:100%;padding:8px;border:1px solid #cbd5e1;border-radius:6px;">
              </div>
              <div style="display:flex;align-items:end;padding-bottom:6px;">
                <label style="font-size:13px;"><input type="checkbox" name="smtp_tls" {"checked" if cfg["smtp_tls"] else ""}> Usar STARTTLS</label>
              </div>
            </div>

            <div style="grid-column:1/-1;display:flex;justify-content:flex-end;padding-top:6px;">
              <button type="submit" style="background:#0f172a;color:#fff;border:0;border-radius:6px;padding:8px 18px;cursor:pointer;">Guardar ajustes</button>
            </div>
          </form>
          {rows_html}
        </div>
        """

        full_page = f"""<!DOCTYPE html>
<html lang="{html.escape(translator.get_lang())}">
<head>
  <meta charset="UTF-8">
  <title>Mensajes | PyCMS Admin</title>
  <link rel="stylesheet" href="/admin/static/admin.css">
</head>
<body>
  <header class="admin-topbar">
    <div class="topbar-left"><a href="/" target="_blank" rel="noopener">🏠 {_("menu_site")}</a></div>
    <div class="topbar-right"><a href="/logout">🚪 {_("menu_logout")}</a></div>
  </header>
  <nav class="admin-sidebar" aria-label="Admin">
    <ul>
      <li><a href="/admin/posts">📌 {_("menu_posts")}</a></li>
      <li class="sidebar-submenu" tabindex="0">
        <span class="sidebar-submenu-label">➕ Crear ▾</span>
        <ul class="sidebar-sublist">
          <li><a href="/admin/post-create">📝 {_("menu_new_post")}</a></li>
          <li><a href="/admin/page-builder">🎨 {_("menu_new_page")}</a></li>
        </ul>
      </li>
      <li class="sidebar-submenu" tabindex="0">
        <span class="sidebar-submenu-label">🛠️ Herramientas ▾</span>
        <ul class="sidebar-sublist">
          <li><a href="/admin/themes">🖌️ {_("menu_themes")}</a></li>
          <li><a href="/admin/media">🖼️ {_("menu_media")}</a></li>
        </ul>
      </li>
      <li><a href="/admin/messages">✉️ Mensajes</a></li>
      <li><a href="/admin/settings">⚙️ {_("menu_settings")}</a></li>
    </ul>
  </nav>
  <main class="admin-main">{body_html}</main>
<script>
(function() {{
  const selectEl = document.querySelector('select[name="mail_provider"]');
  const m365El = document.getElementById('m365-provider-fields');
  const smtpEl = document.getElementById('smtp-provider-fields');
  if (!selectEl || !m365El || !smtpEl) return;
  function syncProviderVisibility() {{
    const val = selectEl.value;
    m365El.style.display = val === 'msal_graph' ? 'grid' : 'none';
    smtpEl.style.display = val === 'smtp' ? 'grid' : 'none';
  }}
  selectEl.addEventListener('change', syncProviderVisibility);
  syncProviderVisibility();
}})();
</script>
</body>
</html>"""
        return HTMLResponse(content=full_page)

    @app.post("/admin/messages/settings", dependencies=[Depends(get_current_admin)])
    async def save_messages_settings(
        to_email: str = Form(""),
        mail_provider: str = Form("msal_graph"),
        auto_send: str = Form(""),
    thank_you_msg: str = Form('Muchas gracias por sus comentarios, de ser necesario me pondré en contacto con usted'),
        ms_sender_email: str = Form(""),
        ms_tenant_id: str = Form(""),
        ms_client_id: str = Form(""),
        ms_client_secret: str = Form(""),
        ms_save_sent: str = Form(""),
        smtp_host: str = Form(""),
        smtp_port: str = Form("587"),
        smtp_user: str = Form(""),
        smtp_pass: str = Form(""),
        smtp_from: str = Form(""),
        smtp_tls: str = Form(""),
    ):
        provider_clean = mail_provider.strip().lower()
        if provider_clean not in ("smtp", "msal_graph"):
            provider_clean = "msal_graph"

        await _save_plugin_config(
            {
                OPT_TO_EMAIL: to_email.strip(),
                OPT_MAIL_PROVIDER: provider_clean,
                OPT_AUTO_SEND: bool(auto_send),
                OPT_THANK_YOU_MSG: (thank_you_msg or "").strip() or 'Muchas gracias por sus comentarios, de ser necesario me pondré en contacto con usted',
                OPT_MS_SENDER_EMAIL: ms_sender_email.strip(),
                OPT_MS_TENANT_ID: ms_tenant_id.strip(),
                OPT_MS_CLIENT_ID: ms_client_id.strip(),
                OPT_MS_CLIENT_SECRET: ms_client_secret,
                OPT_MS_SAVE_SENT: bool(ms_save_sent),
                OPT_SMTP_HOST: smtp_host.strip(),
                OPT_SMTP_PORT: smtp_port.strip() or "587",
                OPT_SMTP_USER: smtp_user.strip(),
                OPT_SMTP_PASS: smtp_pass,
                OPT_SMTP_FROM: smtp_from.strip(),
                OPT_SMTP_TLS: bool(smtp_tls),
            }
        )
        return RedirectResponse(url="/admin/messages?saved=1", status_code=303)

    @app.post("/admin/messages/{msg_id}/send-email", dependencies=[Depends(get_current_admin)])
    async def resend_message_email(msg_id: str):
        items = _load_messages_json()
        cfg = await _get_plugin_config()
        status_msg = "Mensaje no encontrado."
        for item in items:
            if item.get("id") == msg_id:
                if not item.get("html_body"):
                    item["html_body"] = build_elaborated_html(item)
                ok, status_msg = await asyncio.to_thread(_send_email_sync, cfg, item)
                item["email_sent"] = ok
                item["email_status"] = status_msg
                _save_messages_json(items)
                break
        return RedirectResponse(url=f"/admin/messages?email_status={status_msg}", status_code=303)

    @app.post("/admin/messages/{msg_id}/delete", dependencies=[Depends(get_current_admin)])
    async def delete_message(msg_id: str):
        items = [it for it in _load_messages_json() if it.get("id") != msg_id]
        _save_messages_json(items)
        return RedirectResponse(url="/admin/messages", status_code=303)


def _on_cms_init() -> None:
    import __main__

    app_instance = getattr(__main__, "app", None)
    if isinstance(app_instance, FastAPI):
        register_routes(app_instance)


def _render_admin_messages_menu_item(_request=None) -> str:
    return '<li><a href="/admin/messages">✉️ Mensajes</a></li>'


def _on_register_admin_routes(app_instance: FastAPI | None = None) -> None:
    if app_instance is None:
        for mod_name in ("__main__", "main"):
            mod = sys.modules.get(mod_name)
            candidate = getattr(mod, "app", None)
            if isinstance(candidate, FastAPI):
                app_instance = candidate
                break

    if isinstance(app_instance, FastAPI) and not getattr(app_instance, "_contact_form_registered", False):
        try:
            register_routes(app_instance)
            app_instance._contact_form_registered = True
        except Exception as exc:
            logger.error(f"Error al registrar rutas de contact_form: {exc}", exc_info=True)


if not getattr(hooks, "_contact_form_hooks_added", False):
    hooks._contact_form_hooks_added = True
    hooks.add_action("admin_menu_before_settings", _render_admin_messages_menu_item, priority=10)
    hooks.add_action("admin_register_routes", _on_register_admin_routes, priority=10)
_on_register_admin_routes()
