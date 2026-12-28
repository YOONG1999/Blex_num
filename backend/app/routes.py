import base64
import json
import time
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy.orm import Session
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from ..config import settings
from ..database import get_db
from ..models import VirtualNumber, IncomingMessage
from ..security import get_or_create_session
from ..providers.telnyx import TelnyxProvider, ProviderError

router = APIRouter(prefix="/api")

@router.get("/session")
def session_info(request: Request, response: Response, db: Session = Depends(get_db)):
    current = get_or_create_session(request, response, db)
    return {"active": True, "expires_at": current.expires_at.isoformat()}

@router.get("/countries")
def countries():
    return [
        {"code": "US", "name": "Estados Unidos", "dial_code": "+1"},
        {"code": "CA", "name": "Canadá", "dial_code": "+1"},
        {"code": "GB", "name": "Reino Unido", "dial_code": "+44"},
        {"code": "DE", "name": "Alemania", "dial_code": "+49"},
        {"code": "FR", "name": "Francia", "dial_code": "+33"},
        {"code": "ES", "name": "España", "dial_code": "+34"},
        {"code": "NL", "name": "Países Bajos", "dial_code": "+31"},
        {"code": "AU", "name": "Australia", "dial_code": "+61"}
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
            "monthly_cost": item.get("cost_information", {}).get("monthly_cost"),
            "setup_cost": item.get("cost_information", {}).get("upfront_cost"),
            "currency": item.get("cost_information", {}).get("currency", "USD")
        } for item in items if item.get("phone_number")]
    except ProviderError as exc:
        raise HTTPException(503, str(exc))

@router.post("/numbers/reserve")
async def reserve_number(payload: dict, request: Request, response: Response, db: Session = Depends(get_db)):
    current = get_or_create_session(request, response, db)
    phone_number = str(payload.get("phone_number", "")).strip()
    country = str(payload.get("country", "")).upper()
    if not phone_number.startswith("+") or len(phone_number) < 8 or len(country) != 2:
        raise HTTPException(400, "Número o país inválido.")
    existing = db.query(VirtualNumber).filter(VirtualNumber.phone_number == phone_number).first()
    if existing:
        raise HTTPException(409, "Ese número ya está reservado.")
    try:
        purchased = await TelnyxProvider().purchase_number(phone_number)
    except ProviderError as exc:
        raise HTTPException(502, str(exc))
    provider_id = purchased.get("id") or purchased.get("phone_number_id")
    if not provider_id:
        raise HTTPException(502, "El proveedor no devolvió el identificador del número.")
    item = VirtualNumber(
        session_id=current.id,
        phone_number=phone_number,
        country_code=country,
        provider_id=provider_id
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return {"id": item.id, "phone_number": item.phone_number, "status": item.status}

@router.get("/numbers/mine")
def my_numbers(request: Request, response: Response, db: Session = Depends(get_db)):
    current = get_or_create_session(request, response, db)
    items = db.query(VirtualNumber).filter(
        VirtualNumber.session_id == current.id,
        VirtualNumber.status == "active"
    ).order_by(VirtualNumber.created_at.desc()).all()
    return [{"id": item.id, "phone_number": item.phone_number, "country": item.country_code} for item in items]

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
        public_key = Ed25519PublicKey.from_public_bytes(base64.b64decode(settings.telnyx_public_key))
        public_key.verify(base64.b64decode(signature), timestamp.encode() + b"|" + body)
    except Exception:
        raise HTTPException(401, "Firma del proveedor inválida.")
    try:
        event = json.loads(body)
        data = event.get("data", {})
        payload = data.get("payload", {})
        event_type = data.get("event_type", "")
        if event_type not in ("message.received", "messaging.message.received"):
            return {"received": True}
        destination = payload.get("to", [])
        destination_number = destination[0].get("phone_number") if isinstance(destination, list) and destination else payload.get("to")
        source = payload.get("from", {})
        sender = source.get("phone_number", "") if isinstance(source, dict) else str(source)
        message_id = data.get("id") or payload.get("id")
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
