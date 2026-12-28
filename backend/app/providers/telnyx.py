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
            response = await client.get(
                f"{BASE_URL}/available_phone_numbers",
                headers=self.headers,
                params=params
            )
        if response.is_error:
            raise ProviderError("No se pudieron consultar números disponibles.")
        return response.json().get("data", [])

    async def purchase_number(self, phone_number: str):
        if not settings.telnyx_messaging_profile_id:
            raise ProviderError("Falta configurar TELNYX_MESSAGING_PROFILE_ID.")
        payload = {"phone_numbers": [{"phone_number": phone_number}]}
        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.post(
                f"{BASE_URL}/number_orders",
                headers=self.headers,
                json=payload
            )
            if response.is_error:
                raise ProviderError("Telnyx no pudo completar la compra del número.")
            data = response.json().get("data", {})
            records = data.get("phone_numbers", [])
            if not records:
                raise ProviderError("Telnyx no confirmó el número comprado.")
            record = records[0]
            provider_id = record.get("id") or record.get("phone_number_id")
            if not provider_id:
                raise ProviderError("Telnyx no devolvió el identificador del número.")
            configured = await client.patch(
                f"{BASE_URL}/phone_numbers/{provider_id}",
                headers=self.headers,
                json={"messaging_profile_id": settings.telnyx_messaging_profile_id}
            )
            if configured.is_error:
                await client.delete(
                    f"{BASE_URL}/phone_numbers/{provider_id}",
                    headers=self.headers
                )
                raise ProviderError("Telnyx compró el número, pero no pudo asignarlo al perfil SMS. Se solicitó liberar la compra.")
            return record

    async def release_number(self, provider_id: str):
        async with httpx.AsyncClient(timeout=25) as client:
            response = await client.delete(
                f"{BASE_URL}/phone_numbers/{provider_id}",
                headers=self.headers
            )
        if response.is_error:
            raise ProviderError("Telnyx no pudo liberar el número.")
        return True
