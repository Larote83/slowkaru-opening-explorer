# PROGRESS.md — Master Slowkaru Opening Explorer

Última actualización: 2026-12-09

## Estado global
- Fase 0 (Investigación previa de fuentes y diseño): COMPLETADA.
- Fase 1 (Inventario YouTube automatizado): PENDIENTE DE EJECUCIÓN EN LOCAL.
- Fase 2 (Descarga Chess.com API + Lichess openings + estudio validación): PENDIENTE DE EJECUCIÓN EN LOCAL.
- Fase 3 (Identificación de partidas y verificación de marcas temporales): PENDIENTE DE EJECUCIÓN.
- Fase 4–7 (Exportación, Web React/Vite y GitHub Pages): PENDIENTE DE EJECUCIÓN.

## Decisiones técnicas fijadas
1. Arquitectura local-first (Python + SQLite) con publicación estática en GitHub Pages.
2. Separación de entidades `games` y `video_appearances` en SQLite (`db/schema.sql`).
3. Clasificación de aperturas por EPD canónico (4 campos FEN) usando `lichess-org/chess-openings` para soportar transposiciones.
4. Emparejamiento vídeo ↔ Chess.com basado en secuencias de jugadas / máscaras de ocupación de tablero (CV) + pre-segmentación ASR, NO en OCR de nombres de usuario (están difuminados en la serie) ni en fechas de publicación.
5. Doble eje de verificación explícito (`match_status` y `timestamp_status`), sin porcentajes de confianza arbitrarios.

## Hallazgos ya confirmados en auditoría de YouTube (66 episodios hasta 2026-12-06)
- Primer episodio: #1 `oDxyc6i0Jgo` (2025-04-06). Último localizado: #66 `YeXr6zQHF-E` (2026-12-06).
- Episodio sin numeración explícita: `TuiOXPJ99oM` (2026-08-09, Accelerated Dragon), corresponde cronológicamente al #52.
- Partida de tercero usada como ejemplo: Ep. #7 `BrP9zrrBoog` (Phil Gordon / `PhilNoLimits`, 00:59–05:05).
- Anomalías visuales detectadas: Ep. #23 `B61FrXEIpI0` (bordes del tablero recortados en Partida 1); Ep. #38 `UfWEoBXjS_c` (anuncios y pérdida temporal de Diamond en Game Review).
- Partidas abortadas en vídeo: al menos en #10, #51, #58 y #66 (filtrar en detector visual).
- Episodios de 1 sola partida contra rivales sospechosos: #46 (`TW_3wUCx8bE`) y #57 (`VezIsbNsv1I`).

## Próximos pasos inmediatos
1. Pegar la especificación completa del proyecto en `SPEC.md`.
2. Inicializar SQLite: `sqlite3 data/slowkaru.db < db/schema.sql`.
3. Ejecutar Fase 1 (`01_sync_youtube.py`, `02_sync_chesscom_openings.py` y `tests/test_lichess_validation.py`).
