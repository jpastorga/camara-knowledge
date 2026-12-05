# Criterio 2: diseño del pipeline RAG y chunking

Versión editorial en español. [Original preservado](../../../evaluation/rag-pipeline-2026-12-03/README.md) · [Índice de entrega](../README.md).
Estado: **Evidencia histórica o auxiliar del 3 de diciembre de 2026**. Las propuestas y pendientes históricos se leen con su fecha;
los resultados actuales están en el estudio prospectivo. Los comandos y rutas
en código se interpretan desde la raíz del repositorio.

## Objetivo

Examinar segmentación, versiones, dimensiones, costo, abstención, orden de candidatos y citas.

## Método y muestra

Ablaciones sobre el corpus de 589 chunks y las consultas históricas. Cada tabla conserva su propia muestra: 16 respondibles para ranking; tres respuestas por tamaño; cuatro negativos para abstención.

## Resultados y evidencia

Evidencia local del 3 de diciembre de 2026. Los experimentos no modificaron la aplicación, el índice de Supabase ni los resultados históricos. El conjunto sigue siendo exploratorio: 20 consultas utilizadas durante el desarrollo, de las que 16 tienen relevantes conocidos. Las cuatro sin respuesta se informan aparte. Se conserva el [protocolo del estudio](protocol.md).

### Estado de los entregables

| Entregable solicitado               | Evidencia disponible                                               | Alcance                                                                                     |
| ----------------------------------- | ------------------------------------------------------------------ | ------------------------------------------------------------------------------------------- |
| Redundancia y antes/después         | Medido para los cuatro métodos                                     | Selección sobre top-10 archivados; no rellena fuentes eliminadas                            |
| Tamaño frente a nDCG y faithfulness | 1500, 3000 y 6000                                                  | Recuperación en 16 consultas; generación híbrida en tres; nuevos juicios de hijos asistidos |
| Latencia y costo por consulta       | p50/p95 y componente facturado del reranking                       | Costos totales de embeddings, infraestructura y jueces no disponibles                       |
| Fuera de alcance y abstención       | Cuatro preguntas × cuatro métodos, más tres controles para el gate | Muestra pequeña, sin test reservado; clasificación automática explícita                     |
| Precisión de citas a mano           | Ocho pares preparados para revisión                                | **Pendiente de revisión humana; no se inventó una precisión manual**                        |
| Ablation de reescritura             | Español original frente a preparación al inglés                    | Mismas consultas y qrels; sin historial conversacional                                      |
| Dimensión 768 frente a 1536         | Comparación adicional realizada                                    | Embeddings emparejados y búsqueda exacta, sin cambiar el índice                             |
| Sensibilidad del reranker           | Tres preguntas × cuatro ejecuciones                                | Original, repetición, reverso y permutación fija; un fallo informado                        |

### 1. Redundancia entre versiones

Se agruparon los resultados por `(api, method, path)` y se contó, para cada operación, cuántas versiones distintas había. La métrica **exceso de versiones** es Σ max(0, versiones_distintas−1). Cuenta versiones adicionales por operación; no equipara todo chunk repetido con duplicación inútil. Overview, request y respuestas diferentes pueden aportar evidencia complementaria.

La política experimental detecta la API y las versiones expresadas en el texto de la consulta, sin utilizar los campos objetivo de las etiquetas. Si se nombran dos versiones, conserva ambas. Si no se nombra versión, retiene la más reciente entre los candidatos disponibles para cada unidad de evidencia. La clave de selección incluye kind y section_path, para no eliminar una respuesta por conservar un request de la misma operación. Ante varias APIs detectadas no se adivina una única API.

Se aplicó como selección posterior sobre los mismos top-10 congelados, sin recuperar candidatos adicionales. Por tanto, puede devolver menos de diez fuentes y no demuestra qué ocurriría al filtrar antes de buscar o al rellenar el contexto desde top-50.

#### Resultados en inglés

La redundancia y el tamaño del contexto se promedian sobre las 20 consultas; nDCG y Recall, sobre las 16 respondibles.

| Método              | Exceso de versiones antes → después | Fuentes medias después | nDCG@10 antes → después | Recall@10 antes → después |
| ------------------- | ----------------------------------: | ---------------------: | ----------------------: | ------------------------: |
| BM25                |                         4,15 → 0,05 |                   2,20 |         0,5797 → 0,7144 |           0,7104 → 0,7104 |
| Semántica           |                         3,75 → 0,25 |                   2,70 |         0,4975 → 0,7662 |           0,8271 → 0,8271 |
| Híbrida             |                         4,20 → 0,20 |                   2,85 |         0,6304 → 0,8929 |           0,8917 → 0,8917 |
| Híbrida + reranking |                         3,40 → 0,10 |                   3,75 |         0,9730 → 0,9783 |           0,9375 → 0,9375 |

Las versiones múltiples restantes incluyen comparaciones solicitadas. No corresponde imponer redundancia cero a una pregunta que compara versiones.

En híbrida, el máximo de versiones de una misma operación fue 4,5 en promedio antes y 1,2 después. El contexto medio se redujo de 23.234,7 a 5.991,9 caracteres. En reranking pasó de 24.150,5 a 8.828,35 caracteres.

La mejora de nDCG proviene de quitar y promover resultados dentro de la lista existente, especialmente versiones incompatibles. **No aumenta Recall@10 ni demuestra por sí sola una mejora de las respuestas generadas.** No se ejecutó generación nuevamente con esta política ni se integró el filtro en la aplicación.

Evidencia: [resumen](../../../evaluation/rag-pipeline-2026-12-03/version-redundancy-summary.csv), [por consulta](../../../evaluation/rag-pipeline-2026-12-03/version-redundancy-per-query.csv), [fuentes seleccionadas y alcance detectado](../../../evaluation/rag-pipeline-2026-12-03/selected-contexts.json), [implementación experimental](../../../evaluation/rag-pipeline-2026-12-03/offline.py).

### 2. Tamaño de los chunks

Se compararon tres límites: 1500, 3000 y 6000 caracteres. Se subdividieron estructuralmente los chunks actuales, conservando su origen, contexto y restricciones. No se cortaron cadenas YAML por un índice de caracteres ni se cambió la resolución de referencias. Es una ablación de subdivisión de las unidades actuales: no es una nueva ingestión que reagrupe desde cero todos los documentos con otro algoritmo.

Los chunks que ya cabían conservaron su texto y etiqueta original. Para los hijos de chunks positivos, un juez gpt-4o-mini evaluó el contenido de cada hijo: **no se copió el grado positivo a todos los hijos**. Los ceros heredaron la política congelada; los nuevos positivos no constituyen juicios humanos independientes. El grado efectivo se limitó al máximo del padre y se conserva el grado bruto del juez. Hubo una reparación de dos IDs omitidos y un grado bruto limitado por esta regla; ambas decisiones quedan trazables.

Las condiciones usan el mismo tokenizador original, k1=1,5, b=0,75, 768 dimensiones, 50 candidatos por índice y RRF k=60. Se mantienen fijas las consultas preparadas al inglés. Los embeddings se reutilizan por contenido cuando están disponibles; los nuevos se congelan en el caché de este estudio. La búsqueda semántica es exacta en memoria, evitando confundir tamaño con pérdidas de ANN.

#### Tabla solicitada

nDCG@10 usa 16 consultas. Faithfulness corresponde a tres respuestas de la búsqueda híbrida: s02, s03 y s07, muestra fijada antes de generarlas. Generador gpt-6-luna; evaluador RAGAS 0.4.4 con gpt-4o-mini, máximo de salida de 4096 tokens. Una generación por caso y tamaño.

| Límite de caracteres | Chunks | BM25 nDCG@10 | Semántica nDCG@10 | Híbrida nDCG@10 | Híbrida faithfulness |
| -------------------- | -----: | -----------: | ----------------: | --------------: | -------------------: |
| 1500                 |   1163 |       0,5653 |            0,5122 |          0,5767 |               0,9333 |
| 3000                 |    763 |       0,6756 |            0,4779 |          0,6309 |               0,9333 |
| 6000                 |    589 |       0,5797 |            0,4975 |          0,6304 |               1,0000 |

3000 mejora a BM25 independiente, pero su diferencia en híbrida frente a 6000 es de solo 0,000521. En la muestra de generación, 6000 conserva el mayor faithfulness. Por eso resulta razonable **conservar 6000 como límite candidato del pipeline híbrido actual**, sin afirmar que sea óptimo para todos los métodos. 1500 produjo más fragmentación y menor nDCG híbrido.

La conclusión está limitada por el tamaño de la muestra de generación, el uso de juicios asistidos para hijos y la variación del LLM. Cambiar la granularidad cambia las unidades juzgadas y el ideal de nDCG; los datos no constituyen un experimento con anotación independiente. Faithfulness mide respaldo, no cobertura completa ni precisión de cada cita individual.

No se ejecutó reranking para cada tamaño: se aisló chunking y recuperación en tres métodos deterministas. El reranking histórico no se presenta como si hubiera sido medido con 1500 o 3000.

Una primera evaluación con el límite por defecto de 1024 tokens del juez quedó incompleta. Las nueve evaluaciones usadas en la tabla se ejecutaron con 4096; el resultado inicial disponible se conserva separado y no se mezcla en el promedio.

Evidencia: [resumen y seis métricas](../../../evaluation/rag-pipeline-2026-12-03/chunk-size-summary.csv), [métricas por consulta](../../../evaluation/rag-pipeline-2026-12-03/chunk-size-per-query.csv), [respuestas, fuentes y faithfulness](../../../evaluation/rag-pipeline-2026-12-03/chunk-generations.json), [etiquetas de hijos y procedencia](../../../evaluation/rag-pipeline-2026-12-03/chunk-child-judgments.json), [corpus de cada condición](../../../evaluation/rag-pipeline-2026-12-03/chunk-corpora.json), [script](../../../evaluation/rag-pipeline-2026-12-03/chunk_sizes.py).

### 3. Latencia, volumen y costo del reranking

Datos de las 20 consultas preparadas al inglés de la evaluación histórica. p95 usa interpolación lineal sobre esas 20 observaciones; no son 20 repeticiones de una misma consulta. Los tiempos provienen del runner Python secuencial: incluyen las etapas de recuperación y excluyen preparación al inglés, generación y jueces. **No representan la latencia de la aplicación web, que puede ejecutar BM25 y búsqueda semántica en paralelo.**

| Método              | p50 de recuperación | p95 de recuperación | Costo medio informado del reranker por consulta |
| ------------------- | ------------------: | ------------------: | ----------------------------------------------: |
| BM25                |             0,652 s |             1,038 s |       USD 0 de reranking; no utiliza ese modelo |
| Semántica           |             1,162 s |             2,217 s |       USD 0 de reranking; no utiliza ese modelo |
| Híbrida             |             1,843 s |             2,818 s |       USD 0 de reranking; no utiliza ese modelo |
| Híbrida + reranking |             8,314 s |             9,513 s |                                    USD 0,002711 |

Los ceros anteriores describen exclusivamente el componente de reranking; **no son costos totales del método**. El costo medio de preparación al inglés fue USD 0,00006777, compartido por todas las alternativas que la usan. El consumo monetario histórico de embeddings, base de datos, hosting y jueces no está registrado; permanece desconocido, no cero. El archivo por consulta conserva el costo informado y distingue explícitamente el total desconocido.

El reranker procesó en promedio **18.735 tokens de entrada**, con p95 de **28.123** y máximo observado de **29.174**. Su etapa aislada tuvo p50 de **6,269 s**. El escenario de 45.000 tokens es una aproximación de máximo por caracteres; no representa el consumo observado de cada consulta. Los tokens informados por el proveedor incluyen el formato completo de entrada.

El costo informado corresponde a gpt-6-luna y a la facturación/caché observada, no a un precio universal ni garantizado para futuras ejecuciones. La decisión de conservarlo como alternativa tiene un intercambio medido: nDCG@10 histórico de 0,9730 frente a 0,6304 de híbrida, a cambio de mayor latencia y ese costo adicional. No se afirma que sea más barato o mejor que un cross-encoder que no se comparó.

Evidencia: [p50/p95 y costos](../../../evaluation/rag-pipeline-2026-12-03/latency-cost-summary.csv), [cada consulta](../../../evaluation/rag-pipeline-2026-12-03/latency-cost-per-query.csv). Los rankings históricos contienen el uso del proveedor y permiten auditar estos cálculos.

### 4. Dimensión 768 frente a 1536

La aplicación solicita `dimensions: 768` al proveedor y normaliza el vector. No corta arbitrariamente un vector de 1536 recibido por la aplicación. La reducción está soportada por el modelo; su justificación es reducir almacenamiento y cómputo vectorial, sin suponer calidad idéntica.

Se añadió una comparación controlada: generar embeddings de 1536 para las mismas 589 entradas y 20 consultas, y comparar el vector completo con sus primeras 768 coordenadas. En ambos casos se normalizó L2 y se realizó búsqueda exacta. Así se mantiene idéntica la entrada y se evita la variación de generar cada dimensión en momentos distintos. El proveedor documenta la reducción y la normalización tras el recorte manual. La configuración productiva continúa utilizando el parámetro dimensions.

| Dimensiones | Semántica nDCG@10 | Híbrida nDCG@10 | Bytes de coordenadas del corpus, float32 |
| ----------- | ----------------: | --------------: | ---------------------------------------: |
| 768         |            0,4975 |          0,6304 |                                1.809.408 |
| 1536        |            0,4726 |          0,6099 |                                3.618.816 |

En este conjunto 1536 no mejoró nDCG y duplica las coordenadas almacenadas. Esto respalda conservar 768 como elección exploratoria; no demuestra superioridad universal. Las otras métricas no son idénticas: en híbrida, por ejemplo, Recall@5 sube de 0,6792 a 0,7104 con 1536, aunque nDCG baja. La elección depende de la métrica prioritaria.

Los bytes anteriores excluyen metadatos y estructura del índice. Reducir dimensiones no implica reducir los tokens de entrada facturados por la API. El estudio usó su propio caché con la dimensión incluida en el payload; no reutilizó un vector de otra dimensión bajo una clave ambigua ni modificó el esquema pgvector.

Evidencia: [métricas por dimensión](../../../evaluation/rag-pipeline-2026-12-03/dimension-summary.csv), [protocolo emparejado](../../../evaluation/rag-pipeline-2026-12-03/dimension-protocol.json), [por consulta](../../../evaluation/rag-pipeline-2026-12-03/dimension-per-query.csv), [script](../../../evaluation/rag-pipeline-2026-12-03/dimensions.py).

### 5. Abstención y preguntas fuera de alcance

Se usaron los cuatro casos sin respuesta del conjunto congelado:

| ID  | Información solicitada que falta en el corpus            |
| --- | -------------------------------------------------------- |
| s17 | Tarifas comerciales                                      |
| s18 | Eventos reales de cambio de SIM de un abonado            |
| s19 | Ubicación actual de un teléfono                          |
| s20 | Quality on Demand, API ausente de las ocho seleccionadas |

No son consultas nuevas reservadas. Son cuatro casos conocidos y relativamente claros; no prueban robustez frente a todos los tipos de ausencia de evidencia.

#### Generación actual con fuentes recuperadas

Se completaron las respuestas de s17–s19 para cada método y se conservaron las de s20 ya archivadas. La clasificación de abstención la realizó gpt-4o-mini: debe existir una declaración clara de falta de información y no una respuesta solicitada inventada. Se guardan íntegros respuestas, fuentes y razones; no se atribuye revisión humana.

| Método              | Abstenciones correctas | Tasa observada |
| ------------------- | ---------------------: | -------------: |
| BM25                |                    4/4 |           100% |
| Semántica           |                    4/4 |           100% |
| Híbrida             |                    4/4 |           100% |
| Híbrida + reranking |                    4/4 |           100% |

Este resultado muestra que las instrucciones de generación funcionaron en la muestra. No resuelve la objeción de diseño: la aplicación sigue pudiendo enviar chunks irrelevantes al generador y delegarle la abstención.

#### Gate de evidencia experimental

Se ensayó un juez previo que clasifica la evidencia como suficiente, parcial o ausente y puede devolver una lista vacía de fuentes. No se utilizó como umbral el score 1/(rank+1) del reranker ni RRF: esos números codifican posiciones, no probabilidad de relevancia.

El gate recibió las fuentes numeradas explícitamente. Un sondeo inicial sin ese campo produjo un índice fuera de rango; se conserva como diagnóstico y no se mezcla con la condición numerada. La condición numerada tiene validación de esquema y abstención conservadora ante errores.

Además de los cuatro negativos se incluyeron s02, s03 y s07 como controles respondibles. Con las mismas clasificaciones se compararon dos políticas. La política estricta es un análisis de sensibilidad exploratorio, no un umbral validado en un conjunto independiente.

| Método              | Aceptar evidencia parcial: abstención correcta en negativos | Exigir evidencia suficiente: abstención correcta en negativos | Rechazos en 3 controles respondibles con política estricta |
| ------------------- | ----------------------------------------------------------: | ------------------------------------------------------------: | ---------------------------------------------------------: |
| BM25                |                                                         3/4 |                                                           4/4 |                                                        0/3 |
| Semántica           |                                                         3/4 |                                                           4/4 |                                                        2/3 |
| Híbrida             |                                                         2/4 |                                                           4/4 |                                                        0/3 |
| Híbrida + reranking |                                                         2/4 |                                                           4/4 |                                                        0/3 |

El gate permisivo confundió explicaciones o ejemplos de una API con evidencia parcial para datos personales reales y ubicación en vivo. Exigir suficiencia elimina esas falsas admisiones en esta muestra, pero rechaza controles respondibles de semántica. Además, el gate aceptó como suficiente s07/BM25 pese a que ese top-10 no tiene relevantes conocidos: acertar los cuatro negativos no garantiza reconocer bien el soporte técnico.

Evidencia: [respuestas y clasificación de abstención](../../../evaluation/rag-pipeline-2026-12-03/out-of-scope-generations.json), [resumen](../../../evaluation/rag-pipeline-2026-12-03/out-of-scope-summary.csv), [gate y razones](../../../evaluation/rag-pipeline-2026-12-03/evidence-gate.json), [comparación de políticas](../../../evaluation/rag-pipeline-2026-12-03/evidence-gate-policy-comparison.csv).

### 6. Contexto, orden y lost in the middle

El código limita el historial a seis mensajes y 12.000 caracteres, pero **no tiene un límite explícito de tokens de las fuentes**. El orden de entrada sigue el ranking, poniendo primero los chunks mejor posicionados. Eso es razonable, aunque no prueba inmunidad al efecto de posición.

La muestra de tamaños confirma que el volumen varía: los prompts completos de generación con límite 6000 tuvieron 3659, 4955 y 11.042 tokens de entrada para s02, s03 y s07. Son tokens informados por el proveedor, incluidos instrucciones, consulta y contexto, no una estimación por caracteres ni un máximo de todo el conjunto.

Liu et al. muestran que la posición de información relevante puede afectar el rendimiento en contextos largos. Eso justifica controlar tamaño y orden; no permite atribuir automáticamente cualquier error de este sistema a lost in the middle.

### 7. Citas: formato frente a respaldo

CitationFilter valida que los índices estén en rango; esa garantía no implica entailment de las afirmaciones. RAGAS/DeepEval faithfulness tampoco verifica automáticamente que la fuente concreta citada sea la que respalda cada afirmación: normalmente juzga frente al conjunto del contexto.

Se preparó una muestra fija de ocho pares grupo de afirmaciones–fuente, extraídos de s02/híbrida, s03/reranking y s07/semántica. El [documento legible](citation-review.md) y el [CSV para revisión](../../../evaluation/rag-pipeline-2026-12-03/citation-human-review.csv) contienen la afirmación, la cita y el texto completo de su fuente.

Un juez automático clasificó seis pares como respaldados y dos como parciales (0,75 bajo una regla estricta de respaldo completo del grupo por una sola fuente). **No se presenta ese valor como precisión manual ni como estimación definitiva de citation precision.** Hay grupos que comparan versiones y citan dos fuentes: comprobar cada fuente aislada puede penalizar un respaldo conjunto válido, y el juez puede equivocarse al atribuir información entre versiones. La revisión debe distinguir respaldo parcial individual, respaldo conjunto y afirmaciones atómicas.

La precisión manual sigue siendo **null: cero pares revisados por una persona**. Se solicitó al usuario revisar los ocho pares. Una vez recibidos los juicios, se informará numerador, denominador, definición de unidad y alcance de la muestra. No se sustituirá esa revisión por una confirmación inventada ni por el resultado automático.

Evidencia: [muestra y juicio automático separado](../../../evaluation/rag-pipeline-2026-12-03/citation-sample.json), [resumen con estado manual](../../../evaluation/rag-pipeline-2026-12-03/citation-summary.json).

### 8. Sensibilidad al orden del reranker

Se reconstruyeron los mismos 30 candidatos de híbrida para s02, s03 y s07. Se ejecutó gpt-6-luna con el mismo prompt productivo, cuatro condiciones por pregunta: original, repetición del original, reverso y permutación con semilla 42. Los índices devueltos se mapearon a IDs antes de comparar, de modo que cambiar la posición de entrada no cambie artificialmente la identidad del resultado.

| Consulta | Coincidencia de top-10 al repetir el orden original | Al invertir candidatos | Al permutar candidatos |
| -------- | --------------------------------------------------: | ---------------------: | ---------------------: |
| s02      |                                                100% |                    90% |                    90% |
| s03      |                                                 90% |                   100% |                    80% |
| s07      |                                                 80% |      Salida incompleta |                    70% |

Los casos completados mantuvieron nDCG@10: 1,0 en s02 y s03; 0,8262 en s07. El ranking de chunks sí cambió, incluyendo cambios al repetir exactamente la misma entrada. Por eso la prueba muestra sensibilidad y variabilidad, pero no aísla causalmente el sesgo de posición. Harían falta más repeticiones por orden para distinguir ambos efectos con precisión.

Una de las doce ejecuciones quedó incompleta al agotar el límite de 1500 tokens de salida. Se conserva el fallo, el costo y la ausencia de ranking; no se reemplaza por el híbrido ni se lo cuenta como un reranking exitoso.

Evidencia: [cada ejecución, entradas y uso](../../../evaluation/rag-pipeline-2026-12-03/position-sensitivity.json), [overlap, Jaccard, Kendall y nDCG](../../../evaluation/rag-pipeline-2026-12-03/position-sensitivity-summary.csv).

### 9. Ablation de preparación de la consulta

Se reutilizó la comparación congelada entre la consulta original en español y su preparación al inglés con el mismo prompt que utiliza el sistema. Corpus, parámetros, etiquetas y consultas son los mismos. La condición inglesa se generó una vez y se congeló; no hay historial conversacional. Este ablation evalúa la preparación al inglés, no todas las formas posibles de reescritura ni su uso con referencias a turnos anteriores.

| Método              | nDCG@10 original español | nDCG@10 preparado inglés | Diferencia |
| ------------------- | -----------------------: | -----------------------: | ---------: |
| BM25                |                   0,5679 |                   0,5797 |    +0,0118 |
| Semántica           |                   0,4563 |                   0,4975 |    +0,0412 |
| Híbrida             |                   0,6205 |                   0,6304 |    +0,0098 |
| Híbrida + reranking |                   0,9494 |                   0,9730 |    +0,0235 |

La preparación mejora nDCG en esta muestra, pero no todas las métricas: Recall@10 de BM25 baja de 0,7188 a 0,7104. La diferencia de reranking mezcla el cambio de consulta con variabilidad de nuevas llamadas al modelo; no se atribuye toda a la reescritura.

Evidencia: [las seis métricas y Recall@10](../../../evaluation/rag-pipeline-2026-12-03/rewrite-ablation.csv), [traducciones congeladas con costo y tiempo](../../../evaluation/selected-2026-11-29-en/translations.json).

### Reproducción

Desde la raíz, con los archivos privados existentes:

```bash
.venv/bin/python evaluation/rag-pipeline-2026-12-03/offline.py
.venv/bin/python evaluation/rag-pipeline-2026-12-03/chunk_sizes.py
.venv/bin/python evaluation/rag-pipeline-2026-12-03/dimensions.py
.venv/bin/python evaluation/rag-pipeline-2026-12-03/experiments.py
.venv/bin/python -m unittest discover -s tests_python
```

Los scripts reutilizan respuestas congeladas. Las métricas de faithfulness se leen de sus archivos; reproducir el análisis no llama nuevamente al juez. El flag `--collect` permite recolectar entradas faltantes y requiere credenciales; no se debe borrar ni reemplazar el caché para simular una repetición independiente. Los archivos originales permanecen intactos. La revisión humana debe registrarse aparte y conservar su procedencia.

### Referencias

- OpenAI, [Vector embeddings](https://developers.openai.com/api/docs/guides/embeddings), reducción de dimensiones y normalización.
- Liu, N. F., Lin, K., Hewitt, J., Paranjape, A., Bevilacqua, M., Petroni, F., y Liang, P. (2024), [Lost in the Middle: How Language Models Use Long Contexts](https://aclanthology.org/2024.tacl-1.9/), TACL. Prepublicación de 2023.
- Sun et al., [Is ChatGPT Good at Search? Investigating Large Language Models as Re-Ranking Agents](https://arxiv.org/abs/2304.09542), contexto sobre rerankers por listas; los resultados de este informe provienen de las ejecuciones locales, no se trasladan desde ese benchmark.

## Alcance y limitaciones

Las muestras son pequeñas y reutilizadas para desarrollo; los juicios de los nuevos subchunks son asistidos. Las métricas automáticas no sustituyen corrección humana de respuestas, calibración de jueces ni revisión de citas. El costo monetario total no está registrado. Las variantes de selección de versiones, gate y presupuesto de tokens no se presentan como cambios desplegados.

No corresponde integrar automáticamente este gate como solución validada. Una mejora de diseño debe reconocer también la capacidad del corpus (especificaciones, sin datos de abonados ni ejecución de APIs), y comprobar el equilibrio entre falsas admisiones y abstenciones con preguntas nuevas.

La mejora concreta propuesta es seleccionar primero API/versiones, conservar evidencia complementaria, ordenar por relevancia y aplicar un presupuesto de tokens del contexto, dejando margen para instrucciones, historial y salida. Se deben omitir unidades completas de menor prioridad, sin cortar YAML ni eliminar la mitad de una comparación de versiones. El límite numérico debe evaluarse; este estudio no presenta un presupuesto de tokens integrado que todavía no existe.

El informe permite responder con evidencia a las decisiones de diseño. No equivale a haber integrado selección de versiones, presupuesto de tokens o un gate robusto en la aplicación. La precisión manual de citas es el entregable pendiente que requiere una revisión real.

Las herramientas de revisión se describen en el [catálogo de entrega](../README.md#herramientas-de-revisión).
