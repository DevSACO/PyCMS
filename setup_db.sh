#!/usr/bin/env bash
set -euo pipefail

# Ruta al archivo .env (por defecto en el mismo directorio del script)
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ENV_FILE="${1:-$SCRIPT_DIR/.env}"

if [[ ! -f "$ENV_FILE" ]]; then
    echo "Error: No se encontró el archivo $ENV_FILE" >&2
    exit 1
fi

# Lee variables clave-valor sin hacer `source` (evita problemas con caracteres especiales como + o $)
get_env_var() {
    local key="$1"
    local line
    line=$(grep -E "^[[:space:]]*${key}=" "$ENV_FILE" | tail -n 1 || true)
    # Elimina el prefijo KEY= y posibles comillas simples/dobles envolventes
    line="${line#*=}"
    line="${line%\"}"
    line="${line#\"}"
    line="${line%\'}"
    line="${line#\'}"
    printf '%s' "$line"
}

DB_USER="$(get_env_var "POSTGRES_USER")"
DB_PASS="$(get_env_var "POSTGRES_PASSWORD")"
DB_NAME="$(get_env_var "POSTGRES_DB")"

if [[ -z "$DB_USER" || -z "$DB_PASS" || -z "$DB_NAME" ]]; then
    echo "Error: Faltan POSTGRES_USER, POSTGRES_PASSWORD o POSTGRES_DB en $ENV_FILE" >&2
    exit 1
fi

# Escapa comillas simples para evitar errores de sintaxis en SQL
DB_PASS_ESCAPED="${DB_PASS//\'/\'\'}"

echo "Configurando usuario '$DB_USER' y base de datos '$DB_NAME' en PostgreSQL..."

# 1. Crear o actualizar contraseña del usuario (se ejecuta desde /tmp para evitar warnings de permisos de directorio)
(
    cd /tmp
    sudo -u postgres psql -v ON_ERROR_STOP=1 <<SQL
DO \$\$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_catalog.pg_roles WHERE rolname = '${DB_USER}') THEN
        CREATE USER "${DB_USER}" WITH PASSWORD '${DB_PASS_ESCAPED}';
    ELSE
        ALTER USER "${DB_USER}" WITH PASSWORD '${DB_PASS_ESCAPED}';
    END IF;
END
\$\$;
SQL
)

# 2. Crear la base de datos si no existe (CREATE DATABASE no puede ir dentro de un bloque DO)
DB_EXISTS=$(cd /tmp && sudo -u postgres psql -tAc "SELECT 1 FROM pg_database WHERE datname = '${DB_NAME}'")

if [[ "$DB_EXISTS" != "1" ]]; then
    (
        cd /tmp
        sudo -u postgres psql -v ON_ERROR_STOP=1 -c "CREATE DATABASE \"${DB_NAME}\" OWNER \"${DB_USER}\";"
    )
    echo "✅ Base de datos '$DB_NAME' creada y asignada a '$DB_USER'."
else
    (
        cd /tmp
        sudo -u postgres psql -v ON_ERROR_STOP=1 -c "ALTER DATABASE \"${DB_NAME}\" OWNER TO \"${DB_USER}\";"
    )
    echo "✅ La base de datos '$DB_NAME' ya existía; propietario verificado."
fi
