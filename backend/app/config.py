import os

class Settings:
    app_name = "Generador de números virtuales"
    database_url = os.getenv("DATABASE_URL", "sqlite:///./app.db")
    telnyx_api_key = os.getenv("TELNYX_API_KEY", "")
    telnyx_connection_id = os.getenv("TELNYX_CONNECTION_ID", "")
    telnyx_public_key = os.getenv("TELNYX_PUBLIC_KEY", "")
    session_cookie = "gnv_session"
    session_days = int(os.getenv("SESSION_DAYS", "1"))
    secure_cookies = os.getenv("SECURE_COOKIES", "true").lower() == "true"
    frontend_dir = os.getenv("FRONTEND_DIR", "../frontend")

settings = Settings()
