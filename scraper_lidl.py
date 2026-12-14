#!/usr/bin/env python3
"""
Productos de Lidl (lidl.es) desde el buscador JSON que usa su web. Guarda data/lidl.json.

Uso:
    python scraper_lidl.py --prueba   # una busqueda, guarda la respuesta en lidl_prueba.json
    python scraper_lidl.py            # descarga todo

Comprobado el 14/12/2026:
  - q=* devuelve el catalogo online entero (~6.200 articulos, casi todo bazar), 60 por peticion.
  - q=*&store=1 devuelve solo lo que hay en tienda fisica (~630), de los que ~185 son alimentacion
    (category="Food"; su categoria real esta en keyfacts.wonCategoryPrimary).
  Lidl NO publica online todo su surtido de alimentacion: solo esos ~185 (sobre todo ofertas de la semana).
Con SOLO_ALIMENTACION = True se guardan solo los de alimentacion.
"""
import json
import re
import sys
import time

from comun import formato, guardar, num
from http_navegador import Navegador

BASE = "https://www.lidl.es"
API = BASE + "/q/api/search"
PARAMS = {"assortment": "ES", "locale": "es_ES", "version": "v2.0.0"}
CABECERAS = {"Accept": "application/json, text/plain, */*", "Referer": BASE + "/q/search?q=leche"}
TIENDA = "Lidl"
PREFIJO = "lidl:"
TAM = 60                 # maximo que acepta la API por peticion
PAUSA = 0.3
SOLO_ALIMENTACION = True
MIN_PRODUCTOS = 50
RE_ENVASE = re.compile(r"^\s*([\d.,]+)\s*(kg|g|l|ml|cl)\s*$", re.I)

WEB = Navegador(BASE)


def es_comida(d):
    return d.get("category") == "Food" or "Alimentación" in (d.get("category") or "")


def categoria(d):
    won = (d.get("keyfacts") or {}).get("wonCategoryPrimary")
    texto = won or d.get("category") or ""
    partes = [x.strip() for x in texto.split("/") if x.strip()]
    partes = [x for x in partes if x not in ("Mundos de necesidad", "Categorías", "Food")]
    return " > ".join(partes) or None


def precio_referencia(precio, envase):
    """'1 l' -> (precio, 'L'); '500 g' -> (precio*2, 'kg'). Multipacks ('10x15 g') -> sin dato."""
    m = RE_ENVASE.match(envase or "")
    if not m:
        return None, None
    cant, u = num(m.group(1)), m.group(2).lower()
    if not cant:
        return None, None
    litros_o_kilos = {"kg": cant, "g": cant / 1000, "l": cant, "ml": cant / 1000, "cl": cant / 100}[u]
    return round(precio / litros_o_kilos, 2), formato("kg" if u in ("kg", "g") else "l")


def a_producto(item):
    d = (item.get("gridbox") or {}).get("data") or {}
    pr = d.get("price") or {}
    precio = num(pr.get("price"))
    pid = d.get("productId") or d.get("erpNumber") or item.get("code")
    nombre = d.get("fullTitle")
    if not (nombre and pid and precio):
        return None
    if SOLO_ALIMENTACION and not es_comida(d):
        return None
    anterior = num(pr.get("oldPrice"))
    ref, fmt = precio_referencia(precio, (pr.get("packaging") or {}).get("text"))
    return {
        "i": f"{PREFIJO}{pid}", "s": TIENDA, "n": nombre.strip(), "p": precio,
        "r": ref, "f": fmt, "o": anterior if anterior and anterior > precio else None,
        "m": d.get("image"), "c": categoria(d),
    }


def pagina(q, offset):
    extra = {"store": "1"} if SOLO_ALIMENTACION else {}
    return WEB.get(API, params={**PARAMS, **extra, "q": q, "offset": offset, "fetchsize": TAM},
                   json_=True, cabeceras=CABECERAS)


def prueba():
    datos = pagina("leche", 0)
    with open("lidl_prueba.json", "w", encoding="utf-8") as f:
        json.dump(datos, f, ensure_ascii=False, indent=1)
    prods = [p for p in map(a_producto, datos.get("items") or []) if p]
    print(f"'leche': {len(datos.get('items') or [])} articulos, {len(prods)} de alimentacion; "
          f"total a recorrer con q=*: {pagina('*', 0).get('numFound')}")
    for p in prods[:5]:
        print(f"  {p['n']}: {p['p']} € | {p['r']} €/{p['f']} | {p['c']} | {p['m']}")


def main():
    if "--prueba" in sys.argv:
        return prueba()
    inicio = time.time()
    encontrados, offset, total, completo = {}, 0, None, True
    while total is None or offset < total:
        try:
            datos = pagina("*", offset)
        except RuntimeError as e:
            print(f"  FALLO en offset {offset}: {e}")
            completo = False
            break
        total = datos.get("numFound") or 0
        items = datos.get("items") or []
        if not items:
            break
        for it in items:
            p = a_producto(it)
            if p:
                encontrados[p["i"]] = p
        offset += len(items)
        time.sleep(PAUSA)
    print(f"Leidos {offset} de {total} articulos; {len(encontrados)} guardados; {time.time() - inicio:.0f}s")
    guardar("lidl", PREFIJO, encontrados, completo=completo, min_productos=MIN_PRODUCTOS)


if __name__ == "__main__":
    main()
