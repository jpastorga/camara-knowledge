# Estudio de recuperación de CAMARA Knowledge

En **32 consultas respondibles de desarrollo**, la búsqueda híbrida con
reranking LLM y fallback híbrido obtuvo **nDCG@10 de 0,9117**, frente a **0,6104**
de la búsqueda híbrida: una diferencia de **+0,3013**. El test congelado de
**72 consultas sigue pendiente de anotación**.

[Inicio](../README.md) · [Evidencia y antecedentes](../evaluation/README.md) · [Verificación offline](../REVIEWING.md)

## Objetivo y método

Comparé cuatro métodos de recuperación para localizar evidencia en especificaciones
OpenAPI: BM25, búsqueda semántica, fusión híbrida mediante RRF y búsqueda híbrida
con reranking LLM. El corpus contiene **ocho APIs, 41 combinaciones estables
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

Los juicios de desarrollo cubren **1.733 pares pregunta–chunk y 69 positivos**.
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

La tabla compara los cuatro métodos sobre las mismas 32 consultas respondibles.
En la consulta donde falló el reranker, el sistema conserva el ranking híbrido,
como prevé la aplicación. El fallo representa 1/32 consultas respondibles (3,125%).

| Método                               |    P@5 |    R@5 |  Hit@5 | MRR@10 | MAP@10 | nDCG@10 |
| ------------------------------------ | -----: | -----: | -----: | -----: | -----: | ------: |
| BM25                                 | 0,2188 | 0,6234 | 0,8125 | 0,5672 | 0,4339 |  0,5386 |
| Semántica                            | 0,1562 | 0,4948 | 0,6250 | 0,3974 | 0,3431 |  0,4384 |
| Híbrida                              | 0,2313 | 0,6547 | 0,8750 | 0,6495 | 0,5018 |  0,6104 |
| Híbrida + reranking LLM con fallback | 0,3750 | 0,9172 | 1,0000 | 0,9844 | 0,8953 |  0,9117 |

La diferencia de nDCG@10 es +0,3013, calculada antes del redondeo.
Es una comparación descriptiva y exploratoria de desarrollo: **los intervalos y
contrastes todavía no se recalcularon para estas 32 consultas**.

El cálculo reutiliza [las métricas por consulta](../evaluation/prospective-study-2026-12-04/dev/per-query.csv).
Para `aligned-v2-location-verification-point_fact-01`, registrada en
[los fallos originales](../evaluation/prospective-study-2026-12-04/dev/excluded-runs.csv),
asigné al sistema con reranking las métricas del ranking híbrido conservado,
conforme al [fallback de la aplicación](../src/lib/retrieval.ts).
No se hicieron nuevas llamadas ni se alteraron rankings o juicios.

### Análisis secundario: 31 rerankings exitosos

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
comparó 12 configuraciones BM25 y 36 híbridas sobre las 32 consultas respondibles.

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

Estas mediciones usan muestras propias de desarrollo y no se agregan a las
32 consultas del resultado principal. Los protocolos, salidas y resúmenes se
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

## Estado de la evaluación

| Material                                      | Estado                                                                      |
| --------------------------------------------- | --------------------------------------------------------------------------- |
| Cuatro métodos de recuperación                | Comparados en desarrollo, incluyendo el fallback                            |
| Test de 72 consultas                          | Congelado, pendiente de juicios                                             |
| Pool, repeticiones, contexto largo y diálogos | Experimentos complementarios de desarrollo                                  |
| Cross-Encoder                                 | Implementado en chat y laboratorio; sin métricas comparativas de este banco |
| Estudios anteriores                           | Evidencia histórica sobre otras muestras                                    |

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
se concentra en ocho necesidades y predomina el grado cero; no prueba corrección,
exhaustividad ni independencia de personas. La procedencia humana es declarada,
sin auditoría independiente de identidades. La equivalencia de las traducciones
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
