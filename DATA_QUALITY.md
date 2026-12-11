# DATA_QUALITY.md — Control de calidad y cobertura

Última actualización: 2026-12-11.

> **Estado del catálogo:** 67 episodios auditados, 205 partidas jugadas emparejadas y 6.594 posiciones indexadas. Hay 3 partidas confirmadas manualmente y 4 marcas exactas. El cuarto caso es un ejemplo de un tercero con marca confirmada. La revisión de los cortes de #25 y #40 encontró dos finales de partida fechados durante el repaso.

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
| Evidencias registradas (`verification_evidence`) | **709** | **725** | 12 evidencias visuales de aquella pasada y 4 confirmaciones manuales posteriores |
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
| Apariciones | Identidad de la partida | Marca del vídeo |
|---|---|---|
| 202 jugadas | Emparejada con alta confianza | Estimada por el análisis de las imágenes |
| 3 jugadas | Confirmada manualmente | Confirmada manualmente |
| 9 abortadas | Sin partida enlazada de Chess.com | Estimada por el análisis de las imágenes |
| 1 ejemplo de tercero (#7, Phil Gordon) | Sin partida enlazada de Chess.com | Confirmada manualmente |

- Clasificación de aperturas: **257 / 257** completas (`0` incompletas), `3 865` EPDs en `openings`, roles `hikaru_plays = 136`, `hikaru_faces = 104`, `mutual = 17`.

## Revisión manual

Las confirmaciones ya registradas son #24 partida 3 y #36 partidas 3 y 5, tanto en identidad como en marca. La marca del ejemplo de Phil Gordon (#7 partida 1) también está confirmada. Quedan 202 partidas jugadas con identidad de alta confianza y marca estimada.

### Cortes revisados en la fase 2

Revisé las copias locales de los vídeos cuadro a cuadro. Estas observaciones quedan documentadas para una futura corrección de datos.

| Episodio | Marcas guardadas | Evidencia y propuesta |
|---|---|---|
| #25, partida 1 | Fin 10:19. Análisis 10:16. | El mate con caballo se ve a 10:14, el mensaje de victoria a 10:15 y el tablero retrocede a partir de 10:17. Propuesta de fin a **10:14** y de enlace al repaso a **10:17**. El 10:16 actual deja un segundo de entrada. [Ver corte](https://www.youtube.com/watch?v=e37HyKH9QEg&t=613s) |
| #40, partida 1 | Fin 09:51. Análisis 09:39. | El mate con Dh6 se ve a 09:20, el mensaje de victoria a 09:21 y el tablero retrocede a partir de 09:22. A 09:39 y 09:51 el repaso ya está en marcha. Propuesta de fin a **09:20** y de enlace al repaso a **09:22**. [Ver corte](https://www.youtube.com/watch?v=HLypoPQbrOg&t=559s) |

## Incidencias abiertas en `issues` (27 abiertas)
| Categoría | Severidad | Abiertas | Motivo |
|---|---|---:|---|
| `subtitles_rate_limit` | `warning` | 23 | Cuota `HTTP 429` de YouTube `timedtext` (no bloqueante para CV ni para la web) |
| `numbering` | `warning` | 1 | `TuiOXPJ99oM` sin número en título/descripción (asignado `#52`) |
| `numbering_duplicate` | `warning` | 1 | `8_0CJplHKuk` numerado oficialmente `#39` duplicado (etiquetado `#39b`) |
| `playlist_gap` | `info` | 1 | `cPbMkSGJKZU` (`#11`) ausente de la playlist oficial |
| `audit_not_found_game` | `info` | 1 | Ep. `#7` Phil Gordon (`third_party_example`, legítimamente ausente de `ch355isgrt`) |
