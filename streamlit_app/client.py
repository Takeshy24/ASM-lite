import os
import httpx


class APIError(RuntimeError):
    def __init__(self, message, status=None):
        super().__init__(message)
        self.status = status


def request(path, token=None, method='GET', payload=None, binary=False):
    base = os.getenv('ASM_API_URL', 'http://127.0.0.1:8001').rstrip('/')
    headers = {'Authorization': 'Bearer ' + token} if token else {}
    try:
        response = httpx.request(method, base + path, json=payload, headers=headers,
                                 timeout=httpx.Timeout(900, connect=5), follow_redirects=False, trust_env=False)
    except httpx.HTTPError as exc:
        raise APIError('No se pudo conectar con FastAPI. Compruebe el estado de la API.') from exc
    if not response.is_success:
        try:
            detail = response.json().get('detail', 'La operación fue rechazada')
        except ValueError:
            detail = 'La operación fue rechazada'
        if isinstance(detail, list):
            detail = '; '.join(str(v.get('msg', 'Entrada inválida')) for v in detail)
        raise APIError(str(detail), response.status_code)
    return response.content if binary else response.json()
