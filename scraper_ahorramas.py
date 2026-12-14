#!/usr/bin/env python3
"""
Precios de Ahorramas (ahorramas.com, tienda hecha con Salesforce Commerce Cloud). Guarda data/ahorramas.json.

Uso:
    python scraper_ahorramas.py --prueba   # lee UNA categoria y dice cuantos productos entiende por pagina
    python scraper_ahorramas.py            # descarga todo

Por que es mas rapido que el anterior:
  - pide TAM_PAGINA (96) productos por peticion en vez de 24  -> 4 veces menos peticiones
  - lee HILOS categorias a la vez                              -> ~4 veces menos tiempo
  - pausa corta entre peticiones (0,3 s en vez de 1,5-2,5 s)
Si la web empieza a responder 429 (demasiadas peticiones), baja HILOS o sube PAUSA.
"""
import random
import re
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup

from comun import formato, guardar, num

BASE = "https://www.ahorramas.com"
TIENDA = "Ahorramás"
PREFIJO = "ahorramas:"
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; uso-personal)"}
RAIZ = {"frescos", "alimentacion", "bebidas", "lacteos", "limpieza",
        "cuidado-personal", "congelados", "hogar", "bebe", "mascotas"}
TAM_PAGINA = 96
HILOS = 4
PAUSA = 0.3
MAX_REINTENTOS = 4
MIN_PRODUCTOS = 1000

PRECIO = r"(\d{1,3}(?:\.\d{3})*,\d{2})\s*€"
RE_UNIDAD = re.compile(PRECIO + r"\s*/\s*([A-Za-zÁÉÍÓÚáéíóúÑñ.]+)")
RE_PRECIO = re.compile(PRECIO + r"(?!\s*/)")
RE_TOTAL = re.compile(r"\((\d+)\s+productos?\)")

_local = threading.local()


def sesion():
    if not hasattr(_local, "s"):
        _local.s = requests.Session()
        _local.s.headers.update(HEADERS)
    return _local.s


def get(url, params=None):
    espera = 10
    for intento in range(1, MAX_REINTENTOS + 1):
        try:
            r = sesion().get(url, params=params, timeout=30)
            if r.status_code == 429 or r.status_code >= 500:
                pedido = r.headers.get("Retry-After", "")
                seg = min(max(int(pedido) if pedido.isdigit() else espera, espera), 120)
                print(f"  {r.status_code} en {url}; espero {seg}s")
                time.sleep(seg)
                espera *= 2
                continue
            r.raise_for_status()
            return r.text
        except requests.RequestException as e:
            print(f"  error de red ({e}); reintento {intento}/{MAX_REINTENTOS}")
            time.sleep(3 * intento)
    raise RuntimeError(f"No se pudo descargar {url}")


def _valor(tag):
    if tag is None:
        return None
    if tag.get("content"):
        v = num(tag["content"])
        if v is not None:
            return v
    m = RE_PRECIO.search(re.sub(r"\s+", "", tag.get_text(" ", strip=True)))
    return num(m.group(1)) if m else None


def categoria_de(soup):
    nombres = []
    for x in soup.select('[class*="breadcrumb"] a'):
        t = re.sub(r"\s+", " ", x.get_text(" ", strip=True))
        if t and t not in nombres and t.lower() not in ("inicio", "home"):
            nombres.append(t)
    return " > ".join(nombres) or None


def profundidad(c):
    return c.count(">") + 1 if c else 0


def fusionar(destino, nuevos):
    for pid, p in nuevos.items():
        v = destino.get(pid)
        if v is None or profundidad(p.get("c")) > profundidad(v.get("c")):
            destino[pid] = p


def parsear(soup, categoria):
    productos = {}
    for tile in soup.find_all("div", class_="product", attrs={"data-pid": True}):
        pid = tile["data-pid"].strip()
        if not pid or PREFIJO + pid in productos:
            continue
        precio = _valor(tile.select_one("span.sales span.value"))
        if precio is None:
            continue
        titulo = tile.select_one("h2.product-name-gtm") or tile.select_one("h2")
        img = tile.select_one("img.tile-image")
        nombre = titulo.get_text(" ", strip=True) if titulo else (img.get("alt", "") if img else "")
        if not nombre:
            continue
        anterior = _valor(tile.select_one("span.strike-through.list span.value"))
        ref, fmt = None, None
        for u in tile.select("span.unit-price-per-unit"):
            m = RE_UNIDAD.search(re.sub(r"\s+", " ", u.get_text(" ", strip=True)))
            if m:
                ref, fmt = num(m.group(1)), formato(m.group(2))
        src = (img.get("src") or img.get("data-src")) if img else None
        productos[PREFIJO + pid] = {
            "i": PREFIJO + pid, "s": TIENDA, "n": nombre, "p": precio, "r": ref, "f": fmt,
            "o": anterior if anterior and anterior > precio else None,
            "m": (urljoin(BASE + "/", src).split("?")[0] + "?sw=200&sh=200&sm=fit") if src else None,
            "c": categoria,
        }
    return productos


def descargar_categoria(url):
    """Pagina con ?start=&sz= . Avanza segun los productos que devuelva cada pagina,
    por si la web limita sz a menos de TAM_PAGINA."""
    vistos, esperado, categoria, inicio = {}, None, None, 0
    while inicio < 5000:
        html = get(url, {"start": inicio, "sz": TAM_PAGINA})
        if "fuera de servicio" in html and "data-pid" not in html:
            raise SystemExit("Ahorramas muestra el aviso 'compra online temporalmente fuera de servicio'. "
                             "No es un fallo del script: hay que esperar a que vuelva la tienda online.")
        soup = BeautifulSoup(html, "html.parser")
        if esperado is None:
            m = RE_TOTAL.search(soup.get_text(" ", strip=True))
            esperado = int(m.group(1)) if m else None
            categoria = categoria_de(soup)
        pagina = parsear(soup, categoria)
        nuevos = [k for k in pagina if k not in vistos]
        fusionar(vistos, pagina)
        time.sleep(PAUSA + random.random() * PAUSA)
        if not nuevos or (esperado and len(vistos) >= esperado):
            break
        inicio += len(pagina)
    return vistos, esperado


def categorias():
    soup = BeautifulSoup(get(BASE + "/"), "html.parser")
    urls = set()
    for a in soup.find_all("a", href=True):
        href = urljoin(BASE + "/", a["href"]).split("#")[0].split("?")[0]
        ruta = urlparse(href)
        partes = [p for p in ruta.path.split("/") if p]
        if (ruta.netloc.endswith("ahorramas.com") and partes and partes[0] in RAIZ
                and not ruta.path.endswith(".html") and "ver-todo" not in partes[-1]):
            urls.add(f"{BASE}/{'/'.join(partes)}/")
    return urls


def leer(url, todas):
    prods, esperado = descargar_categoria(url)
    if esperado and len(prods) < esperado:
        print(f"  {url}: {len(prods)} de {esperado}; leo las subcategorias")
        for sub in sorted(x for x in todas if x.startswith(url) and x != url):
            fusionar(prods, descargar_categoria(sub)[0])
    print(f"  {url}: {len(prods)} productos")
    return prods


def prueba():
    url = BASE + "/lacteos/leche/"
    t = time.time()
    prods, esperado = descargar_categoria(url)
    print(f"{url}: {len(prods)} productos (la web dice {esperado}) en {time.time() - t:.1f}s")
    for p in list(prods.values())[:5]:
        print(f"  {p['n']}: {p['p']} € | {p['c']} | {p['m']}")


def main():
    if "--prueba" in sys.argv:
        return prueba()
    inicio = time.time()
    todas = categorias()
    nivel2 = sorted(u for u in todas if len([p for p in urlparse(u).path.split("/") if p]) == 2)
    if not nivel2:
        raise SystemExit("No encontre categorias en la portada; la web habra cambiado.")
    print(f"{len(nivel2)} categorias, {HILOS} a la vez")

    encontrados, fallidas = {}, []
    with ThreadPoolExecutor(HILOS) as pool:
        futuros = {pool.submit(leer, u, todas): u for u in nivel2}
        for fut in as_completed(futuros):
            try:
                fusionar(encontrados, fut.result())
            except RuntimeError as e:
                print(f"  FALLO {futuros[fut]}: {e}")
                fallidas.append(futuros[fut])
    print(f"Descarga en {time.time() - inicio:.0f}s; {len(fallidas)} categorias fallidas")
    guardar("ahorramas", PREFIJO, encontrados, completo=not fallidas, min_productos=MIN_PRODUCTOS)


if __name__ == "__main__":
    main()
