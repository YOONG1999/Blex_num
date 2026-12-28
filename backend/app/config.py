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
    telnyx_messaging_profile_id = os.getenv("TELNYX_MESSAGING_PROFILE_ID", "")
    telnyx_public_key = os.getenv("TELNYX_PUBLIC_KEY", "")
    session_cookie = "gnv_session"
    session_days = max(1, min(int(os.getenv("SESSION_DAYS", "1")), 7))
    secure_cookies = os.getenv("SECURE_COOKIES", "true").lower() == "true"
    frontend_dir = os.getenv("FRONTEND_DIR", "../frontend")
    max_active_numbers_per_session = max(1, int(os.getenv("MAX_ACTIVE_NUMBERS_PER_SESSION", "1")))
    max_daily_number_purchases = max(1, int(os.getenv("MAX_DAILY_NUMBER_PURCHASES", "10")))
    max_total_active_numbers = max(1, int(os.getenv("MAX_TOTAL_ACTIVE_NUMBERS", "20")))

settings = Settings()
