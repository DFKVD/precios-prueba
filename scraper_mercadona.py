#!/usr/bin/env python3
"""
Catalogo de Mercadona desde su API JSON (tienda.mercadona.es/api). Guarda data/mercadona.json.

Uso:
    python scraper_mercadona.py            # almacen de Madrid (mad1)
    python scraper_mercadona.py bcn1       # otro almacen
"""
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

import requests

from comun import guardar, num

BASE = "https://tienda.mercadona.es/api"
WH = sys.argv[1] if len(sys.argv) > 1 else "mad1"
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; uso-personal)"}
HILOS = 4            # peticiones a la vez (no subir mucho)
MIN_PRODUCTOS = 1000


def get(path):
    url = f"{BASE}{path}?lang=es&wh={WH}"
    for intento in range(4):
        try:
            r = requests.get(url, headers=HEADERS, timeout=30)
            if r.status_code == 429:
                time.sleep(10 * (intento + 1))
                continue
            r.raise_for_status()
            return r.json()
        except requests.RequestException as e:
            print(f"  reintento {intento + 1} ({e})")
            time.sleep(2 * (intento + 1))
    raise RuntimeError(f"No se pudo descargar {url}")


def leer_subcategoria(top, sub):
    productos = {}
    for grupo in get(f"/categories/{sub['id']}/").get("categories", []):
        for p in grupo.get("products", []):
            pi = p.get("price_instructions", {})
            precio = num(pi.get("unit_price"))
            if precio is None:
                continue
            anterior = num(pi.get("previous_unit_price"))
            pid = f"mercadona:{p['id']}"
            productos[pid] = {
                "i": pid,
                "s": "Mercadona",
                "n": (p.get("display_name") or "").strip(),
                "p": precio,
                "r": num(pi.get("reference_price")),
                "f": pi.get("reference_format"),
                "o": anterior if anterior and anterior > precio else None,
                "m": p.get("thumbnail"),
                "c": " > ".join(x for x in (top.get("name"), sub.get("name"), grupo.get("name")) if x),
            }
    time.sleep(0.2)
    return productos


def main():
    inicio = time.time()
    tareas = [(top, sub) for top in get("/categories/")["results"] for sub in top.get("categories", [])]
    print(f"{len(tareas)} subcategorias")
    productos, fallos = {}, 0
    with ThreadPoolExecutor(HILOS) as pool:
        futuros = {pool.submit(leer_subcategoria, t, s): s["name"] for t, s in tareas}
        for fut in as_completed(futuros):
            try:
                productos.update(fut.result())
            except RuntimeError as e:
                fallos += 1
                print(f"  FALLO en {futuros[fut]}: {e}")
    print(f"Descarga en {time.time() - inicio:.0f}s")
    guardar("mercadona", "mercadona:", productos, completo=fallos == 0, min_productos=MIN_PRODUCTOS)


if __name__ == "__main__":
    main()
