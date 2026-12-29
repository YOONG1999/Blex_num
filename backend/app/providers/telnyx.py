import httpx
from ..config import settings

BASE_URL = "https://api.telnyx.com/v2"
NUMBER_TYPES = ("local", "mobile", "national", "toll_free", "shared_cost")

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

    @staticmethod
    def _error_detail(response):
        try:
            payload = response.json()
        except ValueError:
            return response.text[:300].strip() or "Sin detalle adicional."
        errors = payload.get("errors", []) if isinstance(payload, dict) else []
        details = []
        for error in errors[:3]:
            if not isinstance(error, dict):
                continue
            parts = [str(value) for value in (error.get("code"), error.get("title"), error.get("detail")) if value]
            if parts:
                details.append(": ".join(parts))
        return " | ".join(details)[:500] or "Telnyx no devolvió detalles."

    async def _country_sms_types(self, client, country_code):
        response = await client.get(
            f"{BASE_URL}/country_coverage/countries/{country_code.upper()}",
            headers=self.headers
        )
        if response.is_error:
            raise ProviderError(
                f"No se pudo consultar la cobertura de {country_code.upper()} en Telnyx. "
                f"HTTP {response.status_code} - {self._error_detail(response)}"
            )
        try:
            coverage = response.json().get("data", {})
        except ValueError:
            raise ProviderError("Telnyx devolvió una respuesta de cobertura inválida.")

        if not coverage.get("numbers"):
            return []

        supported = set(coverage.get("phone_number_type") or [])
        available = []
        for number_type in NUMBER_TYPES:
            if number_type not in supported:
                continue
            type_data = coverage.get(number_type) or {}
            features = type_data.get("features") or coverage.get("features") or []
            if "sms" in features:
                available.append(number_type)
        return available

    async def available_numbers(self, country_code: str, limit: int = 20):
        results = {}
        failures = []
        async with httpx.AsyncClient(timeout=20) as client:
            number_types = await self._country_sms_types(client, country_code)
            if not number_types:
                raise ProviderError(
                    f"Telnyx no ofrece actualmente tipos de números con SMS para {country_code.upper()}."
                )

            for number_type in number_types:
                params = {
                    "filter[country_code]": country_code.upper(),
                    "filter[phone_number_type]": number_type,
                    "filter[limit]": min(max(limit, 1), 50)
                }
                try:
                    response = await client.get(
                        f"{BASE_URL}/available_phone_numbers",
                        headers=self.headers,
                        params=params
                    )
                except httpx.RequestError as exc:
                    failures.append(f"{number_type}: conexión ({type(exc).__name__})")
                    continue

                if response.is_error:
                    failures.append(
                        f"{number_type}: HTTP {response.status_code} - {self._error_detail(response)}"
                    )
                    continue

                try:
                    data = response.json().get("data", [])
                except ValueError:
                    failures.append(f"{number_type}: respuesta JSON inválida.")
                    continue

                for item in data:
                    phone_number = item.get("phone_number")
                    if phone_number:
                        results[phone_number] = item

                if results:
                    break

        if not results and failures:
            if any("HTTP 401" in failure or "HTTP 403" in failure for failure in failures):
                raise ProviderError("Telnyx rechazó la API Key o sus permisos. " + " || ".join(failures[:3]))
            raise ProviderError("No hay inventario SMS disponible en Telnyx para este país. " + " || ".join(failures[:3]))

        return list(results.values())[:limit]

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
                raise ProviderError("Telnyx no pudo completar la compra del número. " + self._error_detail(response))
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
                raise ProviderError("Telnyx compró el número, pero no pudo asignarlo al perfil SMS. Se solicitó liberar la compra. " + self._error_detail(configured))
            return record

    async def release_number(self, provider_id: str):
        async with httpx.AsyncClient(timeout=25) as client:
            response = await client.delete(
                f"{BASE_URL}/phone_numbers/{provider_id}",
                headers=self.headers
            )
        if response.is_error:
            raise ProviderError("Telnyx no pudo liberar el número. " + self._error_detail(response))
        return True
