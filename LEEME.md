# Scrapers v2

Copia todo esto a la raíz del repo (junto a `products.json`). Sustituye los `scraper_*.py` y el
workflow antiguos. La app no cambia: `products.json` mantiene el mismo formato.

| Archivo | Qué hace |
|---|---|
| `comun.py` | Historial de precios, productos retirados y guardado en `data/<super>.json` |
| `merge.py` | Junta `data/*.json` en `products.json` |
| `http_navegador.py` | Conexión "como Chrome" (curl_cffi) para Dia y Lidl |
| `scraper_mercadona.py` | API JSON de Mercadona, 4 peticiones a la vez |
| `scraper_ahorramas.py` | 96 productos por página y 4 categorías a la vez (antes 24 y de una en una) |
| `scraper_dia.py` | API JSON de Dia en vez del HTML |
| `scraper_lidl.py` | Nuevo: buscador JSON de lidl.es |
| `.github/workflows/update-prices.yml` | Un job por súper en paralelo y después un job que junta todo |

## Primera prueba (en tu PC o en el entorno nuevo)

```
pip install -r requirements.txt
python scraper_ahorramas.py --prueba
python scraper_dia.py --prueba
python scraper_lidl.py --prueba
```

Si Dia o Lidl dicen "0 productos entendidos", manda `dia_prueba.json` o `lidl_prueba.json`
para ajustar los nombres de los campos.

La primera ejecución completa toma el historial de `products.json` y a partir de ahí cada súper
guarda el suyo en `data/`.

## Dia desde casa

Si en GitHub Dia sigue dando 403, instala un runner propio en tu repo (Settings > Actions > Runners
> New self-hosted runner) en un PC o una Raspberry que esté encendido a esa hora. Luego, en el
workflow, pon `runner: self-hosted` en la línea de Dia.
