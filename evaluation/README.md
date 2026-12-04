# Evaluación del corpus seleccionado

Este directorio reúne la selección de evidencia de investigación publicada junto con la aplicación. El [alcance de publicación](PUBLICATION.md) identifica los archivos entregados, los excluidos y las limitaciones de reproducción; el [manifiesto](publication-manifest.json) conserva sus hashes. Los informes fechados mantienen su estado histórico original.

Para empezar, leer el [resumen ejecutivo](EXECUTIVE_SUMMARY.md), después el [seguimiento A–H](followup-2026-12-04/README.md) y finalmente la [guía de verificación](../REVIEWING.md). El seguimiento añade contribuciones al pool, repeticiones del reranker, comparación con contexto largo y evaluación automática de respuestas; conserva pendientes los juicios humanos del test y la calibración del juez.

## Actualización: estudio prospectivo del 4 de diciembre

El [paquete prospectivo](prospective-study-2026-12-04/README.md) publica el banco bilingüe revisado, juicios dev A/B con independencia confirmada por el usuario, métricas e intervalos reproducibles, barrido de parámetros y configuración congelada antes de recoger 72 consultas test. La procedencia y corrección de autoría están documentadas. Las etiquetas y métricas finales de test siguen pendientes. Este paquete tiene su propio manifiesto; no reemplaza los hashes ni resultados históricos.

```sh
python evaluation/prospective-study-2026-12-04/review.py verify
```

## Qué conjunto corresponde a cada etapa

| Material                                                  | Alcance y estado                                                                                                        |
| --------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------- |
| `legacy/queries-global-100.json`                          | Banco histórico global: 100 textos, 50 necesidades español/inglés; no benchmark validado para las ocho APIs             |
| `queries.json`                                            | Copia histórica conservada para compatibilidad; no es el conjunto experimental actual                                   |
| `selected-2026-11-29/`                                    | Experimento ejecutado: 20 consultas, 16 con relevantes conocidos y cuatro sin respuesta, español original               |
| `selected-2026-11-29-en/`                                 | Mismas 20 necesidades y qrels, con preparación al inglés congelada                                                      |
| `research-delivery-2026-12-03/aligned-queries-draft.json` | Nuevo borrador estratificado para ocho APIs, con referencias a chunks; requiere revisión humana y no es un test sellado |

Las 20 preguntas ejecutadas se utilizaron después para ajustar parámetros y estudiar alternativas. Aunque su etiqueta histórica diga `test`, ahora se consideran desarrollo heredado. No convertir traducciones o paráfrasis en nuevas observaciones independientes.

## Pipeline realmente utilizado

- Corpus seleccionado: ocho APIs, 41 combinaciones API-versión y 589 chunks estructurales. Snapshot `cd6092c2-ccf0-592a-aeeb-12962fade770`.
- Fuentes y versiones: `corpus/selected-manifest.json` y `corpus/selected-versions.json`. El manifiesto global histórico representa otro alcance.
- Chunking: overview, request y respuestas por código HTTP; YAML válido, resolución de referencias y límite original de 6000 caracteres. Los esquemas ya expandidos no se duplican.
- Embeddings: OpenAI `text-embedding-3-small`, `dimensions=768`. Entrada documental `title + "\n" + content`; consulta como texto. Normalización L2 en documentos y consultas. No se utilizan los parámetros de task type del proveedor anterior.
- Recuperación original: BM25 k1=1,5 y b=0,75, hasta 50 candidatos por índice; fusión RRF con k=60 y desempate por ID.
- Reranking: LLM `gpt-6-luna` mediante OpenCode, sobre hasta 30 candidatos híbridos y salida de hasta diez. No se utiliza Cohere en el pipeline actual.
- Preparación de consulta: el chat convierte la pregunta a una búsqueda concisa en inglés con el prompt de `prepareRetrievalQuery`; conserva API, versiones, identificadores y negaciones. La aplicación tiene fallback al original. La evaluación inglesa histórica congeló las preparaciones y no admitió fallback silencioso.
- Generación: `gpt-6-luna`; las muestras históricas son sin historial, no una validación completa de la conversación real.
- Jueces: RAGAS 0.4.4 y DeepEval 4.3.5, ambos con `gpt-4o-mini` en las ejecuciones inspeccionadas. Dos frameworks no equivalen a dos modelos jueces independientes.

Los barridos de parámetros, tokenización y dimensiones están separados de esos valores originales. No se presentan sus máximos como test independiente ni como cambios ya integrados a la aplicación.

## Métricas y juicios

Se calculan P@5, Recall@5, HitRate@5, MRR@10, MAP@10 y nDCG@10; algunos estudios añaden Recall@10. Los grados son 0,1,2; grados positivos cuentan como relevantes y nDCG usa ganancia `2^grado-1`. AP@10 divide por todos los relevantes conocidos; MAP es su media entre consultas, no AP de una sola pregunta. Precision@5 siempre divide por cinco.

Las cuatro consultas sin relevantes conocidos quedan N/A en ranking y se evalúan aparte para abstención. Recall y el ideal de nDCG dependen de los relevantes conocidos. Un archivo con ceros para todos los demás chunks no demuestra revisión semántica humana exhaustiva.

La anotación histórica se originó en el asistente. `user-review.json` conserva la confirmación posterior de 32 positivos y cuatro casos sin respuesta; no acredita dos anotadores independientes. Se mantiene la procedencia original y no se usa un texto fijo del evaluador para atribuirla a una persona.

Los fallos de reranking no se cuentan como reranking aplicado. Reportar además tasa de fallo, fallback y comparación sobre las mismas consultas válidas.

## Evidencia disponible

- [Informe del barrido de parámetros](parameter-sweep-2026-12-03/README.md).
- [Tokenización, stemming, stopwords, búsqueda exacta/HNSW y pooling](ir-understanding-2026-12-03/README.md).
- [Chunking, versiones, dimensiones, abstención, costos y reescritura](rag-pipeline-2026-12-03/README.md).
- [Metodología, IC, tests pareados, Holm y guía de anotación](methodology-2026-12-03/README.md).
- [Entrega de investigación y desalineación del banco global](research-delivery-2026-12-03/README.md).

Las tablas de RAGAS y DeepEval se informan por motor. Faithfulness evalúa respaldo respecto del contexto; no garantiza respuesta completa ni que la fuente citada concreta respalde cada afirmación. Las referencias de respuesta, calibración humana y precisión manual de citas se distinguen de los juicios automáticos.

## Recalcular sin proveedores

```bash
.venv/bin/python -m scripts.recompute_evaluation --directory evaluation/selected-2026-11-29 --output artifacts/evaluation/recomputed
.venv/bin/python -m scripts.recompute_evaluation --directory evaluation/selected-2026-11-29-en --output artifacts/evaluation/recomputed-en
.venv/bin/python evaluation/methodology-2026-12-03/statistical_analysis.py
```

Los rankings JSON, qrels y hashes permiten recalcular métricas. También se exportaron ocho archivos TREC run, uno por idioma y método, para los veinte casos históricos. Recalcular métricas desde rankings congelados no equivale a volver a ejecutar la recuperación o los modelos.

Para recolectar una evaluación nueva, elegir explícitamente el archivo de consultas y su partición. No utilizar por defecto el banco global histórico ni tratar el nuevo borrador como test aprobado. Antes de reportar un test nuevo, revisar alcance, familias, referencias y qrels, congelar configuración y documentar modelos, código y fallos.

## Costos y publicación

El costo informado del reranker y de la preparación al inglés se conserva por consulta. Embeddings históricos, jueces, base de datos y hosting no tienen facturación completa registrada: permanecen desconocidos, no cero. No atribuir causalmente una caída de Recall a stopwords sin su ablation; el filtro conservador fue medido y empeoró nDCG en la condición original.

Se publica una selección revisada del material de investigación, sin claves, entorno local ni conversaciones privadas. Las cachés de proveedores y embeddings y las ejecuciones reemplazadas no se incluyen. La reproducción offline de todas las llamadas a modelos no está cubierta; consultar [PUBLICATION.md](PUBLICATION.md). Los protocolos y bancos históricos anteriores se preservan en `legacy/`, identificados como superados, para no reescribir la historia del experimento.
