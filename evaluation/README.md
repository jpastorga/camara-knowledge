# Índice de investigación

Empezar por el [resumen ejecutivo](EXECUTIVE_SUMMARY.md), seguir con el estudio
prospectivo y consultar la [guía de revisión](../REVIEWING.md) para verificar
los resultados sin credenciales. Las versiones editoriales en español
enlazan los documentos originales y los artefactos que respaldan cada tabla.

## Estado actual

| Material             | Estado                            | Lectura                                                                                                                   |
| -------------------- | --------------------------------- | ------------------------------------------------------------------------------------------------------------------------- |
| Estudio prospectivo  | Resultados actuales de desarrollo | [Informe](../docs/entrega/prospective-study-2026-12-04/README.md)                                                         |
| Test de 72 consultas | Congelado, pendiente de juicios   | [Configuración y análisis pendiente](../docs/entrega/prospective-study-2026-12-04/README.md#calibración-y-test-congelado) |
| Seguimiento A–H      | Experimentos complementarios      | [Informe](../docs/entrega/followup-2026-12-04/README.md)                                                                  |
| Estudios anteriores  | Evidencia histórica o auxiliar    | [Índice histórico](#estudios-anteriores)                                                                                  |

La comparación con fallback usa las mismas **32 consultas respondibles de desarrollo**
para los cuatro métodos, conservando el ranking híbrido ante un fallo del reranker.
nDCG@10: BM25 0,5386, semántica 0,4384, híbrida 0,6104 y reranking con fallback
0,9117; diferencia +0,3013. El análisis original de 31 consultas queda condicionado
al éxito del reranker; sus intervalos no se trasladan al cálculo con fallback.
La condición es exploratoria. Los 72 rankings del test no constituyen un
resultado final sin sus juicios.

## Estudios anteriores

Estos estudios reutilizan 20 consultas históricas: 16 con relevantes conocidos
y cuatro sin respuesta, con etiquetas originadas en el asistente. Las versiones
española e inglesa representan las mismas necesidades. Los valores óptimos de
estos barridos no sustituyen la configuración del estudio prospectivo.

| Estudio                                                                              | Evidencia histórica o auxiliar                              |
| ------------------------------------------------------------------------------------ | ----------------------------------------------------------- |
| [Barrido BM25/RRF](../docs/entrega/parameter-sweep-2026-12-03/README.md)             | 12 configuraciones BM25, 36 híbridas y combinación lineal   |
| [Comprensión de recuperación](../docs/entrega/ir-understanding-2026-12-03/README.md) | Tokenización, stemming, stopwords, HNSW, pooling y MAP      |
| [Pipeline RAG](../docs/entrega/rag-pipeline-2026-12-03/README.md)                    | Versiones, tamaños, dimensiones, abstención, costos y citas |
| [Metodología](../docs/entrega/methodology-2026-12-03/README.md)                      | Intervalos, contrastes pareados, Holm y anotación           |
| [Entrega histórica](../docs/entrega/research-delivery-2026-12-03/README.md)          | Consolidación, estratos y casos de error                    |
| [Documentos anteriores](../docs/entrega/README.md#documentos-anteriores)             | Plan y protocolo superados, conservados con su fecha        |

## Datos y reproducción

| Conjunto                                                  | Uso                                                                            |
| --------------------------------------------------------- | ------------------------------------------------------------------------------ |
| `legacy/queries-global-100.json`                          | Banco global histórico: 100 textos, 50 necesidades bilingües; alcance distinto |
| `queries.json`                                            | Copia histórica de compatibilidad                                              |
| `selected-2026-11-29/`                                    | Las 20 consultas históricas en español                                         |
| `selected-2026-11-29-en/`                                 | Las mismas necesidades con preparación inglesa congelada                       |
| `research-delivery-2026-12-03/aligned-queries-draft.json` | Borrador asistido histórico; no es el test vigente                             |
| `prospective-study-2026-12-04/`                           | Dev actual, declaraciones de anotación y test congelado                        |

```sh
.venv/bin/python -m scripts.verify_research
.venv/bin/python evaluation/prospective-study-2026-12-04/review.py verify
```

La [guía de revisión](../REVIEWING.md) incluye las dependencias y los checks del
seguimiento. Para reconstruir métricas históricas, elegir un directorio nuevo:

```sh
.venv/bin/python -m scripts.recompute_evaluation --directory evaluation/selected-2026-11-29-en --output artifacts/evaluation/recomputed-en
```

## Alcance y limitaciones

Los informes originales, datos, código registrado y manifiestos conservan sus
bytes. El README principal y este índice son navegación revisable; el verificador
histórico informa sus diferencias por separado. El
[catálogo editorial](../docs/entrega/README.md) identifica cada original y su hash.
Las versiones editoriales no son una nueva ejecución ni una modificación de la
evidencia. Cada informe reúne sus limitaciones y conserva junto a los resultados
las condiciones que cambian su interpretación.

Consultar [publicación histórica](../docs/entrega/PUBLICATION.md),
[publicación prospectiva](../docs/entrega/prospective-study-2026-12-04/PUBLICATION.md)
y [contribuciones](../docs/entrega/CONTRIBUCIONES.md) para procedencia, exclusiones
y tareas pendientes.
