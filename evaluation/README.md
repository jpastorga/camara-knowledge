# Evidencia y antecedentes

La interpretación vigente está en el [informe del estudio](../docs/estudio.md).
Este índice organiza sus fuentes por función. Los directorios fechados conservan
los artefactos originales y el estado de cada corrida; sus informes se leen como
registro de esa ejecución. Los manifiestos permiten comprobar su integridad.

## Evidencia principal

| Material                  | Fuente                                                                                                                                                                                                                    |
| ------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Corpus y versiones        | [Manifiesto](../corpus/selected-manifest.json), [versiones](../corpus/selected-versions.json)                                                                                                                             |
| Banco y familias          | [Necesidades](prospective-study-2026-12-04/queries.json), [familias](prospective-study-2026-12-04/family-decisions.json)                                                                                                  |
| Resultados de desarrollo  | [Métricas por consulta](prospective-study-2026-12-04/dev/per-query.csv), [fallos](prospective-study-2026-12-04/dev/excluded-runs.csv)                                                                                     |
| Anotación                 | [Estado](prospective-study-2026-12-04/dev/current-annotation-status.json), [confirmación](prospective-study-2026-12-04/annotation-independence-confirmation.json), [política](prospective-study-2026-12-04/ANNOTATION.md) |
| Calibración               | [Grilla](prospective-study-2026-12-04/dev/parameter-grid.csv), [selección](prospective-study-2026-12-04/test/selection-record.json)                                                                                       |
| Test pendiente de juicios | [Consultas](prospective-study-2026-12-04/test/test-queries.json), [configuración](prospective-study-2026-12-04/test/selected-config.json), [congelamiento](prospective-study-2026-12-04/test/freeze-manifest.json)        |
| Integridad y procedencia  | [Manifiesto](prospective-study-2026-12-04/publication-manifest.json), [mapa de fuentes](prospective-study-2026-12-04/source-map.json), [alcance de publicación](prospective-study-2026-12-04/PUBLICATION.md)              |

El [informe original de la corrida](prospective-study-2026-12-04/README.md)
conserva la comparación inicial condicionada a 31 rerankings exitosos. La
comparación principal incluye el fallback y siete juicios suplementarios; se explica en el
[informe vigente](../docs/estudio.md#resultado-principal-32-consultas-con-fallback).

## Experimentos complementarios

| Pregunta                                     | Evidencia                                                                                                                                                                                                                                                                            |
| -------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| ¿Cómo rinde el Cross-Encoder sobre el banco? | [Protocolo](cross-encoder-dev/protocol.json), [rankings](cross-encoder-dev/records.json), [comparación vigente sobre 32](cross-encoder-judged/summary.json), [juicios completados](cross-encoder-judged/judgments.csv), [análisis provisional de 28](cross-encoder-dev/summary.json) |
| ¿Qué aporta cada método al pool?             | [Auditoría](followup-2026-12-04/pooling.json)                                                                                                                                                                                                                                        |
| ¿Cuánto varía el reranker?                   | [Resumen de repeticiones](followup-2026-12-04/rerank-summary.json), [salidas](followup-2026-12-04/records.json)                                                                                                                                                                      |
| ¿Qué ocurre con contexto largo y generación? | [Protocolo](followup-2026-12-04/protocol.json), [resumen](followup-2026-12-04/summary.json), [revisión del entorno](followup-2026-12-04/collection-environment-review.json)                                                                                                          |
| ¿Cómo revisar las citas?                     | [Planilla de 60 pares](followup-2026-12-04/citation-review.csv)                                                                                                                                                                                                                      |
| ¿Qué muestran los diálogos controlados?      | [Protocolo](followup-2026-12-04/multiturn-protocol.json), [transcripciones](followup-2026-12-04/multiturn-records.json)                                                                                                                                                              |
| ¿Cómo se conserva la corrida?                | [Manifiesto](followup-2026-12-04/publication-manifest.json), [informe original A–H](followup-2026-12-04/README.md)                                                                                                                                                                   |

## Estudios anteriores

Los estudios siguientes usan 20 consultas históricas: 16 con relevantes conocidos
y cuatro sin respuesta, con etiquetas originadas en el asistente. Sus versiones
española e inglesa representan las mismas necesidades. Las muestras y los
parámetros elegidos se mantienen separados del desarrollo vigente.

| Tema                                                                  | Original conservado                                                                                                                                                   |
| --------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Barridos BM25, RRF y combinación lineal                               | [Barrido de parámetros](parameter-sweep-2026-12-03/README.md)                                                                                                         |
| Tokenización, stemming, stopwords, HNSW, pooling y MAP                | [Comprensión de recuperación](ir-understanding-2026-12-03/README.md)                                                                                                  |
| Versiones, tamaños de chunks, dimensiones, abstención, costos y citas | [Pipeline RAG](rag-pipeline-2026-12-03/README.md)                                                                                                                     |
| Intervalos, contrastes pareados, Holm y anotación                     | [Metodología](methodology-2026-12-03/README.md)                                                                                                                       |
| Consolidación, estratos y casos de error                              | [Síntesis histórica](research-delivery-2026-12-03/README.md)                                                                                                          |
| Primeras corridas y variantes de stopwords                            | [Informe inicial](selected-2026-11-29/informe.txt), [variante](selected-2026-11-29-stopwords-v4/informe.txt), [seis métricas](six-metrics-2026-11-30/comparativa.csv) |
| Planes y protocolos superados                                         | [Plan inicial](legacy/plan-2026-11-17.md), [protocolo anterior](legacy/protocol-before-2026-12-03.md), [informe anterior](legacy/informe-2026-11-29.txt)              |

El [banco global histórico](legacy/queries-global-100.json), la
[copia de compatibilidad](queries.json) y el
[borrador de necesidades](research-delivery-2026-12-03/aligned-queries-draft.json)
se conservan como antecedentes. El banco vigente está en el apartado de evidencia principal.

## Verificación y conservación

La [guía de revisión](../REVIEWING.md) describe instalación, verificadores y
preparación de paquetes de anotación. Las verificaciones usan entradas congeladas,
sin credenciales ni llamadas a modelos.

Los informes originales, datos, código registrado y manifiestos mantienen sus
bytes y rutas. El README principal, este índice y `.gitignore` son navegación
revisable; el verificador histórico informa sus diferencias por separado.
El [alcance de publicación histórica](PUBLICATION.md) documenta los archivos
incluidos y las exclusiones.
