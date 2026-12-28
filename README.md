# Generador de números virtuales

Aplicación web sin registro ni cuentas. Cada visitante recibe una sesión anónima temporal mediante una cookie HttpOnly. Los números y mensajes quedan vinculados a esa sesión.

## Requisitos

- Python 3.11 o superior
- Cuenta de Telnyx con API habilitada
- Perfil de mensajería SMS en Telnyx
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
- TELNYX_MESSAGING_PROFILE_ID
- TELNYX_PUBLIC_KEY
- SESSION_DAYS
- SECURE_COOKIES
- MAX_ACTIVE_NUMBERS_PER_SESSION
- MAX_DAILY_NUMBER_PURCHASES
- MAX_TOTAL_ACTIVE_NUMBERS
- FRONTEND_DIR

## Telnyx

Creá un Messaging Profile, configurá su webhook entrante con la URL pública `/api/webhooks/telnyx` y copiá el identificador del perfil y la clave pública de Telnyx en las variables correspondientes.

La aplicación busca números compatibles con SMS, compra únicamente después de la confirmación del visitante y asigna cada número al perfil SMS. La recepción de mensajes valida la firma Ed25519 del proveedor y evita guardar eventos duplicados.

Cada número vence junto con la sesión anónima. El servidor intenta liberarlo automáticamente al vencer y también permite liberarlo manualmente desde la interfaz.

La compra y el mantenimiento de números pueden generar cargos recurrentes. Los límites actuales son defensas iniciales y no sustituyen protección antiabuso avanzada, facturación ni supervisión del proveedor.

La disponibilidad no garantiza que todos los servicios externos acepten números virtuales.

## Render

El archivo `render.yaml` contiene la configuración de despliegue. Revisá los planes y costos de los recursos antes de aprobar cualquier despliegue.

## Privacidad

No hay cuentas ni números compartidos. Los mensajes se consultan desde la sesión anónima que reservó el número.
