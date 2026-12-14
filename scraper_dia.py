#!/usr/bin/env python3
"""
Precios de Dia (dia.es) leyendo la API JSON que usa su propia web. Guarda data/dia.json.

Uso:
    pip install -r requirements.txt
    python scraper_dia.py --prueba   # prueba UNA categoria, dice que direccion funciona y guarda la respuesta
    python scraper_dia.py            # descarga todo

Por que asi:
  - El HTML de las categorias de Dia NO trae los productos (los pinta con JavaScript), por eso el
    scraper antiguo apenas sacaba nada aunque no le bloquearan. La web los pide a /api/v1/plp-back/...
  - curl_cffi se conecta con la huella de un Chrome real; con `requests` Dia suele responder 403.
  - Si desde GitHub Actions sigue dando 403 es que bloquean las IPs de centros de datos: ejecuta este
    job en un runner propio (tu PC o una Raspberry), ver el workflow.

Comprobado el 14/12/2026: 30 categorias principales; cada respuesta de la API trae una subcategoria
y en pagination.next_url la siguiente.
"""
import json
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from comun import formato, guardar, num
from http_navegador import Navegador

BASE = "https://www.dia.es"
TIENDA = "Dia"
PREFIJO = "dia:"
SEMILLA = BASE + "/frutas/c/L105"
# API de listados que usa la web ({id} = categoria principal, p.ej. L105)
API = "/api/v1/plp-back/l1/all/{id}/reduced"
TEMPORADA = {"L124", "L128"}   # Navidad, Novedades y recomendados
CABECERAS_API = {"Accept": "application/json, text/plain, */*", "Referer": SEMILLA}
HILOS = 3
PAUSA = 0.5
MIN_PRODUCTOS = 1000

WEB = Navegador(BASE)


# ------------------------------------------------------------ lectura flexible del JSON

def primero(d, *claves):
    for k in claves:
        v = d.get(k) if isinstance(d, dict) else None
        if v not in (None, "", []):
            return v
    return None


def a_producto(d, categoria):
    """Convierte un objeto del JSON en producto, o None si no lo parece."""
    if not isinstance(d, dict):
        return None
    nombre = primero(d, "display_name", "name", "title", "product_name")
    precios = primero(d, "prices", "price_info") or {}
    if not isinstance(precios, dict):
        precios = {}
    precio = num(primero(precios, "price", "sale_price", "final_price") or primero(d, "price", "unit_price"))
    url = primero(d, "url", "product_url", "link") or ""
    pid = primero(d, "object_id", "sku_id", "product_id", "id")
    if not pid and isinstance(url, str):
        m = re.search(r"/p/(\w+)", url)
        pid = m.group(1) if m else None
    if not (nombre and isinstance(nombre, str) and precio and pid):
        return None
    anterior = num(primero(precios, "strikethrough_price", "previous_price", "old_price", "price_before_discount"))
    img = primero(d, "image", "image_url", "thumbnail") or (primero(d, "images") or [None])[0]
    if isinstance(img, dict):
        img = primero(img, "url", "src")
    cat = " > ".join(x for x in (primero(d, "l1_category_description"), primero(d, "l2_category_description"),
                                 primero(d, "l3_category_description")) if isinstance(x, str)) or categoria
    return {
        "i": PREFIJO + str(pid), "s": TIENDA, "n": nombre.strip(), "p": precio,
        "r": num(primero(precios, "price_per_unit", "reference_price")),
        "f": formato(primero(precios, "measure_unit", "unit", "reference_unit")),
        "o": anterior if anterior and anterior > precio else None,
        "m": urljoin(BASE + "/", img) if isinstance(img, str) else None,
        "c": cat,
    }


# ------------------------------------------------------------ categorias y descarga

def categorias():
    """[(id, nombre)] de las categorias principales (L1). Dia mete el arbol del menu en un JSON
    dentro de la pagina: <script id="vike_pageContext"> -> INITIAL_STATE.header.categoriesData.categories"""
    soup = BeautifulSoup(WEB.get(SEMILLA), "html.parser")
    tag = soup.find("script", id="vike_pageContext")
    if not tag:
        raise SystemExit("No encuentro el menu de Dia en la pagina. Si estas en GitHub, casi seguro es el "
                         "bloqueo antibots: ejecuta Dia con un runner propio (ver LEEME).")
    try:
        estado = json.loads(tag.string or tag.get_text())["INITIAL_STATE"]
    except (ValueError, KeyError):
        raise SystemExit("Dia devuelve una pagina sin datos (verificacion antibots). Desde GitHub suele "
                         "pasar: ejecuta Dia con un runner propio, ver LEEME.") from None
    cats = estado["header"]["categoriesData"]["categories"]
    return [(c["id"], c["name"]) for c in cats if c.get("id")]


def descargar(cid, nombre):
    """Una categoria principal entera. La API devuelve una subcategoria por pagina y en
    pagination.next_url dice cual es la siguiente; se sigue hasta que no hay mas."""
    url, vistos, paginas, datos = API.format(id=cid), {}, 0, None
    while url and paginas < 300:
        datos = WEB.get(urljoin(BASE, url), json_=True, cabeceras=CABECERAS_API)
        sub = (datos.get("current_subcategory") or {}).get("name")
        cat = f"{nombre} > {sub}" if sub else nombre
        for it in datos.get("items") or []:
            p = a_producto(it, cat)
            if p:
                p["c"] = cat
                vistos[p["i"]] = p
        url = (datos.get("pagination") or {}).get("next_url")
        paginas += 1
        time.sleep(PAUSA)
    return vistos, datos


def prueba():
    cats = categorias()
    print(f"Categorias principales: {len(cats)} (ej.: {cats[:5]})")
    prods, datos = descargar("L105", "Frutas")
    with open("dia_prueba.json", "w", encoding="utf-8") as f:
        json.dump(datos, f, ensure_ascii=False, indent=1)
    print(f"Productos en Frutas: {len(prods)} (la web dice {datos.get('total_items')})")
    for p in list(prods.values())[:5]:
        print(f"  {p['n']}: {p['p']} € | {p['r']} €/{p['f']} | {p['c']} | {p['m']}")


def main():
    if "--prueba" in sys.argv:
        return prueba()
    inicio = time.time()
    cats = categorias()
    print(f"{len(cats)} categorias principales, {HILOS} a la vez")
    encontrados, fallidas = {}, []
    with ThreadPoolExecutor(HILOS) as pool:
        futuros = {pool.submit(descargar, cid, n): cid for cid, n in cats}
        resultados = {}
        for fut in as_completed(futuros):
            try:
                resultados[futuros[fut]] = fut.result()[0]
                print(f"  {futuros[fut]}: {len(resultados[futuros[fut]])} productos")
            except RuntimeError as e:
                print(f"  FALLO {futuros[fut]}: {e}")
                fallidas.append(futuros[fut])
    # Las secciones de temporada (Navidad, Novedades...) repiten productos: se usan al final,
    # solo para los que no esten en una categoria "normal".
    for cid, _ in sorted(cats, key=lambda c: c[0] in TEMPORADA):
        for k, p in resultados.get(cid, {}).items():
            encontrados.setdefault(k, p)
    print(f"Descarga en {time.time() - inicio:.0f}s; {len(fallidas)} categorias fallidas")
    guardar("dia", PREFIJO, encontrados, completo=not fallidas, min_productos=MIN_PRODUCTOS)


if __name__ == "__main__":
    main()
