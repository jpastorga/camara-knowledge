# Entrega de investigación: alcance, evidencia y pendientes

Versión editorial en español. [Original preservado](../../../evaluation/research-delivery-2026-12-03/README.md) · [Índice de entrega](../README.md).
Estado: **Evidencia histórica o auxiliar del 3 de diciembre de 2026**. Las propuestas y pendientes históricos se leen con su fecha;
los resultados actuales están en el estudio prospectivo. Los comandos y rutas
en código se interpretan desde la raíz del repositorio.

## Objetivo

Consolidar la evidencia histórica y corregir el alcance del banco global.

## Método y muestra

Mismas 20 consultas históricas, 16 respondibles y cuatro negativas, con juicios de origen asistente. El banco de 120 necesidades se describe con el estado de borrador que tenía el 3 de diciembre.

## Resultados y evidencia

Actualización del 3 de diciembre de 2026. Este informe reúne lo medido y separa los borradores de lo validado. El texto describe el estado al 3 de diciembre. Los artefactos originales fueron publicados posteriormente; la publicación no equivale a un experimento humano completado.

### 1. Corrección de la desalineación

El banco global tenía **100 textos, correspondientes a 50 intenciones español/inglés**, distribuidos en 26 temas. No era el banco usado para las tablas actuales. La evaluación ejecutada usa otras 20 consultas sobre el snapshot seleccionado, con 16 respondibles y cuatro sin respuesta.

Se preservó el banco original en [legacy/queries-global-100.json](../../../evaluation/legacy/queries-global-100.json), se marcó `evaluation/queries.json` como histórico y se actualizó el [índice de evaluación](../../../evaluation/README.md). Los protocolos anteriores quedaron archivados o señalados como superados; no se reescriben como si siempre hubieran descrito el pipeline actual.

#### Triage del banco global

| Grupo por tema                                  | Textos | Intenciones emparejadas | Tratamiento                                                                             |
| ----------------------------------------------- | -----: | ----------------------: | --------------------------------------------------------------------------------------- |
| Temas de las APIs seleccionadas                 |     26 |                      13 | Revisar contenido y versión; no asumir relevancia por etiqueta temática                 |
| APIs no seleccionadas                           |     38 |                      19 | Candidatos a fuera de alcance; requieren validar ausencia de la respuesta               |
| Commonalities, Identity and Consent y Cross API |     26 |                      13 | Revisar chunks: algunas reglas pueden estar expandidas dentro de las APIs seleccionadas |
| Casos ya titulados No answer                    |     10 |                       5 | Revisar contra el snapshot actual                                                       |

No se marcaron automáticamente como negativas todas las preguntas de Commonalities o consentimiento. Los chunks seleccionados contienen, por ejemplo, seguridad y parámetros comunes. La ausencia de un repositorio separado no demuestra ausencia de esa información.

Evidencia: [clasificación por texto](../../../evaluation/research-delivery-2026-12-03/legacy-query-triage.csv), [datos y estado de revisión](../../../evaluation/research-delivery-2026-12-03/legacy-query-triage.json), [conteos](../../../evaluation/research-delivery-2026-12-03/legacy-query-counts.json). Este triage no son juicios humanos ni una tasa medida de abstención de esas 100 entradas.

### 2. Banco nuevo alineado al corpus

Se preparó un **borrador asistido con 120 intenciones y 240 textos emparejados**, limitado a las ocho APIs actuales:

- 96 intenciones propuestas como respondibles: dato puntual, esquema, comparación de versiones y varios pasos.
- 24 intenciones propuestas como fuera de alcance, con motivos de ausencia de información.
- Por API y tipo: tres intenciones; una propuesta dev y dos test. Total propuesto: 40 dev y 80 test, de los cuales 64 test serían respondibles si se confirma el alcance.
- Cada pregunta respondible incluye IDs de chunks de soporte y un borrador de respuesta. Las comparaciones incluyen fuentes de ambas versiones y las de varios pasos incluyen al menos dos chunks.

La validación automática comprueba conteos, categorías, existencia de los IDs y coincidencia de API/versiones. **No demuestra que las preguntas, referencias o particiones sean correctas semánticamente.** El campo `answerable` permanece null hasta revisión; `answerability_proposal` registra la propuesta del asistente. Los borradores de respuesta no se llaman gold humano.

Los modelos pueden equivocarse al seleccionar fuentes o repetir una necesidad con otra redacción. Se conservaron respuestas de generación y reparaciones de validación; el uso de identificadores cortos con versión explícita ayudó a evitar atribuciones de UUID a otra versión. Una celda de esquema omitida se completó con una pregunta basada directamente en la estructura YAML y un handle inválido se resolvió mediante su contraparte única de operación/sección en la versión pedida, conservando el cambio. Ninguna reparación se presenta como anotación humana.

Antes de ejecutar el test deben revisarse alcance, familias de necesidad y equivalencia bilingüe, especialmente contra las 20 preguntas ya utilizadas para ajustar. Un filtro superficial de similitud marcó [32 pares para revisar](../../../evaluation/research-delivery-2026-12-03/query-family-review-needed.json), sin afirmar que sean 32 duplicados semánticos. La propuesta de partición no está sellada. No se ejecutaron recuperación ni métricas sobre estas 120 candidatas y no se las cuenta como 96 consultas humanas ya anotadas.

Archivos: [banco JSON](../../../evaluation/research-delivery-2026-12-03/aligned-queries-draft.json), [vista CSV de las 120 intenciones](../../../evaluation/research-delivery-2026-12-03/aligned-queries-draft.csv), [versión y hashes](../../../evaluation/research-delivery-2026-12-03/query-bank-manifest.json), [script](../../../evaluation/research-delivery-2026-12-03/build_queries.py).

**El mínimo solicitado de 50 consultas respondibles anotadas por humanos todavía no está cumplido.** Hay material concreto para revisarlas y anotarlas, pero no se atribuyó ese trabajo a personas sin que lo hicieran.

### 3. Corpus, modelos y código exactos

| Elemento              | Experimento medido                                                        |
| --------------------- | ------------------------------------------------------------------------- |
| Snapshot              | `cd6092c2-ccf0-592a-aeeb-12962fade770`                                    |
| Cobertura             | 8 APIs, 41 combinaciones API-versión, 589 chunks                          |
| Segmentación          | `structural-openai-v4-semantic-sections`, límite original 6000 caracteres |
| Embeddings            | OpenAI `text-embedding-3-small`, dimensión 768 y normalización L2         |
| BM25 original         | k1=1,5; b=0,75                                                            |
| Híbrida original      | 50 candidatos por índice, RRF k=60                                        |
| Reranker              | `gpt-6-luna` mediante OpenCode; 30 candidatos, diez salidas               |
| Preparación al inglés | `gpt-6-luna`, prompt de `prepareRetrievalQuery`, traducciones congeladas  |
| Generador             | `gpt-6-luna`                                                              |
| Jueces históricos     | RAGAS 0.4.4 y DeepEval 4.3.5, ambos `gpt-4o-mini`                         |

Los manifiestos seleccionados conservan repositorio, commit de fuente, versión, ruta, URL, hash y licencia. El manifiesto global de 84 APIs describe otro alcance.

El experimento histórico registra un commit base y `working_tree_dirty=true`, además de hashes de los archivos relevantes. Por eso **el commit base no identifica por sí solo todo el código ejecutado**. El paquete de revisión distingue el HEAD actual de la aplicación del commit base histórico y de los hashes registrados; no inventa un commit limpio que no existió.

No se usa Cohere ni el esquema de task types de Gemini en la recuperación actual. Las menciones en archivos archivados se conservan como historia, no como protocolo activo.

### 4. Resultados medidos: cuatro métodos con intervalos

Condición preparada al inglés, configuración original. Media sobre 16 consultas respondibles; IC95% por bootstrap de las 14 familias de preguntas conocidas, 20.000 remuestreos. Las cuatro sin respuesta no se convierten en cero de ranking.

| Método              | P@5 [IC95%]             | R@5 [IC95%]             | MRR@10 [IC95%]          | MAP@10 [IC95%]          | nDCG@10 [IC95%]         |
| ------------------- | ----------------------- | ----------------------- | ----------------------- | ----------------------- | ----------------------- |
| BM25                | 0,1500 [0,0824; 0,2250] | 0,4271 [0,2292; 0,6429] | 0,5885 [0,3722; 0,8036] | 0,4410 [0,2636; 0,6403] | 0,5797 [0,3959; 0,7575] |
| Semántica           | 0,2000 [0,1412; 0,2800] | 0,5854 [0,4156; 0,7778] | 0,4284 [0,2874; 0,5635] | 0,3497 [0,2321; 0,4705] | 0,4975 [0,3757; 0,6046] |
| Híbrida             | 0,2375 [0,1867; 0,2875] | 0,6792 [0,5048; 0,8333] | 0,5792 [0,4067; 0,7448] | 0,4707 [0,3216; 0,6056] | 0,6304 [0,4981; 0,7518] |
| Híbrida + reranking | 0,3500 [0,2625; 0,4500] | 0,9042 [0,8000; 0,9804] | 1,0000 [1,0000; 1,0000] | 0,9128 [0,8115; 0,9912] | 0,9730 [0,9388; 0,9990] |

El intervalo degenerado de MRR no prueba éxito poblacional perfecto: todas las consultas observadas tuvieron el primer resultado relevante. Estos IC no corrigen selección de consultas, error de etiquetas ni variación del LLM.

Las tablas completas incluyen HitRate@5 y Recall@10 y ambos idiomas: [medias e IC](../../../evaluation/methodology-2026-12-03/means-confidence-intervals.csv). Los resultados son exploratorios sobre datos utilizados durante el desarrollo, no sobre el nuevo test.

#### Comparaciones pareadas y conclusión contra las hipótesis

Tests bilaterales exactos por familia y Holm entre los seis pares de nDCG@10 en inglés:

| Pregunta                     | Delta de nDCG | IC95% de la diferencia |  p Holm | Interpretación                                     |
| ---------------------------- | ------------: | ---------------------: | ------: | -------------------------------------------------- |
| ¿Reranking mejora a híbrida? |       +0,3426 |       [0,2321; 0,4627] | 0,00146 | Diferencia respaldada en esta muestra exploratoria |
| ¿Híbrida mejora a BM25?      |       +0,0507 |      [−0,1139; 0,1879] | 0,81055 | No se demuestra la diferencia con este contraste   |
| ¿Híbrida mejora a semántica? |       +0,1329 |       [0,0428; 0,2185] | 0,05273 | No supera el corte .05 después de Holm             |

Los IC son individuales, no simultáneos ajustados; por eso no hay contradicción entre un IC que no cruza cero y un p ajustado mayor que .05. No demostrar una diferencia no demuestra igualdad. El ajuste global de 84 comparaciones deja p=0,02051 para reranking frente a híbrida.

La conclusión debe incluir ese resultado negativo: **no está demostrado aquí que la híbrida supere a cada método por separado después de la corrección múltiple**. La ventaja del reranking tampoco es una superioridad universal ni una validación en preguntas nuevas.

Evidencia: [comparaciones y efectos](../../../evaluation/methodology-2026-12-03/paired-comparisons.csv), [protocolo e hipótesis futuras](../methodology-2026-12-03/protocol.md).

### 5. Latencia y costo

Las 20 ejecuciones preparadas al inglés dan los siguientes tiempos de recuperación del runner Python secuencial, sin generación ni preparación de consulta:

| Método              |     p50 |     p95 | Costo medio conocido de reranking |
| ------------------- | ------: | ------: | --------------------------------: |
| BM25                | 0,652 s | 1,038 s |                   No usa reranker |
| Semántica           | 1,162 s | 2,217 s |                   No usa reranker |
| Híbrida             | 1,843 s | 2,818 s |                   No usa reranker |
| Híbrida + reranking | 8,314 s | 9,513 s |             USD 0,002711/consulta |

El reranker añade una etapa con p50=6,269 s. No debe confundirse la diferencia de las medianas totales con la mediana de los incrementos pareados. La preparación al inglés tiene un costo medio conocido de USD 0,00006777, compartido por las alternativas que la usan.

### 6. Resultados por estrato

Se agregó [results-by-stratum.csv](../../../evaluation/research-delivery-2026-12-03/results-by-stratum.csv): siete métricas por API, tipo de pregunta, idioma y método, con N y número de familias. Son 672 filas.

Algunos estratos históricos tienen una sola pregunta o familia; se deja el IC sin estimar en lugar de inventar precisión. Las preguntas sin respuesta se reportan aparte. Los nuevos tamaños del banco propuesto mejorarían cobertura, pero no son resultados ejecutados.

### 7. Generación, citas y abstención

Las tablas RAGAS/DeepEval históricas existen para tres casos respondibles y uno sin respuesta por condición. Sus respuestas y contextos están congelados. El criterio 2 añadió los otros tres casos fuera de alcance: se observaron cuatro abstenciones correctas de cuatro por método según clasificación automática. Es una muestra conocida y pequeña.

La revisión humana de citas sigue pendiente sobre ocho pares afirmación–fuente. El valor automático no se presenta como precisión manual. La validación del juez contra personas, las respuestas de oro humanas, el segundo anotador y las repeticiones completas tampoco se han realizado. No se pueden suplir con otra llamada a un LLM.

En la prueba del gate, aceptar evidencia parcial confundió documentación de una API con información sobre eventos reales. Exigir suficiencia mejoró abstención en esos negativos, pero rechazó dos controles respondibles de semántica. Es un límite real que se informa, no una solución validada o integrada al chat.

Evidencia y tablas: [informe del criterio 2](../rag-pipeline-2026-12-03/README.md), [muestra para revisión humana](../rag-pipeline-2026-12-03/citation-review.md), [guía de anotación](../methodology-2026-12-03/annotation-guide.md).

### 8. Ablations disponibles

| Factor                 | Resultado principal y límite                                                                                            |
| ---------------------- | ----------------------------------------------------------------------------------------------------------------------- |
| Parámetros BM25/RRF    | Barrido completo sobre las consultas de desarrollo; mejores valores separados de los originales                         |
| camelCase y snake_case | Separar por sí solo empeora algunas consultas; expansión + stemming mejora ciertos promedios con parámetros fijos       |
| Stopwords              | El filtro conservador empeora nDCG de BM25 original: 0,5797→0,5329; no se atribuye su efecto sin medición               |
| Tamaño                 | Híbrida nDCG 0,5767 / 0,6309 / 0,6304 para 1500 / 3000 / 6000; faithfulness 0,9333 / 0,9333 / 1,0000 en tres respuestas |
| Preparación al inglés  | Híbrida nDCG 0,6205→0,6304; BM25 pierde algo de Recall, por lo que no todas las métricas mejoran                        |
| Selección de versiones | Exceso medio híbrido 4,20→0,20; selección posterior sobre top-10 archivado, sin rellenar posiciones                     |
| Dimensión              | 1536 no mejora nDCG frente a 768 en la comparación emparejada; otras métricas presentan intercambios                    |
| Orden del reranker     | Cambian algunos chunks al permutar o repetir; una salida incompleta, sin pérdida de nDCG en los casos exitosos          |

### 9. Doce casos reales de error o limitación

Se registran doce observaciones concretas; no son doce mecanismos independientes. Los casos de ranking conservan pregunta, posiciones de positivos, fuentes esperadas y fuentes recuperadas en [error-cases.json](../../../evaluation/research-delivery-2026-12-03/error-cases.json). [Vista CSV](../../../evaluation/research-delivery-2026-12-03/error-cases.csv).

| ID  | Condición y caso                  | Fallo observado                                              | Explicación respaldada y alcance                                                                                                   |
| --- | --------------------------------- | ------------------------------------------------------------ | ---------------------------------------------------------------------------------------------------------------------------------- |
| E01 | Español, reranking, s06           | Recall@5=0,20; nDCG=0,4090                                   | Había cinco positivos en los 30 candidatos y el reranker omitió tres directos; el problema no era ausencia de esos candidatos      |
| E02 | Español, semántica, s02           | Recall@5=0; solo un positivo en puesto 6 de top-10           | La evidencia compuesta no se reunió; semejanza temática no garantiza operación, entrada y salida                                   |
| E03 | Español, semántica, s03           | Positivos en puestos 4 y 5; nDCG=0,5013 pese a Recall@5=1    | Las versiones 0.2.0 y 0.1.0 ocupan los primeros puestos de una pregunta sobre 1.0.0 y 1.1.0                                        |
| E04 | Español, semántica, s14           | Positivo en puesto 7; Recall@5=0                             | Comparte qrels con s13: la reformulación cambia el orden del mismo positivo conocido                                               |
| E05 | Inglés, BM25, s07                 | Ningún positivo conocido en top-10                           | El ranking sin filtro trae otras APIs/versiones en vez del contrato pedido; no se atribuye a camelCase sin un contraste específico |
| E06 | Inglés, BM25, s13                 | Regla requerida en puesto 6                                  | Los primeros cinco no incluyen el chunk que define unidades y cero/ausencia                                                        |
| E07 | Inglés, semántica, s14            | Positivo en puesto 9                                         | La preparación al inglés no elimina la sensibilidad a la redacción                                                                 |
| E08 | Inglés, BM25, s15                 | Recall@5=0 y nDCG@10=0                                       | El positivo de Location Verification 3.1.0 queda fuera del top-10                                                                  |
| E09 | Expansión de identificadores, s08 | nDCG 0,2943→0 y Recall@10 0,5→0                              | Con los demás parámetros fijos, cambiar la representación léxica empeora este caso; no toda expansión mejora precisión             |
| E10 | Gate, híbrida, s18                | Clasifica como parcial una pregunta sobre eventos reales     | La razón del juez reconoce que solo tiene documentación, pero deja pasar el contexto como evidencia parcial                        |
| E11 | Reranker en reverso, s07          | Salida incompleta                                            | El proveedor agotó 1500 tokens de salida; se conserva el fallo, no se sustituye por un reranking exitoso                           |
| E12 | Inglés, híbrida, s11              | Tres versiones de una operación en top-10; 14.105 caracteres | Selección de versión deja cuatro fuentes y 6446 caracteres sin perder el relevante; es un costo de redundancia incluso con nDCG=1  |

Cuando la evidencia solo demuestra un orden o una incompatibilidad se declara observación, no causalidad aislada del algoritmo. Los contrastes controlados se identifican como tales. Así se evita convertir explicaciones plausibles en causas probadas.

### 10. Publicación y reproducibilidad

Se exportaron ocho archivos [TREC run](../../../evaluation/research-delivery-2026-12-03/trec-runs/), uno por método e idioma, que conservan los top-10 históricos. Los JSON originales mantienen metadatos y puntajes. Los qrels guardan su autoría original y fecha; no se los renombra como anotación humana independiente.

En esa fecha se preparaba un paquete local de revisión con corpus congelado, manifiestos, configuración, rankings, qrels, datos generativos, estudios, scripts y procedencia de código. Incluye un índice de hashes. Recalcular métricas desde rankings no requiere credenciales ni llamadas a proveedores. La reconstrucción completa de una nueva ejecución sí puede consumir APIs y variar.

Al redactar el informe original, `evaluation/` seguía local y su publicación estaba pendiente. El [alcance de publicación posterior](../PUBLICATION.md) registra qué se entregó; esta cronología no cambia los resultados históricos.

### Recalcular esta consolidación

```bash
.venv/bin/python evaluation/research-delivery-2026-12-03/assemble_evidence.py
.venv/bin/python evaluation/methodology-2026-12-03/statistical_analysis.py
```

El generador del banco admite repetición desde caché sin proveedores. `--collect` se reserva para recolección explícita. Los archivos históricos originales y el protocolo reemplazado están preservados en `evaluation/legacy/`.

## Alcance y limitaciones

Este documento conserva el alcance y la fecha de su estudio de origen. Las instrucciones, propuestas y plantillas no prueban que la tarea haya sido realizada. Los resultados históricos no sustituyen el test prospectivo pendiente ni una revisión humana independiente.

### 11. Qué falta para declarar terminado el entregable

1. Revisar y sellar el nuevo banco, con al menos 50 necesidades respondibles confirmadas, evitando duplicados semánticos y fuga de desarrollo a test.
2. Obtener qrels reales con autor y fecha, doble anotación sobre la muestra y adjudicación. Las plantillas vacías y los borradores del asistente no los sustituyen.
3. Congelar configuración y ejecutar el estudio nuevo, con repeticiones, uso/costos completos y estadísticas por estrato.
4. Revisar respuestas de referencia y afirmaciones humanas, calibrar jueces, verificar citas y completar conversaciones.
5. Publicar los artefactos revisados en el destino elegido y enlazarlos desde la documentación correspondiente.

Hoy existe una tabla reproducible con IC para 16 preguntas respondibles históricas, no una tabla de 50 o más preguntas humanas nuevas. Por tanto, **no se afirma que el mínimo de aprobación descrito ya esté cumplido**.

El costo total por consulta sigue incompleto: el experimento antiguo no conservó facturación monetaria de embeddings, jueces, base de datos y hosting. **No se puede medir retroactivamente un costo real no registrado ni sustituirlo por cero.** Para el nuevo experimento se deben registrar uso, condiciones de caché, factura o tarifa aplicable con fecha, e identificar estimaciones frente a cargos reales. Las cuotas/costos fijos de infraestructura requieren una regla de asignación explícita.

Por tanto, la tabla cumple la medición del componente conocido, pero no se presenta como una tabla completa de costo monetario total. [Detalle por consulta](../../../evaluation/rag-pipeline-2026-12-03/latency-cost-per-query.csv).

Los informes detallados conservan corpus, juicios, rankings, respuestas y limitaciones. No se mezclan sus condiciones en la tabla baseline ni se afirma que las variantes estén desplegadas.

Las herramientas de revisión se describen en el [catálogo de entrega](../README.md#herramientas-de-revisión).
