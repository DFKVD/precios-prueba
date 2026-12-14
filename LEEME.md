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
| `mac/actualizar_dia.sh`, `mac/instalar_mac.sh` | Dia desde tu Mac, una vez al día |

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

## Dia desde tu Mac (sin runner)

Dia no deja pasar a los servidores de GitHub, así que lo descarga tu Mac una vez al día y sube
`data/dia.json` y `products.json` al repo. El workflow de GitHub junta siempre el último `data/dia.json`.

**Una sola vez:**

1. **Token de GitHub** (es la "contraseña" que usará el Mac para subir los datos): en GitHub, ve a tu foto >
   Settings > Developer settings > Personal access tokens > *Fine-grained tokens* > Generate new token.
   En "Repository access" elige solo este repo, y en "Permissions" pon *Contents: Read and write*.
   Copia el token (empieza por `github_pat_`).
2. **Clonar el repo** en una carpeta que NO esté en Escritorio, Documentos ni Descargas (macOS no deja a
   las tareas automáticas usar esas carpetas). Abre Terminal y escribe (cambia USUARIO/REPO):
   ```
   cd ~
   git clone https://github.com/USUARIO/REPO.git precios-bot
   cd precios-bot
   ```
   Si macOS ofrece instalar las "herramientas de línea de comandos", acepta y repite el comando.
3. **Primera ejecución a mano** (comprueba que todo va bien y guarda el token):
   ```
   bash mac/actualizar_dia.sh --forzar
   ```
   Al subir te pedirá *Username* (tu usuario de GitHub) y *Password*: pega el **token**. macOS lo guarda
   en el Llavero y no lo volverá a pedir.
4. **Programarlo** cada día a las 20:00 (o la hora que digas, p.ej. `bash mac/instalar_mac.sh 9 30`):
   ```
   bash mac/instalar_mac.sh
   ```

**Cómo funciona:** si a esa hora el Mac está dormido, se ejecuta al despertarlo; si estaba apagado, al
iniciar sesión. Si ese día ya se hizo, no repite. Registro: `tail -f ~/Library/Logs/precios-dia.log`.
Para quitarlo: `bash mac/instalar_mac.sh quitar`.

Importante: la carpeta `~/precios-bot` es solo para esto. El script la deja igual que GitHub antes de
subir, así que no edites código ahí (hazlo en tu otra copia).

## Ahorramas y los 429

Ahorramas limita las peticiones por IP. El script va de una en una con un ritmo adaptativo: si recibe un
429 duplica la pausa y luego la baja poco a poco. Si aun así lo frenan mucho rato, para y guarda lo leído.
