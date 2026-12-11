# Master Slowkaru Opening Explorer

Aplicación web estática y pipeline reproducible de datos + visión artificial para indexar, clasificar, estudiar y consultar todas las partidas de la serie educativa **Master Slowkaru** del GM Hikaru Nakamura (`@GMHikaru`), con acceso directo al minuto y segundo exactos de cada partida en YouTube.

## Características principales

- **Explorador interactivo de aperturas (`@lichess-org/chessground` + `chess.js`):** realiza jugadas legales, retrocede/avanza, gira el tablero, pega una secuencia SAN o importa una posición FEN/EPD para localizar todas las partidas de Slowkaru que alcanzan esa posición (**con soporte de transposiciones** por EPD canónico de 4 campos) y sus continuaciones con recuento.
- **Buscador avanzado:** selección múltiple de familias de aperturas (bilingüe ES/EN), variante/subvariante, código ECO, color de Hikaru, rol (`Hikaru juega` vs `Hikaru se enfrenta a`), accesos rápidos y rangos personalizados de ELO del rival y de Hikaru, episodio, fecha, resultado, control de tiempo y estado real de verificación.
- **Repertorio personal (`localStorage`):** preset opcional preconfigurado para nivel principiante/intermedio (`600–1000` ELO en Chess.com) con Ruy López (blancas), Apertura Vienesa (blancas), Caro-Kann (negras) e India de Rey (negras), completamente editable y sin limitar el resto de la base de datos.
- **Explorador de episodios:** todos los episodios ordenados (`#1`–`#66`, incluyendo `#11` recuperado fuera de la playlist oficial, `#39a/#39b` y `#52`), desplegando cada partida en su orden real de aparición.
- **Exportación completa y filtrada:** descarga en CSV, JSON, PGN (con cabeceras `SlowkaruEpisode`, `YouTubeVideo` con `&t=SEGUNDOSs` y `VerificationStatus`) y copia de la base SQLite (`slowkaru.db`).
- **Transparencia y control de calidad:** doble eje explícito (`match_status` y `timestamp_status`), sin porcentajes inventados ni auto-promoción a `verified` sin revisión humana; las partidas de `ch355isgrt` que no aparecen en vídeo quedan excluidas del catálogo público.

---

## Arquitectura del proyecto

```text
slowkaru-opening-explorer/
├── db/schema.sql                     # Esquema SQLite (9 tablas)
├── pipeline/
│   ├── 01_sync_youtube.py            # Inventario playlist + búsqueda @GMHikaru + .info.json/.vtt
│   ├── 02_sync_chesscom_openings.py  # Archivos mensuales ch355isgrt + lichess-org/chess-openings + ebNLDsrt.pgn
│   ├── cv_board_tracker.py           # Detector dinámico 8x8 + máscaras W/B + refinamiento 1 fps
│   ├── 03_match_video_games.py       # Motor híbrido CV + ASR + bitboards (incremental/reanudable)
│   ├── 04_audit_coverage.py          # Auditoría automática (huecos >4m, solapamientos, duplicados, not_found)
│   ├── 04_export_and_audit.py        # Exportador a web/public/data/ (JSON, EPD, CSV, PGN, SQLite)
│   └── review_server.py              # Interfaz local FastAPI de revisión manual asistida
├── tests/                            # Tests automatizados (pytest)
├── web/                              # Aplicación estática React + TypeScript + Vite (GitHub Pages)
├── .github/workflows/incremental-sync.yml
├── PROGRESS.md                       # Diario técnico y estado por fases
└── DATA_QUALITY.md                   # Informe exacto de cobertura, auditoría e incidencias
```

---

## Instalación y dependencias reproducibles

### Requisitos del sistema
- **Python** ≥ 3.11 (probado con 3.14)
- **SQLite3** CLI y **FFmpeg** (para análisis visual con OpenCV/yt-dlp)
- **Node.js** ≥ 24 y **npm** (para compilar la aplicación web en `web/`)

### Instalación local
```bash
# 1. Entorno Python
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# 2. Inicializar SQLite (si no existe data/slowkaru.db)
sqlite3 data/slowkaru.db < db/schema.sql

# 3. Dependencias frontend
(cd web && npm ci)
```

No se requieren credenciales, API keys ni servicios de pago.

La tarea semanal usa `requirements-ci.txt` para repetir exactamente las versiones de Python 3.12. Cuando cambie `requirements.txt`, actualiza también el archivo de la tarea con `uv pip compile --python-version 3.12 --python-platform x86_64-manylinux_2_28 requirements.txt -o requirements-ci.txt` y pasa las pruebas.

---

## Flujo de ejecución por fases

```bash
# Fase 1: Inventario YouTube + Chess.com + aperturas Lichess + estudio validación
python3 pipeline/01_sync_youtube.py
# (Si YouTube devuelve HTTP 429 en subtítulos, reanudar más tarde con pausa):
python3 pipeline/01_sync_youtube.py --subs-only --sub-pause 12

python3 pipeline/02_sync_chesscom_openings.py
# (Para refrescar solo nombres ES/EN y roles de apertura en local):
python3 pipeline/02_sync_chesscom_openings.py --refresh-openings-only

# Fase 2 y 3: Emparejamiento híbrido CV + ASR (incremental, reanudable y en paralelo)
python3 pipeline/03_match_video_games.py --all-pending --workers 4

# Auditoría integral de cobertura e incidencias
python3 pipeline/04_audit_coverage.py

# Revisión manual asistida (ajuste ±1s y confirmación a verified + verified_exact)
uvicorn pipeline.review_server:app --reload --port 8765
# Abrir http://127.0.0.1:8765/

# Fase 4: Exportación estática hacia web/public/data/
python3 pipeline/04_export_and_audit.py

# Desarrollo y compilación de la web
npm --prefix web run dev
npm --prefix web run build
```

---

## Tests automatizados

```bash
pytest -v
```

Los tests verifican:
1. Validación independiente de las 14 partidas del estudio de Lichess (`ebNLDsrt.pgn`) por hash SHA-256, color, EPD y causalidad (`tests/test_lichess_validation.py`).
2. Detección dinámica de tablero (normal, desplazado y recortado), clasificación resistente a flechas y CRUD de `review_server.py` (`tests/test_phase2_pipeline.py`).
3. Invariantes de auditoría de los 67 episodios, completitud de aperturas, exportación `catalog.json` / `epd_index.json` / CSV / PGN, transposiciones EPD y validez de todos los enlaces `&t=SEGUNDOSs` (`tests/test_export_and_epd.py`).

---

## Despliegue en GitHub Pages y actualización incremental

1. **Despliegue estático:** `web/vite.config.ts` usa `base: './'`, por lo que `web/dist` funciona en cualquier ruta de GitHub Pages (`https://<usuario>.github.io/<repo>/`) o servidor estático sin backend.
2. **Actualización automática:** `.github/workflows/incremental-sync.yml` puede ejecutarse semanalmente por `cron` o manualmente desde la pestaña *Actions* (`workflow_dispatch`). Detecta nuevos episodios, descarga los archivos mensuales nuevos de `ch355isgrt`, procesa únicamente los episodios pendientes, ejecuta `pytest` + `npm run build` y abre un Pull Request con los cambios para revisión antes de publicar.

---

## Instalar en el iPhone y usar sin conexión

Cuando esta versión esté publicada en GitHub Pages:

1. Abre [Master Slowkaru Opening Explorer](https://larote83.github.io/slowkaru-opening-explorer/) en **Safari**.
2. Pulsa **Compartir** y elige **Añadir a pantalla de inicio**. Según el diseño de Safari, **Compartir** puede estar dentro del menú de la página.
3. Activa **Abrir como app web** si aparece y toca **Añadir**.
4. Abre **Slowkaru** desde su icono con Internet y espera a que diga **Tablero e índice disponibles sin conexión**. Después puedes probarlo en modo avión.

Puedes abrir el tablero, buscar partidas, ver episodios y consultar tu repertorio sin Internet. Los vídeos de YouTube requieren conexión. [Guía de instalación de Apple](https://support.apple.com/es-mx/guide/iphone/iphea86e5236/ios)

Al volver a abrir la app o recuperar la conexión, busca si hay una versión publicada más reciente. También puedes pulsar **Buscar actualizaciones**. Cuando esté completamente descargada, pulsa **Actualizar ahora**. La página vuelve a abrirse con el catálogo y el índice nuevos. Tu repertorio se conserva.

La compilación de producción genera `web/dist/sw.js` y le da una versión basada en la app y en los dos JSON publicados. Una descarga incompleta deja activa la versión guardada. El manifiesto y la caché usan rutas relativas al directorio de publicación, incluida la subruta de GitHub Pages.

---

## Fuentes y licencias

- **YouTube (`@GMHikaru`):** playlist oficial [`PL4KCWZ5Ti2H4hFLv7HBwVzYflOrUZ3qum`](https://www.youtube.com/playlist?list=PL4KCWZ5Ti2H4hFLv7HBwVzYflOrUZ3qum). Los vídeos pertenecen a su autor; esta aplicación enlaza directamente a YouTube respetando sus condiciones de uso.
- **Chess.com Published-Data API:** cuenta autorizada de speedrun [`ch355isgrt`](https://www.chess.com/member/ch355isgrt), consultada de forma respetuosa con pausas y caché local.
- **Catálogo de aperturas:** [`lichess-org/chess-openings`](https://github.com/lichess-org/chess-openings) (licencia CC0 1.0 Universal).
- **Estudio comunitario de validación:** [`lichess.org/study/ebNLDsrt`](https://lichess.org/study/ebNLDsrt) de `zenchess90`.
- **Bibliotecas frontend:** React (MIT), Vite (MIT), `chess.js` (BSD-2-Clause), `chessground` (GPL-3.0).
