# Evaluación de recuperación

Versión editorial en español. [Original preservado](../../../evaluation/legacy/protocol-before-2026-12-03.md) · [Índice de entrega](../README.md).
Estado: **Documento histórico superado**. Las propuestas y pendientes históricos se leen con su fecha;
los resultados actuales están en el estudio prospectivo. Los comandos y rutas
en código se interpretan desde la raíz del repositorio.

Las 100 preguntas de `queries.json` son **candidatas sin revisión humana**. No constituyen un benchmark validado ni resultados. Se reservan 20 consultas para ajuste y 80 para evaluación, manteniendo juntas las traducciones de cada pregunta. Antes de experimentar, confirmar en el snapshot cuáles son respondibles y corregir `answerable`; no ajustar la recuperación con las preguntas de test.

La segmentación `structural-openai-v4-semantic-sections` separa descripción, request y respuestas por código HTTP, conservando los campos de cada operación en fragmentos YAML válidos. Evita duplicar esquemas completamente expandidos y conserva los modelos que necesitan evidencia independiente. Al cambiar el conjunto de pasajes cambian sus IDs y el pool: volver a comparar y anotar antes de calcular métricas. Un Recall@5 de este snapshot no es directamente comparable con otro calculado sobre el pool de la segmentación anterior. La consulta de cambio de SIM reportada durante el desarrollo es un caso de diagnóstico, no una pregunta de test reservada.

### Procedimiento

1. Fijar un snapshot completo y registrar sus modelos, dimensiones, segmentación, manifiesto y versiones del código. Las actualizaciones crean un snapshot nuevo.
2. Crear el pool de ajuste: `python -m scripts.evaluate pool --snapshot UUID --split adjust --output artifacts/evaluation/adjust-pool.json`.
3. Un revisor humano ejecuta `python -m scripts.evaluate annotate --pool artifacts/evaluation/adjust-pool.json --annotator NOMBRE --qrels artifacts/evaluation/qrels.json`. Los grados son 0 (irrelevante), 1 (parcial) y 2 (directo); cada juicio conserva autor y fecha. Revisar también documentación fuera del pool para encontrar pasajes relevantes omitidos y agregarlos a los juicios.
4. Ajustar solo con ese conjunto y congelar configuración. Crear el pool de test con `--split test` y una ruta diferente, y anotarlo con el mismo procedimiento.
5. Ejecutar `python -m scripts.evaluate run --pool artifacts/evaluation/test-pool.json --qrels artifacts/evaluation/qrels.json --split test --output artifacts/evaluation/results`.

Los rankings utilizan exactamente los RPC SQL de producción, BM25 k1=1.5/b=0.75, 50 candidatos por índice, RRF=60 con desempate por ID, 30 candidatos para Cohere y 10 resultados. Query embeddings: texto original, RETRIEVAL_QUERY; documentos: texto y título en el campo `title`, RETRIEVAL_DOCUMENT; vectores 768 normalizados. El recolector Python original no traduce; la condición traducida (`scripts/run_translated_evaluation.py`) aplica primero el prompt de `prepareRetrievalQuery` y congela las traducciones.

El pool conserva fragmentos, scores, ranks híbridos, uso del proveedor y tiempos. Fallos de Cohere quedan excluidos de la variante rerank; se informa además la comparación híbrida/rerank sobre las mismas consultas exitosas. Queries sin pasajes relevantes confirmados no reciben métricas de ranking. Las preguntas sin respuesta se informan por separado con confirmación humana, y la fidelidad/abstención del chat requiere una evaluación adicional.

`Recall@5` usa el total de pasajes relevantes conocidos, no solo los cinco recuperados. El pooling puede omitir pasajes relevantes: documentar esa limitación. MRR se calcula sobre los diez resultados disponibles (MRR@10). Los valores monetarios permanecen `null` hasta contar con facturación medida: las unidades de Cohere no equivalen por sí solas a dólares. Exportar la facturación real de proveedores y reportar costo de ingesta separado de consulta.

Los archivos de `artifacts/` son ignorados por Git. Compartir solo resultados y fuentes públicas auditados; los mensajes o datos de usuarios no se incluyen en los experimentos.

### Evaluación automática con RAGAS y DeepEval

El laboratorio permite evaluar con cada motor por separado o con ambos. **Evaluar con ambos** genera una sola respuesta por método y entrega a los dos motores la pregunta original, esa respuesta y los mismos pasajes ordenados del snapshot. Los pasajes provienen de la búsqueda preparada en inglés; el generador y los jueces reciben la pregunta original, sin historial. Cada método reserva una consulta de cuota; el uso de ambos jueces agrega llamadas al proveedor evaluador. Una nueva ejecución genera una nueva respuesta.

| Motor / métrica                 | Interpretación                                                                                          | Rango | Referencia oficial                                                                                                               |
| ------------------------------- | ------------------------------------------------------------------------------------------------------- | ----- | -------------------------------------------------------------------------------------------------------------------------------- |
| RAGAS / Faithfulness            | Afirmaciones respaldadas por el contexto sobre total de afirmaciones                                    | 0–1   | [Definición y cálculo](https://docs.ragas.io/en/stable/concepts/metrics/available_metrics/faithfulness/)                         |
| RAGAS / Answer Relevancy        | Similitud coseno media de la pregunta con preguntas reconstruidas desde la respuesta; penaliza evasivas | −1–1  | [Response Relevancy](https://docs.ragas.io/en/stable/concepts/metrics/available_metrics/answer_relevance/)                       |
| RAGAS / Context Utilization     | Precisión promedio de pasajes útiles para la respuesta generada, considerando el orden                  | 0–1   | [Context Utilization](https://docs.ragas.io/en/stable/concepts/metrics/available_metrics/context_precision/#context-utilization) |
| DeepEval / Faithfulness         | Afirmaciones que no contradicen el contexto sobre total de afirmaciones, según el juez                  | 0–1   | [Definición y cálculo](https://deepeval.com/docs/metrics-faithfulness)                                                           |
| DeepEval / Answer Relevancy     | Proporción de afirmaciones pertinentes a la pregunta, según el juez                                     | 0–1   | [Definición y cálculo](https://deepeval.com/docs/metrics-answer-relevancy)                                                       |
| DeepEval / Contextual Relevancy | Proporción de enunciados de los pasajes pertinentes a la pregunta                                       | 0–1   | [Definición y cálculo](https://deepeval.com/docs/metrics-contextual-relevancy)                                                   |

En todas, un valor mayor es mejor según su criterio. Aunque la documentación de RAGAS describe Answer Relevancy habitualmente en 0–1, el coseno permite valores negativos; el servicio conserva su rango matemático −1–1. Ningún error o valor ausente se convierte en cero.

Los nombres compartidos no hacen intercambiables los valores: difieren las instrucciones y los procedimientos. No promediar motores ni interpretar la diferencia entre puntajes como una mejora del sistema. Context Utilization no equivale a Contextual Relevancy. Las referencias enlazan documentación que puede evolucionar; cada exportación registra la versión ejecutada (RAGAS 0.4.4 y DeepEval 4.3.5 inicialmente), modelo juez, fecha, pasajes, respuestas y errores. Las explicaciones de DeepEval también son juicios del modelo, no validación humana.

Las métricas se calculan sin respuestas ideales. [Contextual Recall](https://deepeval.com/docs/metrics-contextual-recall) y [Contextual Precision](https://deepeval.com/docs/metrics-contextual-precision) de DeepEval requieren `expected_output`; para incorporarlas hay que crear respuestas de referencia revisadas por personas, fijadas al snapshot y separadas entre ajuste y test. Los qrels de pasajes no equivalen a esas respuestas. Los umbrales de aprobación deben calibrarse con revisión humana antes de usarlos como condición de CI.

Las métricas automáticas complementan los juicios humanos de recuperación. El laboratorio excluye métodos sin pasajes y el fallback del reranker; no evalúa automáticamente la calidad de abstención de preguntas sin respuesta. Los resultados exploratorios de una pregunta no son un benchmark validado.

### Conjunto ejecutado de 20 consultas

`selected-2026-11-29/` conserva la comparación de cuatro estrategias sobre 16 preguntas respondibles y cuatro sin respuesta, con grados 0/1/2. Las 100 candidatas anteriores son otro conjunto. La anotación inicial del asistente se congeló antes de ejecutar; `user-review.json` registra la confirmación posterior de los 32 positivos y los cuatro casos sin respuesta. No representa revisión individual exhaustiva de los negativos ni convierte la muestra en test reservado.

Recalcular desde rankings y qrels archivados, sin claves ni acceso a proveedores:

```sh
python3 -m scripts.recompute_evaluation --directory evaluation/selected-2026-11-29 --output artifacts/evaluation/recomputed
python3 -m scripts.recompute_evaluation --directory evaluation/selected-2026-11-29-en --output artifacts/evaluation/recomputed-en
```

#### Condición traducida

`selected-2026-11-29-en/` repite las 80 ejecuciones con cada consulta convertida al inglés por gpt-6-luna con el prompt de `prepareRetrievalQuery`. Las traducciones se generaron una vez y quedaron en `translations.json` antes de recuperar; si alguna falla, la corrida se aborta. Se reutilizan sin cambios `queries.json`, `qrels.json.gz` (589 juicios por consulta, así que no hay pasajes sin juzgar) y `user-review.json`. `comparativa-es-en.csv` compara ambas condiciones; `results.json` incluye diferencias por método y por consulta, sensibilidad de 13 consultas y categorías. La generación repite s07, s02, s03 y s20 con la pregunta original y los rankings traducidos (`generation-*.json`, `generation-review.json`).

| Método              | Recall@5 es → en | MRR@10 es → en | nDCG@10 es → en |
| ------------------- | ---------------- | -------------- | --------------- |
| BM25                | 0,667 → 0,427    | 0,563 → 0,589  | 0,568 → 0,580   |
| Semántica           | 0,440 → 0,585    | 0,361 → 0,428  | 0,456 → 0,497   |
| Híbrida             | 0,648 → 0,679    | 0,537 → 0,579  | 0,621 → 0,630   |
| Híbrida + reranking | 0,898 → 0,904    | 1,000 → 1,000  | 0,949 → 0,973   |

BM25 pierde Recall porque el tokenizer no elimina palabras vacías: en español la consulta coincidía casi solo por identificadores, y en inglés términos como `range` o `location` coinciden con otras APIs. Es una única corrida con una traducción no determinística: los resultados son descriptivos.

Reejecutar (consume APIs): `.venv/bin/python -m scripts.run_translated_evaluation`; con una `OPENAI_API_KEY` heredada en la terminal, anteponer `env -u OPENAI_API_KEY`.

Este comando conserva la procedencia de los juicios; no usa el texto fijo `human` del evaluador histórico para atribuirlos incorrectamente. Genera una tabla agregada, el detalle por consulta y los casos N/A, conservando las cuatro estrategias. El helper se verifica con `python3 -m unittest tests_python.test_recompute_evaluation -v`.

## Métricas ampliadas

El laboratorio y los evaluadores calculan Precision@5, Recall@5, Hit Rate@5, MRR@10, MAP@10 y nDCG@10. Grados 1 y 2 cuentan como relevantes para las cinco métricas binarias; nDCG utiliza ganancias `2^grado − 1`.

Precision@5 divide por cinco, incluso si se recuperan menos chunks. Hit Rate@5 vale 1 si hay algún relevante en los primeros cinco. AP@10 suma la precisión en las posiciones relevantes hasta diez y divide por **todos** los relevantes conocidos; MAP@10 es su promedio entre consultas. El denominador no es la cantidad recuperada ni `min(10, R)`. En una sola consulta, las columnas MRR/MAP del laboratorio representan RR/AP. Los duplicados se eliminan antes de los cortes.

Los cuatro casos sin respuesta permanecen N/A en las seis métricas y se informan aparte; los promedios usan las mismas dieciséis consultas respondibles. No se infiere abstención generativa a partir de estas métricas.

Los recálculos sin llamadas a APIs están en `evaluation/six-metrics-2026-11-30/`: `original-es`, `translated-en`, `stopwords-off` y `stopwords-on`. La tabla conjunta es `comparativa.csv`; cada condición conserva métricas por consulta, casos sin respuesta, tiempos originales y hashes de los archivos fuente en `metrics.json`. Los experimentos originales no se sobrescribieron.

Para repetir un recálculo: `.venv/bin/python -m scripts.recompute_evaluation --directory evaluation/selected-2026-11-29-en --output artifacts/evaluation/six-metrics-en`. El destino debe ser distinto del origen. Definiciones: [evaluación de recuperación ordenada, Stanford](https://nlp.stanford.edu/IR-book/html/htmledition/evaluation-of-ranked-retrieval-results-1.html).

## Alcance y limitaciones

Este documento es histórico y está superado. Conserva propuestas, proveedores, alcance y lenguaje de la fecha original; no es una guía operativa ni evidencia de tareas completadas. La entrega vigente usa ocho APIs, desarrollo prospectivo y un test de 72 consultas pendiente de juicios. No ejecutar los comandos de recolección históricos para revisar resultados.

Las herramientas de revisión se describen en el [catálogo de entrega](../README.md#herramientas-de-revisión).
