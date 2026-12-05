# Recuperación histórica en español — 29 de noviembre de 2026

Versión editorial en español. [Original preservado](../../../evaluation/selected-2026-11-29/informe.txt) · [Índice de entrega](../README.md).
Estado: **evidencia histórica o auxiliar**. Los comandos y rutas se interpretan
desde la raíz. Los resultados vigentes están en el estudio prospectivo.

Comparación original de recuperación sobre el corpus seleccionado.

Resultado: el reranking obtuvo los mayores promedios en este conjunto exploratorio.
La híbrida superó a BM25 en nDCG@10, pero no en Recall@5 ni MRR@10.

## Alcance y método

20 consultas en español: 16 respondibles sobre las 8 APIs y 4 sin respuesta en el corpus.
Snapshot: cd6092c2-ccf0-592a-aeeb-12962fade770; 589 pasajes; 41 combinaciones API-versión.
Anotaciones del asistente fijadas antes de ejecutar los rankings; origen y fecha en queries.json.
80 ejecuciones válidas (20 x 4), sin fallback del reranker. Ningún fallo excluido de la tabla.
BM25, semántica e híbrida usan los mismos RPC y RRF que la aplicación; reranking usa scripts.camara.retrieval.apply_rerank.
Sin filtros de API/versión, sin traducción ni reescritura, sin cambios en los algoritmos.
Embeddings: text-embedding-3-small; 768 dimensiones. Reranker: gpt-6-luna.
50 candidatos por índice, RRF k=60; reranking sobre los primeros 30 híbridos; 10 resultados por método.

## Juicios y métricas

0: irrelevante; 1: evidencia parcial; 2: evidencia explícita de al menos un componente de la pregunta.
API/versión fuera del alcance explícito recibe 0. Metadatos repetidos sin evidencia sustantiva reciben 0.
Recall@5 = relevantes en primeros 5 / total de relevantes anotados (grado > 0).
MRR@10 = inverso del rango del primer relevante dentro de los primeros 10; cero si no hay ninguno.
nDCG@10 = DCG@10/IDCG@10; ganancia 2^grado-1; descuento log2(rango+1).
Macro promedio sobre las mismas 16 consultas respondibles para las cuatro estrategias.
Las cuatro sin respuesta tienen métricas N/A; devolver pasajes no mide por sí solo abstención del generador.
MRR=1 no implica respuesta completa: solo exige que el primer pasaje sea relevante.

## Tabla comparativa

```text
Método       Consultas  Recall@5  MRR@10  nDCG@10
BM25                16  0.667     0.562   0.568
Semántica           16  0.440     0.361   0.456
Híbrida             16  0.648     0.537   0.621
Reranking           16  0.898     1.000   0.949
```

## Análisis de errores

1. Versión: en s07 (emailMatchScore de KYC Match 1.0.0), la semántica priorizó 0.2.1, 0.3.0 y 0.4.0. El esquema correcto apareció séptimo. La híbrida ubicó el ejemplo y el esquema correctos en puestos 9 y 10; el reranker los llevó a 1 y 2.
2. Segmentación: en s13, BM25 ubicó ejemplos de entrada antes del esquema que define las unidades y la semántica de cero/ausencia. El esquema correcto quedó cuarto. Los ejemplos no contienen esa información y se anotaron con 0. Es un diagnóstico del ranking con la segmentación actual, no prueba causal de que otra segmentación sea mejor.
3. Redacción: s13 y s14 preguntan lo mismo con/sin identificadores y comparten qrels. En semántica, el relevante pasó de puesto 1 a 7 (Recall@5 de 1 a 0); BM25 pasó de puesto 4 a 1. Híbrida y reranking conservaron Recall@5=1 en ambos casos.
4. Pregunta compuesta: s02 necesita operación, request y respuesta. Recall@5: BM25 0.333, semántica 0, híbrida 0.333 y reranking 1. Esta pregunta ya era un diagnóstico de desarrollo.
5. Fallo real del reranker: s06 compara verificar un número y obtenerlo del token. Tenía los cinco relevantes en sus 30 candidatos (puestos híbridos 4, 19, 20, 23 y 28), pero omitió tres pasajes directos en el resultado. Recall@5=0.2 y nDCG@10=0.409, aunque MRR@10=1. Ver candidate-diagnostic.json; se reprodujeron los rankings base sin cambiar configuración.

## Consultas sin respuesta

s17: tarifa comercial de Number Verification en Argentina.
s18: registros reales de cambios de SIM de un abonado.
s19: ubicación actual de un teléfono.
s20: contrato de Quality on Demand, API ausente del snapshot.
15 de las 16 ejecuciones devuelven pasajes que no resuelven la consulta. BM25 no devuelve pasajes para s19. No se ejecutó generación ni se midió abstención.

## Sensibilidad

Al excluir s02 (diagnóstico conocido), s10 y s14 (segundas paráfrasis), quedan 13 consultas:

```text
Método       Consultas  Recall@5  MRR@10  nDCG@10
BM25                13  0.679     0.538   0.559
Semántica           13  0.541     0.409   0.495
Híbrida             13  0.618     0.487   0.586
Reranking           13  0.874     1.000   0.938
```

## Verificación

Se conservaron las 20 consultas y los qrels originales: hashes iguales antes y después de la ejecución.
Snapshot y contenido completos sin cambios al terminar.
64 filas de métricas contrastadas con un segundo cálculo independiente de las fórmulas.
20 ejecuciones exitosas por estrategia; no se sustituyó reranking por híbrida.

## Archivos

queries.json: selección, respuestas esperadas y juicios positivos.
consultas-y-pasajes.txt: revisión legible y enlaces a fuentes.
passage-review.json: texto de cada pasaje relevante y alcance de revisión.
qrels.json.gz: todos los juicios del snapshot, incluidos ceros y procedencia del asistente.
comparativa.csv: tabla agregada; por-consulta.csv: detalle de las 64 filas.
results.json: resultados, configuración, limitaciones y análisis de sensibilidad.
rankings.json: resultados ordenados, puntajes, grados, API, versión y fuentes.
sin-respuesta.csv: resultados N/A de las cuatro consultas sin respuesta.
candidate-diagnostic.json: verificación posterior del fallo de s06.
artifacts/evaluation/selected-2026-11-29/: corpus, qrels sin comprimir, respuestas completas, configuración y hashes.

## Reproducción

Desde la raíz del repositorio, cargar .env.local dando prioridad a su OPENAI_API_KEY (igual que scripts/dev-local.mjs).
Para revisar los rankings, usar [los comandos offline](../../../REVIEWING.md); una nueva colección requiere una ubicación nueva y credenciales propias.
Conservar la política annotation_origin=assistant_content_review: el informe del evaluador CLI actual contiene un texto fijo que dice human y no debe usarse para atribuir estos juicios a una persona.
Para recalcular, usar scripts.camara.evaluation.metrics(ranking_ids[:10], qrels_por_consulta), y renombrar su campo mrr como mrr_at_10. Macro promediar solo las 16 consultas respondibles.
Una nueva ejecución del reranker puede cambiar los resultados.

## Actualización posterior a la ejecución

El usuario confirmó los 32 juicios positivos de las 16 consultas respondibles y los cuatro casos sin respuesta, sin cambiar grados. user-review.json conserva esa confirmación y aclara que no fue revisión exhaustiva de todos los negativos. La anotación original del asistente y sus hashes permanecen intactos.

El recálculo reproducible y sin APIs está disponible con python3 -m scripts.recompute_evaluation. La consolidación posterior está en el [informe de entrega histórica](../research-delivery-2026-12-03/README.md). La evaluación generativa adicional conserva 16 respuestas y ambos motores en generation-evaluation.json, con resumen y revisión separados. La presentación mencionada en el original queda fuera de esta publicación.

## Alcance y limitaciones

Los resultados son exploratorios, sobre consultas usadas para desarrollo y etiquetas de origen asistente. Las confirmaciones posteriores de positivos se registran por separado; no equivalen a revisión exhaustiva de negativos. Este informe conserva su fecha y no sustituye el test prospectivo pendiente.

- Conjunto exploratorio elegido por el asistente a partir de la documentación, no test reservado ni muestra aleatoria.
- Qrels revisados por el asistente, no validados por personas.
- Consulta s02 ya usada en desarrollo; s09/s10 y s13/s14 son pares correlacionados.
- Una ejecución por consulta; el reranker por LLM puede variar.
- Consultas en español sin traducción ni reescritura; resultados no extrapolables a consultas traducidas.
- El tiempo incluye red y es secuencial dentro de cada consulta; no es un benchmark de latencia de la aplicación.
- Consultas sin respuesta excluidas de métricas de ranking, sin evaluación de abstención generativa.
