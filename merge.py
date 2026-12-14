#!/usr/bin/env python3
"""
Junta todos los data/*.json en products.json (el archivo que descarga la app).

Si de algun supermercado no hay data/<super>.json (por ejemplo, la primera vez, o un super que
aun no se ha migrado), se conservan sus productos tal como estaban en products.json.
"""
import glob
import json
import os
from datetime import date

from comun import CARPETA, FINAL


def prefijo(p):
    return str(p.get("i", "")).split(":", 1)[0] + ":"


def main():
    todos, cubiertos = [], set()
    for fichero in sorted(glob.glob(os.path.join(CARPETA, "*.json"))):
        try:
            with open(fichero, encoding="utf-8") as f:
                prods = json.load(f).get("products", [])
        except (OSError, json.JSONDecodeError) as e:
            print(f"Aviso: no pude leer {fichero} ({e}); lo salto")
            continue
        todos += prods
        cubiertos |= {prefijo(p) for p in prods}
        print(f"{fichero}: {len(prods)} productos")

    if os.path.exists(FINAL):
        with open(FINAL, encoding="utf-8") as f:
            viejos = json.load(f).get("products", [])
        resto = [p for p in viejos if prefijo(p) not in cubiertos]
        if resto:
            print(f"Conservo {len(resto)} productos de products.json sin data/ propio "
                  f"({', '.join(sorted({prefijo(p) for p in resto}))})")
        todos += resto

    if not todos:
        raise SystemExit("No hay productos que guardar.")
    with open(FINAL, "w", encoding="utf-8") as f:
        json.dump({"updated": date.today().isoformat(), "products": todos},
                  f, ensure_ascii=False, separators=(",", ":"))
    print(f"products.json: {len(todos)} productos en total")


if __name__ == "__main__":
    main()
