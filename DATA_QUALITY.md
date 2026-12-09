# DATA_QUALITY.md — Control de calidad y cobertura

Última actualización: 2026-12-09

## Criterios de verificación
- `verified` (partida): coincidencia exacta de ≥ 8 medias jugadas consecutivas o ≥ 3 posiciones EPD distintivas confirmadas visualmente (o validación manual directa en `review_server.py`), coherente con color y Elo.
- `verified_exact` (marca temporal): comprobado visualmente o manualmente que `&t=SEGUNDOSs` abre el vídeo dentro de ±1 s del inicio real de la partida (`game_start_sec`), excluyendo partidas abortadas e introducciones largas.
- Prohibido promover a `verified` basándose únicamente en títulos, descripciones, fechas de publicación o transcripción automática.

## Informe de cobertura actual
| Métrica | Valor actual | Objetivo |
|---|---|---|
| Total de episodios localizados | 66 (hasta 2026-12-06; revalidar playlist) | 100 % |
| Episodios procesados en SQLite | 0 (pendiente de ejecución local) | 100 % |
| Partidas detectadas en vídeo | Pendiente | 100 % |
| Partidas emparejadas con `ch355isgrt` | Pendiente | 100 % de las disponibles |
| Marcas temporales verificadas (±1 s) | 0 | 100 % |
| Conjunto de validación Lichess (`ebNLDsrt`, 14 partidas, Ep. #1–#6) | Pendiente de cruce independiente | 14/14 verificadas |

## Incidencias conocidas a vigilar durante la ingesta
1. **Nombres difuminados:** descartar OCR de usuario rival como regla obligatoria de emparejamiento.
2. **Posibles partidas no presentes en `ch355isgrt`:** comprobar si existen cuentas secundarias o partidas anuladas/eliminadas (especialmente en #46 y #57) y registrarlas como `not_found` en lugar de omitirlas del episodio.
3. **Meses vacíos en Chess.com (octubre 2025, diciembre 2025):** confirmar si corresponden a pausas reales de grabación o a cambios de cuenta.
4. **Ep. #7 (Phil Gordon):** etiquetar explícitamente como `appearance_type = 'third_party_example'`.
5. **Ep. #52 (`TuiOXPJ99oM`):** fijar `episode_number = 52` con nota de ausencia en título original.
