# Generador de números virtuales

Aplicación web sin registro ni cuentas. Cada visitante recibe una sesión anónima temporal mediante una cookie HttpOnly. Los números y mensajes quedan vinculados a esa sesión.

## Requisitos

- Python 3.11 o superior
- Cuenta de Telnyx con API habilitada
- PostgreSQL para producción

## Configuración local

Desde la carpeta backend:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload
```

En Windows PowerShell, activá el entorno con `.venv\Scripts\Activate.ps1`.

## Variables

- DATABASE_URL
- TELNYX_API_KEY
- TELNYX_CONNECTION_ID
- TELNYX_PUBLIC_KEY
- SESSION_DAYS
- SECURE_COOKIES
- FRONTEND_DIR

## Telnyx

Configurá recepción de SMS y un webhook HTTPS en `/api/webhooks/telnyx`. La aplicación valida la firma Ed25519 del proveedor. La compra de un número ocurre únicamente al confirmar la reserva desde la interfaz y puede generar cargos.

La disponibilidad no garantiza que todos los servicios externos acepten números virtuales.

## Render

El archivo `render.yaml` contiene la configuración de despliegue. Revisá los planes y costos de los recursos antes de aprobar cualquier despliegue.

## Privacidad

No hay cuentas ni números compartidos. Los mensajes se consultan desde la sesión anónima que reservó el número.