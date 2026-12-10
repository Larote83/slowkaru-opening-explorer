# PROGRESS.md — Master Slowkaru Opening Explorer

Última actualización: 2026-12-10 (pasada quirúrgica de auditoría completada)

## Estado global
- **Fase 0 (Investigación previa de fuentes y diseño):** COMPLETADA.
- **Fase 1 (Ingesta real: YouTube, Chess.com, aperturas Lichess y validación 14 partidas):** COMPLETADA (`67` episodios, `257/257` partidas `ch355isgrt`, `3 865` aperturas EPD, `14/14` estudio Lichess; `23` `.vtt` siguen bloqueados por cuota `HTTP 429` de YouTube `timedtext`).
- **Fase 2 (Sistema híbrido CV + ASR + piloto 8 episodios + `review_server.py`):** COMPLETADA.
- **Fase 3 + Pasada quirúrgica visual (67 episodios auditados y depurados):** COMPLETADA — **0 anomalías bloqueantes ni de auditoría (`0` duplicados, `0` `not_found` en `played`, `0` solapamientos, `0` huecos > 4 min, `0` saltos de orden, `0` aperturas incompletas)**; **205 / 205** partidas jugadas emparejadas 1-a-1 con 205 partidas únicas de `ch355isgrt` y `721` evidencias en `verification_evidence`.
- **Fase 4–7 (Exportador estático, Web React/TypeScript/Vite para GitHub Pages, workflow CI y README):** COMPLETADA, RE-EXPORTADA Y COMPILADA (`12/12` tests `pytest` en verde, `npm --prefix web run build` OK).
- **Verificación manual humana pendiente:** **0 / 215** apariciones confirmadas manualmente aún a `verified` / `verified_exact` en `pipeline/review_server.py` (`205 high_confidence_unverified_ts` + `10 not_found` [9 `aborted` + 1 `third_party_example`]; `215 estimated_cv`).

## Resultados de la pasada quirúrgica visual (2026-12-10)
Inspección fotograma a fotograma sobre hojas de contacto reales en `data/frames/audit_*.jpg` (sin tocar episodios ya limpios y sin auto-promover nada a `verified`):
1. **Bloqueante `audit_duplicate_game_uid` (`1 → 0`):** Ep. `#30 #5` (`285`) confirmado visualmente como *Game Review* de `#30 #4` (`1b0deed5`, barra de evaluación lateral visible en `1477s–1699s`); fusionado en `284.analysis_start_sec/end_sec`.
2. **Ep. `#36` + 2 partidas sin asignar de `2026-01-18`:**
   - `#36 #3` (`299`, `18:40–18:57`): confirmado visualmente `1.e4 c5 2.Nf3 a6` → emparejado con `chesscom:7862e3bc` (`4` plies, abandono rival en jugada 2, 1541 Elo).
   - `#36 #5` (`301`, `24:58–25:11`): confirmado visualmente `1.d4 Nf6 2.c4 e6 3.a3 d5 4.c5` → emparejado con `chesscom:96863b88` (`1560` Elo, corte final del vídeo tras jugada 4).
   - Con esto quedan **0 partidas inexplicadas** en `ch355isgrt` en todo el periodo de la serie (`52` fuera de vídeo = `49` calibración `2025-02`/`03` + `1` derrota pre-Ep.#1 `2025-04-03` + `2` grabadas tras el Ep.#66 el `2026-11-23`).
3. **Resto de `audit_not_found_game` en `played` (`8 → 0`):**
   - `#44 #2` (`215`, `829s–1314s`): confirmado como análisis postpartida de `#44 #1` (`e0447160`, relojes congelados `9:50`/`9:02`) → fusionado en `214`.
   - `#6 #1` (`91`), `#2 #7` (`61`), `#31 #2` (`163`), `#43 #3` (`212`): los 4 confirmados como inicios reales antes de un breve clic atrás en apertura → fusionados en sus partidas (`game_start_sec` adelantado a `47s`, `1264s`, `687s`, `1319s`).
   - `#7 #2` (`67`, `04:44–05:01`): confirmado como tramo final del ejemplo de Phil Gordon → fusionado en `66.analysis_end_sec = 302` (`third_party_example`).
4. **Solapamientos (`9 → 0`):** corregidos `#22` (`186s`), `#35` (`443s`), los 3 eliminados al fusionar `#2`/`#31`/`#43` y los 4 retrocesos de `introduction_start_sec` en `#33`, `#34`, `#36`, `#39a`.
5. **Huecos > 4 min (`5 → 0`):**
   - `#21`, `#41`, `#50`, `#65`: confirmados visualmente como *Game Reviews* continuos (barra de evaluación visible) → extendido `analysis_end_sec` a `808s`, `949s`, `1132s` y `943s`.
   - `#24 #3` (`291`, `00a3280d`): hallazgo crítico corregido — la partida se jugó en vivo en `773s–1225s` (mate) y `1248s–1333s` era su *Game Review*; actualizado `game_start_sec = 773s`, `game_end_sec = 1225s`, `analysis_start_sec = 1248s`.
6. **Subtítulos `.vtt` pendientes (`--subs-only --sub-pause 12`):** YouTube devolvió `HTTP 429` de inmediato en `EJCh5pXQJko`; detenido enseguida según política (no bloqueante).

## Verificación final
- `pipeline/04_audit_coverage.py`: **0 errores, 0 bloqueantes, 0 solapamientos, 0 huecos > 4 min, 0 `not_found` en `played`**.
- `pipeline/04_export_and_audit.py`: re-exportados `catalog.json` (`617 KB`), `epd_index.json` (`695 KB`, **6 594** EPDs), `slowkaru_all.csv`, `slowkaru_all.json`, `slowkaru_all.pgn` (**205** partidas) y `slowkaru.db`.
- `pytest -v`: **12 / 12 en verde**.
- `npm --prefix web run build`: compilación limpia en `760 ms`.

## Único paso restante para llegar al 100 % verificado manualmente
Abrir `uvicorn pipeline.review_server:app --reload --port 8765` para confirmar humanamente las marcas temporales (`high_confidence_unverified_ts` + `estimated_cv` → `verified` + `verified_exact`), y después re-ejecutar `python3 pipeline/04_export_and_audit.py && npm --prefix web run build`.
