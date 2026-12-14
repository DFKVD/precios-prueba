"""
Funciones compartidas por todos los scrapers.

Cada scraper guarda SOLO sus productos en data/<super>.json (con su historial).
Despues, merge.py junta todos los data/*.json en products.json, que es lo que lee la app.
Asi cada supermercado se puede ejecutar a la vez que los demas sin pisarse el archivo.

Formato de cada producto (igual que antes, la app no cambia):
  i = id estable ("mercadona:1234"), s = supermercado, n = nombre, p = precio,
  r = precio por kg/L, f = unidad de referencia, o = precio antes de oferta,
  h = historial [[fecha, precio], ...], d = fecha desde la que ya no esta en el catalogo,
  m = URL de la imagen, c = categoria ("Lacteos > Leche > Leche entera")
"""
import json
import os
from datetime import date

CARPETA = "data"
FINAL = "products.json"
DIAS_RETENCION = 365


def ruta(nombre):
    return os.path.join(CARPETA, f"{nombre}.json")


def _leer(fichero):
    try:
        with open(fichero, encoding="utf-8") as f:
            return json.load(f).get("products", [])
    except (OSError, json.JSONDecodeError, AttributeError):
        return []


def cargar_anteriores(nombre, prefijo):
    """Productos de la ultima ejecucion de este super: {id: producto}.
    La primera vez (aun no existe data/<super>.json) los saca de products.json para no perder el historial."""
    previos = _leer(ruta(nombre)) if os.path.exists(ruta(nombre)) else _leer(FINAL)
    return {p["i"]: p for p in previos if isinstance(p, dict) and str(p.get("i", "")).startswith(prefijo)}


def actualizar_historial(h, hoy, precio):
    h = [list(x) for x in (h or [])]
    if h and h[-1][0] == hoy:
        h[-1][1] = precio              # mismo dia: sobrescribe
    elif not h or h[-1][1] != precio:  # solo anota si el precio cambio
        h.append([hoy, precio])
    return h


def guardar(nombre, prefijo, encontrados, completo=True, min_productos=1000):
    """encontrados = {id_con_prefijo: producto sin 'h'}.
    - Anade el precio de hoy al historial.
    - Los productos que ya no aparecen se conservan con 'd' (fecha de retirada) durante DIAS_RETENCION.
    - Si la descarga fue incompleta, los que faltan conservan su ultimo precio (no se marcan como retirados).
    Sale con error (y no guarda nada) si no hay productos o hay sospechosamente pocos."""
    hoy = date.today().isoformat()
    anteriores = cargar_anteriores(nombre, prefijo)

    if not encontrados:
        raise SystemExit(f"[{nombre}] No se descargo ningun producto; no guardo nada.")
    if completo and len(encontrados) < min_productos:
        raise SystemExit(f"[{nombre}] Solo {len(encontrados)} productos (minimo {min_productos}); no guardo nada.")

    productos = {}
    for key, p in encontrados.items():
        p.pop("d", None)
        p["h"] = actualizar_historial(anteriores.get(key, {}).get("h"), hoy, p["p"])
        productos[key] = p

    retirados = 0
    for key, viejo in anteriores.items():
        if key in productos:
            continue
        if not completo:
            productos[key] = viejo      # no sabemos si lo retiraron o no llegamos a leerlo
            continue
        desde = viejo.get("d") or hoy
        try:
            if (date.fromisoformat(hoy) - date.fromisoformat(desde)).days > DIAS_RETENCION:
                continue
        except ValueError:
            desde = hoy
        viejo["d"], viejo["o"] = desde, None
        productos[key] = viejo
        retirados += 1

    os.makedirs(CARPETA, exist_ok=True)
    with open(ruta(nombre), "w", encoding="utf-8") as f:
        json.dump({"updated": hoy, "complete": completo, "products": list(productos.values())},
                  f, ensure_ascii=False, separators=(",", ":"))
    print(f"[{nombre}] Listo: {len(encontrados)} productos hoy, {retirados} retirados, "
          f"{len(productos)} en {ruta(nombre)}" + ("" if completo else "  (DESCARGA INCOMPLETA)"))


def formato(u):
    u = (u or "").strip().lower().rstrip(".")
    if u in ("litro", "l", "lt", "litros"):
        return "L"
    if u in ("kilo", "kg", "kilos", "kilogramo"):
        return "kg"
    if u in ("unidad", "ud", "uds", "unidades", "u"):
        return "ud"
    return u or None


def num(x):
    """Numero a partir de 1.25, "1.25" o "1,25 €"."""
    if x is None or isinstance(x, bool):
        return None
    if isinstance(x, (int, float)):
        return round(float(x), 2)
    s = str(x).replace("€", "").replace("\xa0", "").strip()
    if "," in s:
        s = s.replace(".", "").replace(",", ".")
    try:
        return round(float(s), 2)
    except ValueError:
        return None
