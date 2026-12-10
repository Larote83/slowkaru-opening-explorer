# DATA_QUALITY.md — Control de calidad y cobertura

Última actualización: 2026-12-10 (tras pasada quirúrgica de auditoría)

> **Estado de completitud:** Tras la pasada quirúrgica visual, la auditoría automática queda limpia al **100 %** (**0 bloqueantes, 0 duplicados, 0 `not_found` en partidas jugadas, 0 solapamientos, 0 huecos > 4 min, 0 aperturas incompletas**; **205/205** partidas jugadas emparejadas 1-a-1 con `ch355isgrt`). No obstante, el estado formal sigue sin declararse al 100 % verificado porque **0 / 215** apariciones han recibido aún confirmación manual en `pipeline/review_server.py` (`205 high_confidence_unverified_ts` + `10 not_found` [9 `aborted` + 1 `third_party_example`]; `215 estimated_cv`).

## Comparativa Antes vs Después (pasada quirúrgica)
| Métrica / Anomalía | Antes | Después | Detalle |
|---|---:|---:|---|
| Duplicados bloqueantes (`audit_duplicate_game_uid`) | **1** | **0** | `#30 #5` fusionado como *Game Review* de `#30 #4` (`1477s–1699s`) |
| `not_found` en `played` (`audit_not_found_game` warning) | **8** | **0** | `#36 #3/#5` emparejadas (`7862e3bc`, `96863b88`); `#44 #2` fusionado en análisis; `#2/#6/#31/#43` fusionados al inicio real; `#7 #2` fusionado en Phil Gordon |
| `third_party_example` (`audit_not_found_game` info) | **1** | **1** | Ep. `#7` Phil Gordon (`00:41–05:02`), correctamente separado y conservado |
| Solapamientos (`audit_overlap`) | **9** | **0** | Corregidos `#22` (`186s`), `#35` (`443s`), `#2`, `#31`, `#33`, `#34`, `#36`, `#39a`, `#43` |
| Huecos > 4 min (`audit_long_gap`) | **5** | **0** | Extendidos *Game Reviews* `#21/#41/#50/#65`; corregido inicio real en vivo de `#24 #3` (`1248s → 773s`) |
| Partidas jugadas emparejadas con `ch355isgrt` | **204** (`203` únicas) | **205 / 205** (`205` únicas) | Biyección 1-a-1 sin duplicados; **0** partidas inexplicadas en el periodo de la serie |
| Posiciones EPD indexadas (`epd_index.json`) | **6 557** | **6 594** | +37 posiciones de las 2 partidas recuperadas en Ep. `#36` |
| Evidencias registradas (`verification_evidence`) | **709** | **721** | +12 evidencias visuales con referencia a hojas `data/frames/audit_*.jpg` |
| Incidencias abiertas totales en `issues` | **50** | **27** | 23 `subtitles_rate_limit` + 3 notas de catálogo (`#11`, `#39b`, `#52`) + 1 `info` Phil Gordon |

## Informe completo de cobertura (`data/slowkaru.db` → `web/public/data/`)

### 1. Episodios, fuentes y artefactos exportados
| Métrica | Valor real | Notas |
|---|---:|---|
| Episodios localizados y auditados (`audited`) | **67 / 67** | 66 en playlist oficial + `#11` (`cPbMkSGJKZU`) recuperado de `@GMHikaru` |
| Episodios marcados como `verified` | **0 / 67** | Todos en `pending_review` hasta confirmación manual en `review_server.py` |
| Metadatos `.info.json` / Subtítulos `.en.vtt` | **67 / 67** · **44 / 67** | 23 `.vtt` aún bloqueados por `HTTP 429` de YouTube `timedtext` (reintento detenido al primer 429) |
| Partidas descargadas de `ch355isgrt` (`games`) | **257 / 257** | 20 archivos mensuales (`2025-02`–`2026-11`), 100 % vs `_stats.json` |
| Partidas únicas de `ch355isgrt` emparejadas en episodios | **205** | Las **52** restantes quedan excluidas del catálogo público (`49` calibración `2025-02`/`03` + `1` derrota pre-Ep.#1 `2025-04-03` + `2` del futuro Ep.#67 `2026-11-23`) |
| Posiciones EPD canónicas (`epd_index.json`) | **6 594** | 4 campos (en passant legal), hasta ply 40, solo `played` (con transposiciones) |
| Partidas exportadas en `slowkaru_all.pgn` | **205** | Con `SlowkaruEpisode`, `YouTubeVideo` (`&t=...s`) y `VerificationStatus` |
| Validación independiente estudio Lichess (`ebNLDsrt`) | **14 / 14** | 100 % por hash exacto, color, EPD y causalidad (`pytest` 12/12) |

### 2. Desglose de apariciones (`video_appearances`: **215** totales)
| `appearance_type` | Cantidad | Emparejadas (`high_confidence_unverified_ts`) | Sin `game_uid` (`not_found`) | `timestamp_status` |
|---|---:|---:|---:|---|
| `played` | **205** | **205** | **0** | `estimated_cv` (`205`) |
| `third_party_example` | **1** | 0 | **1** (Ep. `#7` Phil Gordon) | `estimated_cv` (`1`) |
| `hypothetical` | **0** | 0 | 0 | — |
| `aborted` | **9** | 0 | **9** (`#2, #29, #30, #32, #37, #51, #56, #58, #63`) | `estimated_cv` (`9`) |
| **Total** | **215** | **205** | **10** | **`estimated_cv` (215)** |

- `match_status = 'verified'`: **0** · `timestamp_status = 'verified_exact'`: **0** (sin auto-promoción).
- Clasificación de aperturas: **257 / 257** completas (`0` incompletas), `3 865` EPDs en `openings`, roles `hikaru_plays = 136`, `hikaru_faces = 104`, `mutual = 17`.

## Qué necesita realmente revisión humana en `review_server.py`
```bash
uvicorn pipeline.review_server:app --reload --port 8765
# Tras confirmar manualmente:
python3 pipeline/04_export_and_audit.py && npm --prefix web run build
```
- **Anomalías técnicas pendientes de resolver:** **ninguna (0)** — todas las de Fase 3 quedaron demostradas y resueltas con evidencia visual.
- **Casos puntuales recomendados para tu visto bueno rápido (4 apariciones):**
  1. **Ep. `#36 #3` (`299`, `18:40`, `7862e3bc`):** confirmar la partida ultracorta de 4 plies (`1.e4 c5 2.Nf3 a6`, abandono rival).
  2. **Ep. `#36 #5` (`301`, `24:58`, `96863b88`):** confirmar si deseas conservarla como `played` (el vídeo se corta tras la jugada 4 `1.d4 Nf6 2.c4 e6 3.a3 d5 4.c5`).
  3. **Ep. `#24 #3` (`291`, `12:53` / `773s`, `00a3280d`):** confirmar la nueva marca en vivo corregida (`773s` en lugar de `1248s`).
  4. **Ep. `#7 #1` (`66`, `00:41–05:02`, Phil Gordon):** confirmar etiqueta `third_party_example`.
- **Confirmación formal de cobertura (opcional progresiva):** revisar y confirmar las `205` partidas `high_confidence_unverified_ts` + `estimated_cv` a `verified` + `verified_exact`.

## Incidencias abiertas en `issues` (27 abiertas)
| Categoría | Severidad | Abiertas | Motivo |
|---|---|---:|---|
| `subtitles_rate_limit` | `warning` | 23 | Cuota `HTTP 429` de YouTube `timedtext` (no bloqueante para CV ni para la web) |
| `numbering` | `warning` | 1 | `TuiOXPJ99oM` sin número en título/descripción (asignado `#52`) |
| `numbering_duplicate` | `warning` | 1 | `8_0CJplHKuk` numerado oficialmente `#39` duplicado (etiquetado `#39b`) |
| `playlist_gap` | `info` | 1 | `cPbMkSGJKZU` (`#11`) ausente de la playlist oficial |
| `audit_not_found_game` | `info` | 1 | Ep. `#7` Phil Gordon (`third_party_example`, legítimamente ausente de `ch355isgrt`) |
