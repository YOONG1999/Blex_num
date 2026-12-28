import os

database_url = os.getenv("DATABASE_URL", "sqlite:///./app.db")
if database_url.startswith("postgres://"):
    database_url = database_url.replace("postgres://", "postgresql+psycopg://", 1)
elif database_url.startswith("postgresql://"):
    database_url = database_url.replace("postgresql://", "postgresql+psycopg://", 1)

class Settings:
    app_name = "Generador de números virtuales"
    database_url = database_url
    telnyx_api_key = os.getenv("TELNYX_API_KEY", "")
    telnyx_connection_id = os.getenv("TELNYX_CONNECTION_ID", "")
    telnyx_public_key = os.getenv("TELNYX_PUBLIC_KEY", "")
    session_cookie = "gnv_session"
    session_days = int(os.getenv("SESSION_DAYS", "1"))
    secure_cookies = os.getenv("SECURE_COOKIES", "true").lower() == "true"
    frontend_dir = os.getenv("FRONTEND_DIR", "../frontend")

settings = Settings()
