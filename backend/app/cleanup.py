import asyncio
from datetime import datetime, timezone
from .database import SessionLocal
from .models import VirtualNumber
from .providers.telnyx import TelnyxProvider, ProviderError

async def cleanup_expired_numbers():
    while True:
        db = SessionLocal()
        try:
            expired = db.query(VirtualNumber).filter(
                VirtualNumber.status == "active",
                VirtualNumber.expires_at <= datetime.now(timezone.utc)
            ).all()
            for number in expired:
                try:
                    await TelnyxProvider().release_number(number.provider_id)
                    number.status = "released"
                    db.commit()
                except ProviderError:
                    db.rollback()
        finally:
            db.close()
        await asyncio.sleep(300)
