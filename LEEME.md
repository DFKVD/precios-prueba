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
| `scraper_dia.py` | API JSON de Dia: 30 categorías del menú y todas sus subcategorías |
| `scraper_lidl.py` | Nuevo: buscador JSON de lidl.es (solo los ~185 productos de alimentación que Lidl publica online) |
| `.github/workflows/update-prices.yml` | Mercadona, Ahorramas y Lidl en paralelo; después junta todo |
| `.github/workflows/precios-dia.yml` | Dia, en tu ordenador (runner propio) |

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

## Dia desde casa (runner propio)

Dia no deja pasar a los servidores de GitHub: devuelve una página de verificación en vez de datos. Por eso
Dia tiene su propio workflow, `precios-dia.yml`, que se ejecuta en tu ordenador:

1. En GitHub, abre el repo > Settings > Actions > Runners > **New self-hosted runner** y elige macOS.
2. En el Terminal del Mac, copia y ejecuta los comandos que te da GitHub (`config.sh` y luego `run.sh`).
   Si quieres que arranque solo al encender el Mac: `./svc.sh install && ./svc.sh start`.
3. Ajusta la hora del `cron` de `precios-dia.yml` a una hora en que el Mac esté encendido.
   Para probarlo ya: Actions > "Precios Dia (runner propio)" > Run workflow.

Ese workflow descarga Dia, lo junta en `products.json` y lo sube. El workflow principal no espera a Dia:
usa el último `data/dia.json` que haya en el repo.

## Ahorramas y los 429

Ahorramas limita las peticiones por IP. El script va de una en una con un ritmo adaptativo: si recibe un
429 duplica la pausa y luego la baja poco a poco. Si aun así lo frenan mucho rato, para y guarda lo leído.
