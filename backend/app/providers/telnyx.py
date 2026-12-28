import httpx
from ..config import settings

BASE_URL = "https://api.telnyx.com/v2"

class ProviderError(Exception):
    pass

class TelnyxProvider:
    def __init__(self):
        if not settings.telnyx_api_key:
            raise ProviderError("El proveedor telefónico no está configurado.")
        self.headers = {
            "Authorization": f"Bearer {settings.telnyx_api_key}",
            "Content-Type": "application/json"
        }

    async def available_numbers(self, country_code: str, limit: int = 20):
        params = {
            "filter[country_code]": country_code.upper(),
            "filter[phone_number_type]": "local",
            "filter[limit]": min(max(limit, 1), 50),
            "filter[features]": "sms"
        }
        async with httpx.AsyncClient(timeout=20) as client:
            response = await client.get(f"{BASE_URL}/available_phone_numbers", headers=self.headers, params=params)
        if response.is_error:
            raise ProviderError("No se pudieron consultar números disponibles.")
        return response.json().get("data", [])

    async def purchase_number(self, phone_number: str):
        payload = {"phone_number": phone_number}
        if settings.telnyx_connection_id:
            payload["connection_id"] = settings.telnyx_connection_id
        async with httpx.AsyncClient(timeout=25) as client:
            response = await client.post(f"{BASE_URL}/number_orders", headers=self.headers, json={"phone_numbers": [payload]})
        if response.is_error:
            raise ProviderError("El proveedor no pudo reservar ese número.")
        data = response.json().get("data", {})
        records = data.get("phone_numbers", [])
        if not records:
            raise ProviderError("El proveedor no confirmó la reserva.")
        return records[0]
