# Estudio de recuperación de CAMARA Knowledge

En **32 consultas respondibles de desarrollo**, la búsqueda híbrida con
reranking LLM y fallback híbrido obtuvo **nDCG@10 de 0,9101**, frente a **0,6104**
de la búsqueda híbrida y **0,8304** del Cross-Encoder, con el pool de juicios ampliado. El test congelado de
**72 consultas sigue pendiente de anotación**.

[Inicio](../README.md) · [Evidencia y antecedentes](../evaluation/README.md) · [Verificación offline](../REVIEWING.md)

## Problema y arquitectura

Las APIs CAMARA comparten vocabulario y estructuras, pero cambian entre versiones.
Una coincidencia temática puede recuperar un contrato incorrecto o dejar fuera una
restricción necesaria. El proyecto busca reunir evidencia de la API, versión y
operación pedidas y responder con citas verificables.

La ingesta Python descarga especificaciones desde commits fijados, expande
referencias OpenAPI y construye chunks con sus restricciones y metadatos.
PostgreSQL conserva documentos, texto, postings BM25 y vectores pgvector.
Next.js gestiona el chat y el laboratorio; Supabase aporta autenticación,
membresía y persistencia. RAGAS/DeepEval y Cross-Encoder son servicios Python
separados del proceso web.

```mermaid
flowchart LR
    A[OpenAPI en commits fijados] --> B[Ingesta y chunking Python]
    B --> C[PostgreSQL y pgvector]
    Q[Pregunta e historial] --> P[Preparación de consulta]
    P --> R[BM25, coseno o híbrida RRF]
    C --> R
    R --> K[Reranking opcional: LLM o Cross-Encoder]
    K --> G[Generación con fuentes y citas]
    G --> U[Respuesta en el chat]
```

El chat prepara una consulta inglesa preservando identificadores y versiones,
recupera evidencia y genera la respuesta en el idioma original. Los índices de
cita se validan antes de mostrar y guardar el texto. Ante un fallo de preparación
se usa la pregunta original; ante un fallo de reranking se conserva la lista
híbrida y se muestra una advertencia. Los juicios de relevancia no entran en este
flujo: se usan únicamente para la evaluación. La
[configuración](guias/configuracion.md) detalla variables, permisos y prompts;
la reproducción offline reutiliza rankings congelados en lugar de repetir llamadas.

## Objetivo y método

Comparé cinco métodos de recuperación para localizar evidencia en especificaciones
OpenAPI: BM25, búsqueda semántica, fusión híbrida mediante RRF y búsqueda híbrida
con reranking LLM o Cross-Encoder. El corpus contiene **ocho APIs, 41 combinaciones estables
API–versión y 589 chunks estructurales**. Cada chunk conserva API, versión,
operación, sección y procedencia en un commit de la especificación.

La comparación de desarrollo usa BM25 con `k1=1,5`, `b=0,75` y RRF con constante 60. La búsqueda semántica calcula coseno exacto local sobre vectores normalizados
L2 de 768 dimensiones de `text-embedding-3-small`. El reranker reordena los
primeros 30 candidatos híbridos y conserva diez; recibe la pregunta y los
candidatos, sin referencias propuestas ni etiquetas de relevancia. La recuperación
usa consultas inglesas congeladas y no aplica filtros automáticos de API o versión.

El banco contiene 120 necesidades de información con textos españoles e ingleses
emparejados: 40 para desarrollo y 80 propuestas para test. Desarrollo reúne
32 necesidades respondibles y ocho negativas. Las respondibles se agrupan en diez
familias; las negativas quedan fuera de las medias de ranking. El test quedó en
72 necesidades tras excluir, antes de recoger rankings, ocho propuestas cuya
evidencia no estaba presente en los chunks indexados.

### Anotación

El pool inicial de desarrollo cubre **1.733 pares pregunta–chunk y 69 positivos**.
La ampliación vigente añade siete juicios: seis grados 0 y un grado 1, para un
total de **1.740 pares juzgados y 70 positivos conocidos**.
La escala distingue irrelevante (0), evidencia parcial (1) y evidencia directa
para al menos un componente solicitado (2). Los pares desconocidos no se
convierten en ceros. AP divide por todos los relevantes conocidos; MAP promedia
AP entre consultas y nDCG usa ganancia `2^grado−1`.

La doble anotación cubre 377 pares de ocho necesidades, con kappa ponderado
1,00 y acuerdo exacto 100%: 359 pares de grado 0, ocho de grado 1 y diez de grado 2.
El kappa vale exactamente 1 porque no hubo desacuerdos; no es un efecto del
redondeo. El predominio de irrelevantes (95,2%) no explica por sí solo ese valor,
pues kappa ajusta por el acuerdo esperado por azar. El
[registro de acuerdo](../evaluation/prospective-study-2026-12-04/dev/agreement.json)
indica además que todos los campos compartidos, salvo el identificador del
anotador, coinciden. Esa coincidencia requiere revisar el procedimiento y la
exportación originales antes de atribuirle una causa; el acuerdo observado no
demuestra independencia.
La declaración de dos anotadores humanos independientes y la corrección de sus
identificadores están en la [confirmación de independencia](../evaluation/prospective-study-2026-12-04/annotation-independence-confirmation.json)
y el [estado de anotación](../evaluation/prospective-study-2026-12-04/dev/current-annotation-status.json).
La [traza de autoría](../evaluation/prospective-study-2026-12-04/authorship-trace-verification.json)
registra las correcciones y redacciones de metadatos.

## Resultado principal: 32 consultas con fallback

La tabla compara los cinco métodos sobre las mismas **32 consultas respondibles**
y el mismo pool ampliado. En la consulta donde falló el reranker LLM, el sistema
conserva el ranking híbrido; el fallo representa 1/32 (3,125%). Cross-Encoder
completó las 40 inferencias de desarrollo sin fallos; las ocho consultas negativas
quedan fuera de las medias de ranking.

| Método                               |    P@5 |    R@5 |  Hit@5 | MRR@10 | MAP@10 | nDCG@10 |
| ------------------------------------ | -----: | -----: | -----: | -----: | -----: | ------: |
| BM25                                 | 0,2188 | 0,6234 | 0,8125 | 0,5672 | 0,4339 |  0,5386 |
| Semántica                            | 0,1562 | 0,4948 | 0,6250 | 0,3974 | 0,3429 |  0,4383 |
| Híbrida                              | 0,2313 | 0,6547 | 0,8750 | 0,6495 | 0,5018 |  0,6104 |
| Híbrida + reranking LLM con fallback | 0,3750 | 0,9141 | 1,0000 | 0,9844 | 0,8922 |  0,9101 |
| Híbrida + Cross-Encoder              | 0,3000 | 0,7672 | 0,9375 | 0,8782 | 0,7452 |  0,8304 |

La diferencia de nDCG@10 de LLM frente a híbrida es **+0,2997**. Cross-Encoder
supera a híbrida por **+0,2200** y queda por debajo de LLM por **0,0797**.
Los deltas se calculan antes del redondeo. Es una comparación descriptiva de
desarrollo; **los intervalos y contrastes de este análisis ampliado están pendientes**.

El [resumen vigente](../evaluation/cross-encoder-judged/summary.json) y las
[métricas por consulta](../evaluation/cross-encoder-judged/per-query.csv)
recalculan los cinco métodos con los mismos juicios. Completé los
[siete juicios adicionales](../evaluation/cross-encoder-judged/judgments.csv)
en una revisión paso a paso de fragmentos con la rúbrica, sin rankings ni
puntuaciones por par. Consulté GitHub en cuatro pares. Es una revisión de una
persona, sin doble anotación independiente ni un
nuevo cálculo de kappa. El [registro del proceso](../evaluation/cross-encoder-judged/annotation-process.json)
conserva esa procedencia; las fechas registran la recepción de cada juicio.

### Resultado anterior con el pool inicial

Antes de ampliar los juicios, la comparación con fallback sobre 32 consultas dio
nDCG@10 de **0,9117 para LLM** frente a **0,6104 para híbrida** (+0,3013).
El nuevo positivo parcial modifica los denominadores y el ideal de algunas
métricas; por eso recalculé todos los métodos. Los rankings y juicios originales
se conservan intactos. Para
`aligned-v2-location-verification-point_fact-01`, el fallback reutiliza el ranking
híbrido original registrado en [los fallos](../evaluation/prospective-study-2026-12-04/dev/excluded-runs.csv).
No se repitieron llamadas al LLM ni se cambió la selección de parámetros.

### Análisis secundario: 31 rerankings exitosos

Este análisis conserva el pool inicial de 1.733 pares.
La comparación inicial excluyó de los cuatro métodos la consulta fallida.
Esa selección condiciona el resultado al éxito del reranker y amplía la ventaja
observada respecto de la comparación con fallback.

| Método                  | nDCG@10 en 31 consultas |
| ----------------------- | ----------------------: |
| BM25                    |                  0,5483 |
| Semántica               |                  0,4493 |
| Híbrida                 |                  0,6034 |
| Híbrida + reranking LLM |                  0,9145 |

Solo para este subconjunto, la diferencia reranking–híbrida es +0,3110,
IC95% individual [0,2055; 0,3701], p ajustada por Holm entre seis pares=0,02344
y entre 36 comparaciones=0,14063. Híbrida–BM25: +0,0551,
IC95% [−0,0502; 0,2327], p Holm-seis=0,60547.

Los [intervalos](../evaluation/prospective-study-2026-12-04/dev/means-confidence-intervals.csv)
usan 20.000 remuestreos de familias y medias ponderadas por consulta. Los
[contrastes pareados](../evaluation/prospective-study-2026-12-04/dev/paired-comparisons.csv)
usan cambios de signo exactos por familia. Las seis métricas completas de este
subconjunto permanecen en los [resultados originales](../evaluation/prospective-study-2026-12-04/dev/results.json).
Estos intervalos y contrastes no se trasladan a la comparación principal de 32 consultas.

## Calibración y test pendiente

La [grilla de desarrollo](../evaluation/prospective-study-2026-12-04/dev/parameter-grid.csv)
comparó 12 configuraciones BM25 y 36 híbridas sobre las 32 consultas respondibles
con el pool inicial. La selección se conserva como registro de esa calibración;
no se reajustaron parámetros con los siete juicios posteriores ni se modificó el test.

| Sistema | Configuración elegida | nDCG@10 dev | Baseline en las mismas 32 |
| ------- | --------------------- | ----------: | ------------------------: |
| BM25    | k1=0,9; b=0,5         |      0,5503 |                    0,5386 |
| Híbrida | k1=0,9; b=0,3; RRF60  |      0,6325 |                    0,6104 |

Cada sistema eligió su configuración por separado. El reranking del resultado
principal usó candidatos baseline; el test usa los candidatos de la híbrida
seleccionada. La aplicación mantiene el baseline BM25 1,5/0,75 y RRF60 mientras
los candidatos elegidos en desarrollo esperan validación en test. Para BM25
aislado se seleccionó 0,9/0,5; para el componente léxico de la híbrida, 0,9/0,3.
Las mejoras de la tabla se observaron en las mismas consultas usadas para elegir
los parámetros. Mantener el baseline conserva la configuración desplegada, pero
no demuestra que sea mejor que las alternativas seleccionadas.

El test contiene **56 propuestas respondibles y 16 negativas**. Las 72 corridas
de reranking completaron, pero los 3.201 pares de anotación A y los 782 pares de B
siguen sin graduar. B cubre 16 necesidades, dos por API.
Las [consultas](../evaluation/prospective-study-2026-12-04/test/test-queries.json),
la [configuración elegida](../evaluation/prospective-study-2026-12-04/test/selected-config.json)
y el [manifiesto de congelamiento](../evaluation/prospective-study-2026-12-04/test/freeze-manifest.json)
permiten verificar lo reservado antes de la anotación.

## Experimentos complementarios

Las repeticiones, las generaciones y los diálogos usan muestras propias de
desarrollo y no se agregan a las 32 consultas del resultado principal. La
ampliación con Cross-Encoder reutiliza esas 32 consultas y sus candidatos. Los protocolos, salidas y resúmenes se
consultan en el [índice de evidencia](../evaluation/README.md#experimentos-complementarios).

### Cobertura del pool y repeticiones

La auditoría reconstruyó los 1.733 pares de las 40 necesidades de desarrollo.
El reranker encontró nueve positivos exclusivos entre los top10 de los cuatro
métodos, pero todos estaban cubiertos por otras fuentes del pool. Sus cinco
aportes exclusivos al pool completo fueron juzgados irrelevantes.
[Auditoría del pool](../evaluation/followup-2026-12-04/pooling.json).

En ocho necesidades de siete familias repetí tres veces el mismo top30, con el
mismo prompt y modelo `gpt-6-luna`, sin semilla: completaron las 24 llamadas.
El nDCG medio del reranking fue 0,9616 y el de la híbrida 0,5783 en esa muestra.
Los rankings variaron incluso en casos con nDCG constante; el overlap top10 medio
por necesidad fue de 0,667 a 1,000.
[Resumen de repeticiones](../evaluation/followup-2026-12-04/rerank-summary.json).

### Contexto largo y generación

Generé 30 respuestas para diez casos —ocho respondibles y dos negativos— en tres
condiciones. Todas recibieron el mismo filtro de API tomado del banco (oracle).
`api_all` incluyó todos los chunks de esa API; las otras condiciones recuperaron
contexto con híbrida o híbrida más reranking. Hubo una generación por caso y condición.

| Condición  | Faithfulness automática, 8 respondibles | Pares de cita respaldados/evaluados | Caracteres medios de contexto | Latencia de componentes p50/p95 (s) | USD de componentes por caso |
| ---------- | --------------------------------------: | ----------------------------------: | ----------------------------: | ----------------------------------: | --------------------------: |
| api_all    |                                  0,9236 |                               14/19 |                       130.957 |                           2,25/5,11 |                    0,003928 |
| api_hybrid |                                  0,9500 |                               14/18 |                        26.102 |                           1,49/3,13 |                    0,000872 |
| api_rerank |                                  0,9583 |                               18/23 |                        24.372 |                           5,60/9,24 |                    0,003241 |

Los tiempos y costos incluyen generación y, en `api_rerank`, su reranking previo;
excluyen preparación, embeddings, recuperación local y jueces. Los percentiles
suman primero los componentes de cada caso. Faithfulness se calculó con RAGAS;
el soporte de citas empleó otro prompt con el mismo modelo por defecto,
`gpt-4o-mini`. Son evaluaciones automáticas, sin precisión humana de citas disponible.
El [registro del entorno](../evaluation/followup-2026-12-04/collection-environment-review.json)
distingue esa configuración de una autenticación del modelo por respuesta;
no se guardaron los juicios crudos por afirmación de RAGAS.

El contexto largo consumió más texto y fue más rápido que la variante con
reranking. La diferencia de faithfulness entre híbrida y reranking no establece
una mejora de respuestas. El juez marcó abstención en 1/2 negativas por condición,
pero clasificó como no abstención algunas respuestas que explicaban la ausencia
de una operación: ese valor necesita calibración humana.
[Resultados completos](../evaluation/followup-2026-12-04/summary.json) y
[planilla de revisión humana pendiente de 60 pares de citas](../evaluation/followup-2026-12-04/citation-review.csv).

### Conversaciones controladas

Tres diálogos probaron cambios de versión en Device Swap, KYC Fill-in y KYC Tenure.
Los tres completaron y las consultas preparadas conservaron la versión solicitada.
Esta comprobación literal no mide corrección semántica ni valida la aplicación
desplegada. Las [transcripciones](../evaluation/followup-2026-12-04/multiturn-records.json)
conservan el caso KYC Tenure que cita dos versiones para revisar el contraste.

### Cross-Encoder en el banco de desarrollo

Evalué también `BAAI/bge-reranker-v2-m3`, revisión
`953dc6f6f85a1b2dbfca4c34a2796e7dde08d41e`, sobre las mismas consultas inglesas
y los mismos 30 candidatos híbridos baseline del estudio. La corrida usó una
NVIDIA GeForce RTX 5080, CUDA, float32, límite de 8192 tokens y batch 2.
Completaron **40/40 inferencias**, sin fallos ni truncamientos. El
[protocolo](../evaluation/cross-encoder-dev/protocol.json) registra configuración,
hardware, versiones y hashes antes de la colección; los
[rankings](../evaluation/cross-encoder-dev/records.json) conservan los logits.

Los siete pares inicialmente sin juicio ya fueron revisados y la comparación
completa de las 32 respondibles está en el resultado principal. La
[comparación provisional de 28 consultas](../evaluation/cross-encoder-dev/summary.json)
se conserva como antecedente de cobertura incompleta; no es la afirmación vigente.

La suma de las 40 inferencias fue **42,66 segundos**, con p50 **0,96 s** y p95
**1,69 s**; la carga del modelo tardó **4,20 s** y se registra aparte. Son tiempos
del componente local en GPU, sin recuperación, red, generación ni ruta HTTP;
no representan latencia desplegada. La ampliación de juicios reutiliza estos
rankings y tiempos sin ejecutar de nuevo el modelo.

El [paquete original en blanco](../evaluation/cross-encoder-dev/annotation-packet/README.md)
y los juicios completados se conservan por separado. El pool ampliado completa
los top10 de los cinco métodos; otros documentos del corpus siguen sin juzgar.

## Cinco errores y casos límite

Estos cinco casos proceden del diagnóstico histórico de 20 necesidades —16
respondibles y cuatro negativas— y sus variantes. Sus métricas no se mezclan
con el resultado vigente de 32 consultas. El
[registro de 12 casos](../evaluation/research-delivery-2026-12-03/error-cases.json)
conserva preguntas, diagnósticos y rutas de evidencia; los IDs permiten localizar
cada caso. Las decisiones siguientes son criterios de evaluación y operación,
no mejoras de calidad atribuidas a cambios que no se midieron.

| Caso y necesidad                                                                         | Qué ocurrió                                                                                                         | Interpretación y decisión                                                                                                                             |
| ---------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------- |
| **E01 · Number Verification 2.1.1, s06:** contrastar verificación y obtención del número | El reranker omitió positivos presentes en sus 30 candidatos. Recall@5 fue 0,20.                                     | Una primera fuente correcta no cubre todos los componentes. Reviso el contenido que falta y Recall/MAP, además de MRR.                                |
| **E03 · Device Swap, s03:** comparar `monitoredPeriod` entre 1.0.0 y 1.1.0               | Ambos positivos aparecieron en top5, pero otras versiones quedaron antes: Recall@5=1 y nDCG@10=0,5013.              | Recuperar los relevantes no garantiza ordenarlos bien. Conservo API/versión en fuentes y juicios y evalúo su posición con nDCG.                       |
| **E07 · Location Retrieval 1.0.0, s14:** reformulación de s13                            | La paráfrasis desplazó el mismo positivo conocido, también con embeddings.                                          | No supongo invariancia ante reformulaciones. Mantengo ambas necesidades en su familia para el remuestreo estadístico.                                 |
| **E10 · Eventos reales de un abonado, s18:** límite de lo documentable                   | El gate aceptó evidencia parcial de un contrato aunque su propia razón reconocía no disponer de los eventos reales. | Una especificación de API no prueba una transacción de un abonado. Distingo capacidad documentada de datos operativos y explico la evidencia ausente. |
| **E11 · Candidatos invertidos, s07:** fallo de componente                                | El proveedor agotó 1500 tokens de salida y no completó el ranking.                                                  | Registro el fallo; el sistema usa fallback híbrido. La comparación operativa incluye ese resultado y separa el análisis condicionado al éxito.        |

El [diagnóstico de candidatos](../evaluation/selected-2026-11-29/candidate-diagnostic.json)
respalda E01; los [rankings históricos](../evaluation/selected-2026-11-29/rankings.json)
y la [variante inglesa](../evaluation/selected-2026-11-29-en/rankings.json)
permiten revisar E03/E07. E10 y E11 se conservan en
[evidence-gate.json](../evaluation/rag-pipeline-2026-12-03/evidence-gate.json)
y [position-sensitivity.json](../evaluation/rag-pipeline-2026-12-03/position-sensitivity.json).

## Consumo y costos registrados

La tabla reúne el estudio prospectivo, el seguimiento y Cross-Encoder. Uso los
costos devueltos por el proveedor en esas corridas, sin aplicar precios actuales
ni extrapolar costos ausentes. Los tokens totales son entrada más salida;
razonamiento y caché son desgloses y no se suman de nuevo.

| Corrida y fecha                               | Modelo y configuración                                                     | Consumo registrado                                                                         | Costo conocido (USD) y cobertura                                                        |
| --------------------------------------------- | -------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------ | --------------------------------------------------------------------------------------- |
| Desarrollo inicial · 04/12/2026               | OpenCode, `gpt-6-luna`; candidatos baseline; hasta 1500 tokens de salida   | 40 necesidades; 39 rerankings exitosos; 709.060 tokens en esas 39 respuestas               | **0,09880308**, suma de 39 registros. El fallo no conserva uso ni costo completos.      |
| Rankings de test · 04/12/2026                 | OpenCode, `gpt-6-luna`; configuración seleccionada en dev y congelada      | 72 rerankings; 1.483.932 tokens                                                            | **0,20453177**, 72/72 registros. No implica que el test tenga juicios de relevancia.    |
| Seguimiento A–H · 04/12/2026                  | OpenCode, `gpt-6-luna`; tres repeticiones y generación en tres condiciones | 24 rerankings repetidos + 10 previos a generación + 30 generaciones; 1.131.945 tokens      | **0,11610035**, 64/64 registros de estos componentes. Excluye jueces y otros pasos.     |
| Embeddings de consultas dev/test · 04/12/2026 | OpenAI, `text-embedding-3-small`, 768 dimensiones                          | Dev: 952 tokens; test: 1614 tokens                                                         | **No disponible** en los registros. No incluye el costo de indexar el corpus.           |
| Jueces del seguimiento · 04/12/2026           | RAGAS y juez de citas; `gpt-4o-mini` por configuración                     | 30 respuestas con evaluación automática; no se conservó el uso completo de todos los pasos | **No disponible** como costo completo de evaluación.                                    |
| Cross-Encoder · 05/12/2026                    | BGE fijado a revisión, RTX 5080, CUDA, float32, 8192 tokens, batch 2       | 40 inferencias sobre 1200 parejas; 42,66 s de inferencia y 4,20 s de carga                 | **No medido**: cómputo, energía y almacenamiento del servidor. No se imputa costo cero. |

El subtotal reportado de las tres filas OpenCode es **0,41943520 USD**. Es un
subtotal de componentes de estas corridas, no el costo total del proyecto.
Faltan, entre otros, el fallo de dev, embeddings del corpus, preparación dinámica,
evaluadores e infraestructura; los experimentos históricos tienen su propio
alcance. La caché de prompts afecta los importes reportados.

Las fuentes son los [registros dev](../evaluation/prospective-study-2026-12-04/dev/runs.json.gz),
[registros de test](../evaluation/prospective-study-2026-12-04/test/runs.json.gz),
[resumen de consumo dev](../evaluation/prospective-study-2026-12-04/dev/collection-summary.json),
[resumen de consumo test](../evaluation/prospective-study-2026-12-04/test/collection-summary.json),
[registros A–H](../evaluation/followup-2026-12-04/records.json) y
[registros GPU](../evaluation/cross-encoder-dev/records.json).
Los prompts de reranking están en el [contrato](../config/retrieval-contract.json);
preparación y generación, en [providers.ts](../src/lib/providers.ts). El
[protocolo A–H](../evaluation/followup-2026-12-04/protocol.json) registra defaults
del proveedor y ausencia de semilla; el [protocolo GPU](../evaluation/cross-encoder-dev/protocol.json)
fija revisión, librerías y hardware. Estas mediciones de componentes no son
latencias ni costos desplegados de Supabase/Vercel.

## Uso de IA y revisión de sus salidas

Utilicé Codex como apoyo para programación, pruebas, análisis y redacción,
incluida la generación y revisión de fragmentos de código y documentación.
También utilicé Scientific Agent Skills para orientar la revisión metodológica
y editorial; la referencia está en la [guía de revisión](../REVIEWING.md#herramientas-de-revisión).
La revisión incluyó contrastar ejemplos con especificaciones fijadas, ejecutar
pruebas automatizadas, reconstruir métricas desde rankings y juicios y comprobar
hashes, enlaces y coherencia entre informe, presentación y PDF.

El banco de 120 necesidades y sus referencias iniciales se propuso con asistencia
de IA. Sus revisiones y la procedencia de las etiquetas se describen en
[Anotación](#anotación). Los siete juicios suplementarios son las respuestas
registradas durante la revisión paso a paso, con comentarios y consultas a GitHub
declaradas. Los modelos usados dentro del sistema —embeddings, reranking,
generación y jueces— se identifican por separado en métodos y protocolos.
Las evaluaciones de un modelo no se presentan como juicios humanos independientes.

## Estado de la evaluación

| Material                                      | Estado                                                                  |
| --------------------------------------------- | ----------------------------------------------------------------------- |
| Cinco métodos de recuperación                 | Comparados en desarrollo, incluyendo el fallback                        |
| Test de 72 consultas                          | Congelado, pendiente de juicios                                         |
| Pool, repeticiones, contexto largo y diálogos | Experimentos complementarios de desarrollo                              |
| Cross-Encoder                                 | Corrida GPU completa; métricas en las 32 respondibles con pool ampliado |
| Estudios anteriores                           | Evidencia histórica sobre otras muestras                                |

La [guía de laboratorio](guias/laboratorio.md#cross-encoder-en-chat-y-laboratorio)
describe la alternativa Cross-Encoder. La [guía de revisión](../REVIEWING.md)
contiene los comandos para verificar las corridas y preparar la anotación del test.

## Alcance y limitaciones

**Construcción del banco con IA.** Las 120 necesidades y sus referencias iniciales
fueron propuestas con asistencia de IA. Esto puede favorecer formulaciones y
patrones de evidencia afines a modelos de lenguaje, aunque el reranker no reciba
las referencias. La revisión humana del banco y la anotación independiente declarada
reducen la dependencia de las propuestas, pero no garantizan representatividad
respecto de consultas reales. La ventaja observada se interpreta dentro de este
banco. **No puedo cuantificar cuánto de la ganancia sobreviviría con consultas
de usuarios reales.** El test reservado comparte el origen del banco, por lo que
su anotación permitiría evaluar preguntas nuevas dentro de ese diseño, pero no
resolvería por sí sola esa incertidumbre. Para medirla necesito consultas
formuladas independientemente por usuarios, juicios humanos ciegos y una
comparación sobre las mismas preguntas que incluya fallos y fallback.

**Muestra y juicios.** Las diez familias de desarrollo limitan la precisión y
generalización. El pool no agota la relevancia del corpus. El acuerdo de anotación
del pool inicial se concentra en ocho necesidades y predomina el grado cero; no prueba corrección,
exhaustividad ni independencia de personas. La procedencia humana es declarada,
sin auditoría independiente de identidades. Los siete juicios posteriores proceden
de una sola revisión en conversación, sin doble anotación. La equivalencia de las traducciones
requiere validación. El test pendiente tampoco establecería generalización a otras
APIs o dominios.

**Recuperación y calidad de respuestas.** Las métricas principales evalúan chunks.
Los experimentos complementarios no midieron corrección contra respuestas de oro.
Los jueces automáticos necesitan calibración humana y la revisión de citas sigue
pendiente. Los diálogos controlados no prueban sesión, autenticación, persistencia,
streaming ni funcionamiento HTTP desplegado.

**Condiciones operativas.** Las consultas inglesas congeladas difieren de la
preparación dinámica del chat. Los 59 planes SQL inspeccionados fueron exactos;
los planes HTTP autenticados no se inspeccionaron. Los costos y tiempos publicados
corresponden a componentes locales o proveedores, sin un total monetario ni una
latencia desplegada establecidos. La reconstrucción offline verifica artefactos
y cálculos; una nueva llamada a un proveedor puede producir resultados distintos.
