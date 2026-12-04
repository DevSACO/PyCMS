# Imagen oficial de Python 3.15 (estable en cualquier CPU)
FROM python:3.15-slim-bookworm

# Metadatos OCI estándar (se muestran en Docker Hub)
LABEL org.opencontainers.image.title="PyCMS" \
      org.opencontainers.image.description="CMS asíncrono ligero con FastAPI, PostgreSQL, Redis, Editor.js, Alpine.js y Tailwind CSS" \
      org.opencontainers.image.source="https://github.com/DevSACO/PyCMS" \
      org.opencontainers.image.version="0.2612.04.0"

# Evita archivos .pyc y fuerza salida de logs en tiempo real
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    HOST=0.0.0.0 \
    PORT=9080 \
    PYCMS_LANG=es

WORKDIR /app

# Instalar dependencias primero (aprovecha la caché de capas de Docker)
COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r requirements.txt

# Copiar el código de PyCMS
COPY . .

# Crear usuario sin privilegios y asegurar permisos en carpetas editables
RUN useradd --create-home --shell /bin/bash pycms \
    && mkdir -p /app/content/themes /app/content/plugins /app/content/uploads /app/logs \
    && chown -R pycms:pycms /app

USER pycms

EXPOSE 9080

# Volumen persistente para que el usuario agregue sus propios temas y plugins
VOLUME ["/app/content"]

# Verificación de salud del contenedor
HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:9080/')" || exit 1

CMD ["python", "__main__.py"]
