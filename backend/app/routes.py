import base64
import json
import time
from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy.orm import Session
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from .config import settings
from .database import get_db
from .models import VirtualNumber, IncomingMessage
from .security import get_or_create_session
from .providers.telnyx import TelnyxProvider, ProviderError

router = APIRouter(prefix="/api")

@router.get("/session")
def session_info(request: Request, response: Response, db: Session = Depends(get_db)):
    current = get_or_create_session(request, response, db)
    return {"active": True, "expires_at": current.expires_at.isoformat()}

@router.get("/countries")
def countries():
    return [
        {"code": "AR", "name": "Argentina", "dial_code": "+54"},
        {"code": "US", "name": "Estados Unidos", "dial_code": "+1"},
        {"code": "CA", "name": "Canadá", "dial_code": "+1"},
        {"code": "MX", "name": "México", "dial_code": "+52"},
        {"code": "BR", "name": "Brasil", "dial_code": "+55"},
        {"code": "CL", "name": "Chile", "dial_code": "+56"},
        {"code": "CO", "name": "Colombia", "dial_code": "+57"},
        {"code": "GB", "name": "Reino Unido", "dial_code": "+44"},
        {"code": "DE", "name": "Alemania", "dial_code": "+49"},
        {"code": "FR", "name": "Francia", "dial_code": "+33"},
        {"code": "ES", "name": "España", "dial_code": "+34"},
        {"code": "IT", "name": "Italia", "dial_code": "+39"},
        {"code": "PT", "name": "Portugal", "dial_code": "+351"},
        {"code": "NL", "name": "Países Bajos", "dial_code": "+31"},
        {"code": "IE", "name": "Irlanda", "dial_code": "+353"},
        {"code": "PL", "name": "Polonia", "dial_code": "+48"},
        {"code": "AU", "name": "Australia", "dial_code": "+61"},
        {"code": "BD", "name": "Bangladés", "dial_code": "+880"},
        {"code": "KH", "name": "Camboya", "dial_code": "+855"},
        {"code": "CN", "name": "China", "dial_code": "+86"},
        {"code": "HK", "name": "Hong Kong", "dial_code": "+852"},
        {"code": "IN", "name": "India", "dial_code": "+91"},
        {"code": "ID", "name": "Indonesia", "dial_code": "+62"},
        {"code": "JP", "name": "Japón", "dial_code": "+81"},
        {"code": "LA", "name": "Laos", "dial_code": "+856"},
        {"code": "MO", "name": "Macao", "dial_code": "+853"},
        {"code": "MY", "name": "Malasia", "dial_code": "+60"},
        {"code": "NP", "name": "Nepal", "dial_code": "+977"},
        {"code": "PK", "name": "Pakistán", "dial_code": "+92"},
        {"code": "PH", "name": "Filipinas", "dial_code": "+63"},
        {"code": "SG", "name": "Singapur", "dial_code": "+65"},
        {"code": "KR", "name": "Corea del Sur", "dial_code": "+82"},
        {"code": "LK", "name": "Sri Lanka", "dial_code": "+94"},
        {"code": "TW", "name": "Taiwán", "dial_code": "+886"},
        {"code": "TH", "name": "Tailandia", "dial_code": "+66"},
        {"code": "VN", "name": "Vietnam", "dial_code": "+84"}
    ]

@router.get("/numbers/available")
async def available_numbers(country: str, request: Request, response: Response, db: Session = Depends(get_db)):
    get_or_create_session(request, response, db)
    if len(country) != 2 or not country.isalpha():
        raise HTTPException(400, "Código de país inválido.")
    try:
        items = await TelnyxProvider().available_numbers(country)
        return [{
            "phone_number": item.get("phone_number"),
            "price": (
                item.get("cost", {}).get("amount")
                or item.get("cost_information", {}).get("monthly_cost")
                or item.get("cost_information", {}).get("upfront_cost")
            ),
            "currency": (
                item.get("cost", {}).get("currency")
                or item.get("cost_information", {}).get("currency", "USD")
            ),
            "number_type": item.get("phone_number_type", "local")
        } for item in items if item.get("phone_number")]
    except ProviderError as exc:
        raise HTTPException(503, str(exc))

@router.post("/numbers/reserve")
async def reserve_number(payload: dict, request: Request, response: Response, db: Session = Depends(get_db)):
    current = get_or_create_session(request, response, db)
    phone_number = str(payload.get("phone_number", "")).strip()
    country = str(payload.get("country", "")).upper()
    if not phone_number.startswith("+") or len(phone_number) < 8 or len(country) != 2 or not country.isalpha():
        raise HTTPException(400, "Número o país inválido.")
    active_for_session = db.query(VirtualNumber).filter(
        VirtualNumber.session_id == current.id,
        VirtualNumber.status == "active"
    ).count()
    if active_for_session >= settings.max_active_numbers_per_session:
        raise HTTPException(429, "Tu sesión ya alcanzó el límite de números activos.")
    active_total = db.query(VirtualNumber).filter(VirtualNumber.status == "active").count()
    if active_total >= settings.max_total_active_numbers:
        raise HTTPException(503, "Por el momento no hay cupos de números disponibles.")
    since = datetime.now(timezone.utc) - timedelta(days=1)
    daily_total = db.query(VirtualNumber).filter(VirtualNumber.created_at >= since).count()
    if daily_total >= settings.max_daily_number_purchases:
        raise HTTPException(503, "Se alcanzó el límite diario de nuevas reservas.")
    existing = db.query(VirtualNumber).filter(VirtualNumber.phone_number == phone_number).first()
    if existing:
        raise HTTPException(409, "Ese número ya está reservado.")
    try:
        purchased = await TelnyxProvider().purchase_number(phone_number)
    except ProviderError as exc:
        raise HTTPException(502, str(exc))
    provider_id = purchased.get("id") or purchased.get("phone_number_id")
    if not provider_id:
        raise HTTPException(502, "Telnyx no devolvió el identificador del número.")
    item = VirtualNumber(
        session_id=current.id,
        phone_number=phone_number,
        country_code=country,
        provider_id=provider_id,
        expires_at=current.expires_at
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return {
        "id": item.id,
        "phone_number": item.phone_number,
        "status": item.status,
        "expires_at": item.expires_at.isoformat()
    }

@router.get("/numbers/mine")
def my_numbers(request: Request, response: Response, db: Session = Depends(get_db)):
    current = get_or_create_session(request, response, db)
    items = db.query(VirtualNumber).filter(
        VirtualNumber.session_id == current.id,
        VirtualNumber.status == "active"
    ).order_by(VirtualNumber.created_at.desc()).all()
    return [{
        "id": item.id,
        "phone_number": item.phone_number,
        "country": item.country_code,
        "expires_at": item.expires_at.isoformat()
    } for item in items]

@router.delete("/numbers/{number_id}")
async def release_number(number_id: int, request: Request, response: Response, db: Session = Depends(get_db)):
    current = get_or_create_session(request, response, db)
    number = db.query(VirtualNumber).filter(
        VirtualNumber.id == number_id,
        VirtualNumber.session_id == current.id,
        VirtualNumber.status == "active"
    ).first()
    if not number:
        raise HTTPException(404, "Número no encontrado en esta sesión.")
    try:
        await TelnyxProvider().release_number(number.provider_id)
    except ProviderError as exc:
        raise HTTPException(502, str(exc))
    number.status = "released"
    db.commit()
    return {"released": True, "phone_number": number.phone_number}

@router.get("/numbers/{number_id}/messages")
def messages(number_id: int, request: Request, response: Response, db: Session = Depends(get_db)):
    current = get_or_create_session(request, response, db)
    number = db.query(VirtualNumber).filter(
        VirtualNumber.id == number_id,
        VirtualNumber.session_id == current.id,
        VirtualNumber.status == "active"
    ).first()
    if not number:
        raise HTTPException(404, "Número no encontrado en esta sesión.")
    items = db.query(IncomingMessage).filter(
        IncomingMessage.number_id == number.id
    ).order_by(IncomingMessage.received_at.desc()).limit(100).all()
    return [{
        "id": item.id,
        "sender": item.sender,
        "body": item.body,
        "received_at": item.received_at.isoformat()
    } for item in items]

@router.post("/webhooks/telnyx")
async def telnyx_webhook(request: Request, db: Session = Depends(get_db)):
    body = await request.body()
    signature = request.headers.get("telnyx-signature-ed25519", "")
    timestamp = request.headers.get("telnyx-timestamp", "")
    if not settings.telnyx_public_key or not signature or not timestamp:
        raise HTTPException(401, "Firma del proveedor ausente.")
    try:
        if abs(time.time() - int(timestamp)) > 300:
            raise ValueError("Timestamp vencido")
        public_key = Ed25519PublicKey.from_public_bytes(base64.b64decode(settings.telnyx_public_key, validate=True))
        public_key.verify(
            base64.b64decode(signature, validate=True),
            timestamp.encode() + b"|" + body
        )
    except Exception:
        raise HTTPException(401, "Firma del proveedor inválida.")
    try:
        event = json.loads(body)
        data = event.get("data", {})
        payload = data.get("payload", {})
        if data.get("event_type") != "message.received":
            return {"received": True}
        destination = payload.get("to", [])
        destination_number = destination[0].get("phone_number") if isinstance(destination, list) and destination else payload.get("to")
        source = payload.get("from", {})
        sender = source.get("phone_number", "") if isinstance(source, dict) else str(source)
        message_id = data.get("id")
        text_body = payload.get("text", "")
        number = db.query(VirtualNumber).filter(
            VirtualNumber.phone_number == destination_number,
            VirtualNumber.status == "active"
        ).first()
        if number and message_id:
            exists = db.query(IncomingMessage).filter(IncomingMessage.provider_message_id == message_id).first()
            if not exists:
                db.add(IncomingMessage(
                    number_id=number.id,
                    provider_message_id=message_id,
                    sender=sender,
                    body=text_body
                ))
                db.commit()
    except Exception:
        db.rollback()
        raise HTTPException(400, "Evento inválido.")
    return {"received": True}
