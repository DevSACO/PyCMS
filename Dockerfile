# Imagen oficial de Python 3.15 (estable en cualquier CPU)
FROM python:3.15-slim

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

# Parchear paquetes del SO disponibles e instalar dependencias de Python
COPY requirements.txt .
RUN apt-get update \
    && apt-get upgrade -y --no-install-recommends \
    && rm -rf /var/lib/apt/lists/* \
    && pip install --no-cache-dir --upgrade pip setuptools wheel \
    && pip install --no-cache-dir -r requirements.txt \
    && pip uninstall -y pip setuptools wheel \
    && rm -rf /root/.cache/pip /tmp/* /var/tmp/*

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
