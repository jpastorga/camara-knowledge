# Seguimiento de las observaciones A–H

Versión editorial en español. [Original preservado](../../../evaluation/followup-2026-12-04/README.md) · [Índice de entrega](../README.md).
Estado: **Experimentos complementarios de desarrollo**. Las propuestas y pendientes históricos se leen con su fecha;
los resultados actuales están en el estudio prospectivo. Los comandos y rutas
en código se interpretan desde la raíz del repositorio.

## Objetivo

Medir aportes al pool, variación del reranker, contexto largo y seguimientos conversacionales.

## Método y muestra

Dev complementario: pool de 40 necesidades; tres rerankings en ocho necesidades/siete familias; 30 respuestas de diez casos en tres condiciones y tres diálogos controlados. Las muestras permanecen separadas del resultado principal de 31 consultas.

## Resultados y evidencia

El seguimiento añade mediciones complementarias de desarrollo. [status.json](../../../evaluation/followup-2026-12-04/status.json) conserva el estado de las observaciones A–H registrado en la corrida.

### Lectura en tres pasos

1. [Resumen ejecutivo](../../../evaluation/EXECUTIVE_SUMMARY.md): conclusión, cuatro métodos y alcance.
2. Este informe: pooling, variabilidad, contexto largo y generación.
3. [Protocolo fijado antes de las llamadas](../../../evaluation/followup-2026-12-04/protocol.json), [resultados crudos](../../../evaluation/followup-2026-12-04/records.json) y [resumen recalculable](../../../evaluation/followup-2026-12-04/summary.json).

### A. Configuración y test

Las 72 consultas del test mantienen sus textos, rankings y configuración congelados. Sus planillas siguen sin juicios. No se usan los nuevos casos de dev como sustituto del test ni se cambian parámetros a partir de sus resultados. Producción conserva BM25 1.5/0.75 y RRF60 hasta validar el cambio; test usa BM25 0.9/0.5 e híbrida 0.9/0.3/RRF60. La diferencia queda explícita, sin afirmar equivalencia.

PostgreSQL elige el plan de búsqueda densa. Los 59 planes SQL medidos fueron exactos; los planes HTTP autenticados no se inspeccionaron. La existencia de HNSW no demuestra su uso. Las consultas inglesas congeladas tampoco reproducen la preparación dinámica ni su fallback.

### B. Aporte al pool ampliado

Se reconstruyeron exactamente **1.733 pares**, con **69 positivos conocidos**, en 40 necesidades de dev. El pool incluye top20 de BM25/semántica/híbrida, top10 del reranker exitoso, top20 de BM25 en español, variantes de calibración y candidatos de fuente. Los top10 de los cuatro métodos no contienen pares sin juzgar.

| Método    | Positivos recuperados top10 | Positivos exclusivos entre cuatro top10 | Positivos exclusivos del aporte al pool completo |
| --------- | --------------------------: | --------------------------------------: | -----------------------------------------------: |
| BM25      |                          43 |                                       0 |                                                0 |
| Semántica |                          44 |                                       2 |                                                1 |
| Híbrida   |                          48 |                                       0 |                                                0 |
| Reranking |                          60 |                                       9 |                                                0 |

El reranker incorporó cinco pares exclusivos al pool, todos juzgados irrelevantes; **ningún positivo depende exclusivamente de su aporte**. Los nueve positivos exclusivos entre top10 ya estaban cubiertos por otras corridas, variantes o fuentes. Esto limita esa explicación concreta de favoritismo, sin probar exhaustividad, independencia ni ausencia de sesgo. Hay 39 rerankings exitosos sobre 40 necesidades. [Datos y hashes](../../../evaluation/followup-2026-12-04/pooling.json).

### C. Procedencia y proceso de anotación

Kappa=1.00 corresponde a 377 pares y ocho necesidades, no al test. La declaración de dos anotadores humanos independientes y la corrección de metadatos permanecen trazables. El acuerdo no prueba identidad, independencia ni corrección. El [formulario de proceso](ANNOTATION_PROCESS.md) está **pendiente de completar por las personas que anotaron**; este paquete no inventa fechas, firmas ni juicios humanos. El estudio histórico conserva su origen asistente.

### D–E. Repeticiones del reranker

Se fijó una necesidad respondible por API según su fila en el banco, sin seleccionar por métricas: ocho necesidades y siete familias. Para cada una se repitió **tres veces** el mismo top30 global de candidatos y su orden, con el mismo prompt/modelo gpt-6-luna, sin semilla. Las 24 llamadas completaron y sus salidas están completamente juzgadas por los qrels de dev existentes.

| Necesidad                           | nDCG medio | Desvío muestral | Mínimo–máximo | Overlap top10 medio |
| ----------------------------------- | ---------: | --------------: | ------------: | ------------------: |
| device-swap-point_fact-01           |     1.0000 |          0.0000 | 1.0000–1.0000 |               0.700 |
| kyc-fill-in-point_fact-03           |     1.0000 |          0.0000 | 1.0000–1.0000 |               0.867 |
| kyc-match-version_comparison-03     |     0.7510 |          0.0366 | 0.7246–0.7927 |               0.733 |
| kyc-tenure-point_fact-01            |     1.0000 |          0.0000 | 1.0000–1.0000 |               0.867 |
| location-retrieval-point_fact-02    |     1.0000 |          0.0000 | 1.0000–1.0000 |               0.733 |
| location-verification-point_fact-01 |     0.9421 |          0.1003 | 0.8262–1.0000 |               0.667 |
| number-verification-point_fact-01   |     1.0000 |          0.0000 | 1.0000–1.0000 |               0.867 |
| sim-swap-point_fact-03              |     1.0000 |          0.0000 | 1.0000–1.0000 |               1.000 |

Un desvío cero de nDCG no implica el mismo ranking: pueden cambiar chunks irrelevantes sin mover la métrica. El overlap es la intersección normalizada de los top10, sin medir el orden interno. [Cada ejecución](../../../evaluation/followup-2026-12-04/records.json), [resumen por necesidad](../../../evaluation/followup-2026-12-04/rerank-summary.json).

La comparación siguiente usa las mismas ocho necesidades: BM25, semántica e híbrida son los rankings globales congelados; reranking es el promedio de sus tres llamadas por necesidad. No se mezcla esta muestra con las 31 necesidades del resultado principal, ni se agrega una nueva afirmación de significación.

| Método   |    P@5 |    R@5 |  Hit@5 | MRR@10 | MAP@10 | nDCG@10 |
| -------- | -----: | -----: | -----: | -----: | -----: | ------: |
| bm25     | 0.1250 | 0.4625 | 0.6250 | 0.4417 | 0.3035 |  0.4698 |
| semantic | 0.0500 | 0.2500 | 0.2500 | 0.2713 | 0.2405 |  0.3625 |
| hybrid   | 0.1750 | 0.5875 | 0.8750 | 0.5208 | 0.3734 |  0.5783 |
| rerank   | 0.3000 | 0.9125 | 1.0000 | 1.0000 | 0.9090 |  0.9616 |

La conclusión principal conserva sus diez familias, Holm-seis p=0.02344 y Holm-36 p=0.14063. La ventaja de híbrida frente a BM25 no quedó establecida; la falta de significación no demuestra igualdad.

### E–F. Contexto largo y respuestas

Se generaron **30 respuestas**: ocho necesidades respondibles y dos negativas, en tres condiciones. El filtro de API proviene del banco (**oracle**), se proporciona por igual a las tres variantes y no es un router automático. BM25 y coseno exacto se recalcularon dentro de la API con 1.5/0.75/RRF60; `api_rerank` reordena sus primeros 30 y conserva 10. `api_all` entrega todos los chunks y versiones de esa API, sin truncar el contexto (25–98 chunks por API). La consulta española y el prompt de generación son idénticos entre condiciones; la recuperación usa el inglés congelado. Una generación por caso/condición.

Faithfulness usa RAGAS, configurado por defecto con gpt-4o-mini, y se promedia sobre las **mismas ocho necesidades respondibles** en las tres condiciones. El soporte de citas usa otro prompt con ese mismo modelo: no es un juez independiente ni precisión humana. La unidad es un par línea citada/índice, con criterio estricto de respaldo; su segmentación no equivale a oraciones o afirmaciones atómicas.

| Condición  | Faithfulness | Pares de cita respaldados / evaluados | Caracteres medios | Latencia de componentes p50/p95 (s) | USD de componentes por caso |
| ---------- | -----------: | ------------------------------------: | ----------------: | ----------------------------------: | --------------------------: |
| api_all    |       0.9236 |                                 14/19 |           130,957 |                           2.25/5.11 |                    0.003928 |
| api_hybrid |       0.9500 |                                 14/18 |            26,102 |                           1.49/3.13 |                    0.000872 |
| api_rerank |       0.9583 |                                 18/23 |            24,372 |                           5.60/9.24 |                    0.003241 |

Los componentes incluyen generación y, solo en `api_rerank`, su llamada previa al reranker. Las latencias se suman **por caso antes de calcular percentiles**. No incluyen preparación, embeddings, recuperación local ni jueces, y no representan latencia de Supabase/Vercel. Los costos son los reportados por el proveedor, con efectos de caché de prompts; el costo total permanece desconocido porque los jueces y otros componentes no tienen importe completo.

El contexto largo consumió más texto y tuvo menor faithfulness estimada, pero evitó el reranking y fue más rápido que los componentes sumados de esa variante. La pequeña diferencia de faithfulness entre híbrida y reranking no demuestra una mejora de respuestas. No se midió corrección contra respuestas de oro; no se declara una alternativa ganadora general.

**Abstención: alerta sobre el juez.** El juez marcó 1/2 negativas como abstención en cada variante. Para la pregunta sobre bloqueo remoto de Device Swap clasificó como no abstención respuestas que dicen que no existe esa operación y dan contexto documentado. Ese 0.50 no es una tasa validada de error del asistente: expone ambigüedad del criterio o desacuerdo del juez y necesita calibración humana. Se conservan las respuestas y las etiquetas automáticas originales, sin retocarlas para mejorar el número.

Los **60 pares de citas** tienen revisión automática; [citation-review.csv](../../../evaluation/followup-2026-12-04/citation-review.csv) ofrece una planilla sin etiquetas humanas ni respuestas sugeridas para la revisión independiente pendiente. Para anotar, copiar la planilla bajo artifacts/ y conservar intacto el original publicado.

### F. Seguimientos conversacionales

Se añadieron tres diálogos controlados: Device Swap 1.1.0→1.0.0, KYC Fill-in 0.5.0→0.4.1 y KYC Tenure 0.3.0→0.2.0. La segunda pregunta, «¿Y en [versión]?», requiere la API y el campo del turno anterior. Se ejecutaron preparación dinámica, embedding, recuperación local, reranking y generación con el historial real del primer turno.

Los tres completaron y las tres consultas preparadas conservaron la versión solicitada. Es una comprobación literal, **no una medición de corrección semántica**. El caso KYC Tenure cita tanto 0.2.0 como 0.3.0; se conserva para revisar el contraste. No se probaron sesión, autenticación, streaming ni la ruta HTTP desplegada. [Protocolo](../../../evaluation/followup-2026-12-04/multiturn-protocol.json), [transcripciones, fuentes y uso](../../../evaluation/followup-2026-12-04/multiturn-records.json). La copia del colector usado se conserva byte por byte; el script activo recibió después una limpieza de lint sin nuevas llamadas.

### G–H. Decisiones y navegación

Esta versión editorial y la navegación vigente están en español. El original conserva el idioma y el estado documental de su publicación.

### Procedencia del colector y ajustes posteriores

Se conserva [el colector exacto de esta corrida](../../../evaluation/followup-2026-12-04/recorded-evaluate_followup.py). Su protocolo inicial no separaba el modelo de faithfulness del de citas y no fijaba el texto del prompt de generación dentro del protocolo. Las 30 respuestas crudas sí conservan las instrucciones efectivas; el verificador comprueba que coincidan. La revisión local posterior no encontró override de RAGAS_EVALUATOR_MODEL, pero **no se guardaron los juicios crudos por afirmación de RAGAS ni se autentica el modelo por respuesta**. La atribución a gpt-4o-mini corresponde a la configuración por defecto, no a una verificación independiente del proveedor. [Registro posterior](../../../evaluation/followup-2026-12-04/collection-environment-review.json).

El script activo ahora crea protocolos versión 2: separa y valida el modelo de faithfulness, registra sus metadatos, y congela el texto y el archivo del prompt de generación antes de las llamadas. Esas mejoras no se atribuyen retrospectivamente al protocolo ni a los resultados existentes.

### Verificación offline

Desde la raíz, con el entorno Python declarado instalado:

```sh
python -m scripts.audit_pooling --verify evaluation/followup-2026-12-04/pooling.json
python -m scripts.evaluate_followup --output evaluation/followup-2026-12-04 --verify
python -m scripts.report_followup --directory evaluation/followup-2026-12-04
```

Estos comandos verifican hashes, selección dev, repeticiones, fuentes, métricas, denominadores y resúmenes; no llaman modelos ni requieren credenciales o cachés de embeddings. Para una nueva colección, usar los scripts `evaluate_followup` y `evaluate_multiturn` con `--collect` y **un directorio nuevo** bajo artifacts/, nunca sobre este paquete. Requiere las credenciales propias y las cachés indicadas por el protocolo. Los artefactos históricos y el test permanecen sin cambios.

## Alcance y limitaciones

Las mediciones son exploratorias de dev, sin resultados finales del test ni validación del asistente desplegado. No se midió corrección frente a respuestas de oro; la revisión humana de los 60 pares de citas sigue pendiente. Los jueces necesitan calibración y los diálogos controlados no prueban autenticación, persistencia, streaming o la ruta HTTP. Costos y latencias son de componentes locales/proveedores, no totales de la aplicación.

Se preservan prompts, identificadores de modelos, respuestas, rankings, uso y hashes para auditar esta corrida. Los nombres de modelos no garantizan que el proveedor mantenga sus pesos o comportamiento; una nueva llamada no promete los mismos resultados.

El tokenizador ASCII y las versiones redundantes son limitaciones conocidas de producción. Separación de identificadores, stemming y selección de versiones tienen experimentos históricos; sus efectos dependen de la combinación, las preguntas y las versiones solicitadas. Se conservan como candidatos hasta validarlos en el nuevo estudio, sin promover resultados históricos a garantía de producción. El filtro histórico redujo contexto sin perder Recall@10 en esa muestra, pero no se volvió a medir generación con esa política.

Las herramientas de revisión se describen en el [catálogo de entrega](../README.md#herramientas-de-revisión).
