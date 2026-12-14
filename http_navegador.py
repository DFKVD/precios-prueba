"""
Cliente HTTP que se presenta como un Chrome real (huella TLS incluida) usando curl_cffi.
Muchas protecciones antibots (Akamai, Cloudflare...) bloquean a `requests` por su huella TLS
aunque el User-Agent diga "Chrome". Si curl_cffi no esta instalado, usa requests.
"""
import time

try:
    from curl_cffi import requests as _http
    _KW = {"impersonate": "chrome"}
except ImportError:            # pragma: no cover
    import requests as _http
    _KW = {}
    print("Aviso: curl_cffi no instalado; uso requests (mas facil de bloquear). pip install curl_cffi")


class Navegador:
    def __init__(self, base, cabeceras=None):
        self.s = _http.Session()
        self.base = base
        self.s.headers.update({"Accept-Language": "es-ES,es;q=0.9", **(cabeceras or {})})
        self.calentado = False

    def calentar(self):
        """Visita la portada una vez para recibir las cookies que pone la web (antibots, consentimiento...)."""
        if not self.calentado:
            try:
                self.s.get(self.base + "/", timeout=30, **_KW)
            except Exception as e:     # noqa: BLE001
                print(f"  aviso al abrir la portada: {e}")
            self.calentado = True

    def get(self, url, params=None, json_=False, reintentos=4, cabeceras=None):
        self.calentar()
        espera = 10
        for intento in range(1, reintentos + 1):
            try:
                r = self.s.get(url, params=params, timeout=30, headers=cabeceras, **_KW)
            except Exception as e:     # noqa: BLE001
                print(f"  error de red ({e}); reintento {intento}/{reintentos}")
                time.sleep(3 * intento)
                continue
            if r.status_code == 429 or r.status_code >= 500:
                print(f"  {r.status_code} en {url}; espero {espera}s")
                time.sleep(espera)
                espera = min(espera * 2, 120)
                continue
            if r.status_code == 403:
                print(f"  403 en {url} | servidor: {r.headers.get('server')} | {r.text[:200]!r}")
                raise RuntimeError("403: la web bloquea esta IP o esta conexion")
            if r.status_code == 404:
                raise LookupError(f"404 en {url}")
            r.raise_for_status()
            if not json_:
                return r.text
            try:
                return r.json()
            except ValueError:
                raise RuntimeError(
                    f"{url} no devuelve datos sino una pagina ({r.text[:120]!r}). Suele ser la "
                    "verificacion antibots: la web no deja pasar a esta IP (pasa con los servidores de "
                    "GitHub). Ejecuta este scraper desde tu ordenador o con un runner propio (ver LEEME).") from None
        raise RuntimeError(f"No se pudo descargar {url}")
