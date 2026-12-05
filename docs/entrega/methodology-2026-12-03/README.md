# Criterio 3: revisión de la metodología de evaluación

Versión editorial en español. [Original preservado](../../../evaluation/methodology-2026-12-03/README.md) · [Índice de entrega](../README.md).
Estado: **Evidencia histórica o auxiliar del 3 de diciembre de 2026**. Las propuestas y pendientes históricos se leen con su fecha;
los resultados actuales están en el estudio prospectivo. Los comandos y rutas
en código se interpretan desde la raíz del repositorio.

## Objetivo

Auditar el diseño y cuantificar incertidumbre y diferencias entre métodos.

## Método y muestra

Rankings y qrels históricos congelados: 16 necesidades respondibles por idioma, 14 familias, 20.000 remuestreos y contrastes pareados exactos. La ampliación del pool y las plantillas no son nuevas anotaciones.

## Resultados y evidencia

Revisión del 3 de diciembre de 2026. Se verificaron el laboratorio, los evaluadores y los archivos congelados de los criterios 1 y 2. Se añadieron análisis estadísticos y documentación local; no se modificó la aplicación ni se recolectaron nuevas respuestas de modelos.

### 1. Conjunto de consultas

**Estado comprobado:** hay 20 consultas congeladas, con corpus, traducciones, qrels y hashes fuera del navegador. Se cubren las ocho APIs, identificadores, lenguaje natural, preguntas compuestas, alguna comparación de versiones y cuatro casos sin respuesta. La distribución no está equilibrada por API y tipo. Hay dos parejas de paráfrasis.

Los archivos originales tienen `split: test`, pero esas consultas se usaron durante el desarrollo y en los barridos de parámetros, tokenización, chunking y dimensiones. **No son un test reservado**. Se conservan sin reescribir el historial y se tratan como desarrollo heredado.

El requisito de 50 o más preguntas es razonable como exigencia de cobertura de la evaluación solicitada, pero no existe un umbral universal por el que 49 sean insuficientes y 50 garanticen detectar diferencias. La potencia depende del efecto mínimo de interés, variabilidad pareada, dependencia entre preguntas y corrección múltiple. Tampoco una diferencia significativa implica utilidad práctica.

**Propuesta para el siguiente experimento:** 120 intenciones, estratificadas como 8 APIs × 5 tipos × 3 preguntas por celda. Por celda se destina una a dev y dos a test: 40 dev y 80 test. Cada intención tiene versiones española e inglesa, de modo que son 240 textos emparejados, no 240 observaciones independientes. Los tipos son dato puntual, estructura de esquema, comparación entre versiones, varios pasos y fuera de alcance.

La partición se realiza por familia de necesidad informativa. Paráfrasis, traducciones y turnos de una conversación se conservan juntos; no se crea un test con traducciones o simples reformulaciones de preguntas dev. Las consultas históricas no se reciclan como test. Antes de correr test se fijan configuración, prompts, modelos, corpus, referencias y reglas de fallo; después no se reajusta con sus resultados.

El tamaño propuesto no garantiza potencia: se debe estimar precisión/potencia para un delta mínimo relevante usando dev, antes de abrir test. **Este diseño aún no es un dataset de 120 preguntas creado o anotado.** El [protocolo](protocol.md) distingue explícitamente propuesta y ejecución.

### 2. Juicios de relevancia y pooling

#### Persistencia y anotación ciega

En `lab-evaluation.tsx`, los juicios se guardan en estado de React y pueden exportarse. El pool elimina duplicados y ordena por ID; no incluye qué método aportó cada chunk dentro de la lista de anotación. Esto reduce pistas, pero no demuestra que el experimento histórico haya sido completamente ciego: pueden verse resultados del laboratorio y la anotación original también siguió revisión de contenido por el asistente.

Los resultados por lote ya persisten qrels: 11.780 pares consulta–chunk para el corpus de 589 chunks y 20 preguntas. Incluyen grados cero por exclusión de alcance, ceros por revisión de contenido y 32 positivos. El usuario confirmó los positivos presentados y los cuatro casos sin respuesta; esa confirmación no equivale a dos anotadores independientes ni a revisar exhaustivamente todos los negativos.

#### Guía y segundo anotador

Se escribió una [guía de anotación](annotation-guide.md) con reglas, ejemplos de 0/1/2, tratamiento de versiones, preguntas compuestas, desconocidos, respaldo de afirmaciones y adjudicación.

En el estudio futuro se propone doble anotación independiente sobre al menos 24 de las 120 consultas, seleccionadas por API, tipo y partición antes de medir acuerdo. Ambos anotadores juzgan sus pools completos y no ven etiquetas, método, score, posición, respuestas del sistema ni juicios ajenos.

Se definió kappa de Cohen con pesos cuadráticos, tabla de confusión e IC por remuestreo de consultas. La función de cálculo está implementada y probada, pero **kappa empírico sigue sin medirse** porque faltan los dos conjuntos de juicios. No se informa cero, uno ni un valor calculado entre el asistente y una confirmación del usuario como sustitución.

Los desacuerdos se resuelven después de calcular acuerdo, por discusión contra la fuente o por un tercer adjudicador. Se conserva A, B y consenso por separado. No se modifica retroactivamente una etiqueta para elevar kappa. El predominio de ceros y los casos de kappa indefinido se reportan explícitamente.

#### Ampliación del pool ya preparada

Se reconstruyó un pool piloto con los candidatos congelados: top-20 de BM25 en inglés, semántica en inglés, híbrida en inglés y BM25 sin preparación al inglés. Se añadió el top-10 archivado del reranker. No se lo describe como top-20 de los cuatro métodos, porque no se conservaron 20 salidas del reranker.

El pool inglés original tenía 388 pares consulta–chunk; el ampliado tiene **838**, con **450 pares nuevos** respecto del pool original. Incluye 31 de los 32 positivos conocidos, frente a 30 del original. Esto muestra que ampliar profundidad ayuda, pero tampoco garantiza exhaustividad.

En los top-10 originales la fracción **formalmente sin grado** es 0%, porque el archivo contiene un grado para todo el corpus. Eso no equivale a 100% de revisión humana independiente. En una evaluación nueva, los candidatos no juzgados deben tener estado desconocido, no convertirse automáticamente en cero. La tasa sin juzgar se reportará por método y consulta usando esa distinción.

Agregar BM25 original español aporta otra redacción, pero no un algoritmo completamente independiente: se conserva la limitación de que híbrida y reranking dependen de los mismos recuperadores.

Archivos: [cobertura](../../../evaluation/methodology-2026-12-03/pool-coverage.csv), [pool ciego ampliado](../../../evaluation/methodology-2026-12-03/expanded-pilot-pool-blind.json), [auditoría con procedencia](../../../evaluation/methodology-2026-12-03/expanded-pilot-pool-audit.json), [plantilla A](../../../evaluation/methodology-2026-12-03/annotator-A-template.json), [plantilla B](../../../evaluation/methodology-2026-12-03/annotator-B-template.json). Las dos últimas están vacías; no son anotaciones realizadas. Este piloto histórico no acredita el 20% de un dataset futuro.

### 3. Análisis estadístico incorporado

Se calcularon los resultados sobre las configuraciones originales, sin seleccionar los máximos de los barridos. Hay 16 preguntas respondibles por idioma, agrupadas en 14 familias para mantener juntas las dos parejas de paráfrasis. Las cuatro sin respuesta no se transforman en ceros de ranking.

Método del análisis:

- IC95% percentil con 20.000 remuestreos, semilla 20261203. Principal: bootstrap por familia, con medias ponderadas por consulta. Sensibilidad: bootstrap ordinario por consulta, también entregado.
- Test pareado bilateral exacto de intercambio de etiquetas entre métodos dentro de cada familia; se enumeran los 16.384 patrones de signos. Requiere intercambiabilidad de etiquetas bajo la hipótesis nula y no elimina dependencia adicional entre preguntas de una misma API.
- Los seis pares para cada métrica e idioma reciben corrección de Holm. También se informa una corrección global conservadora sobre las 84 comparaciones de ambos idiomas y siete métricas.
- Tamaño del efecto: delta media y mediana, IC de la diferencia, victorias/empates/derrotas y probabilidad pareada de victoria. No se interpreta p como tamaño o probabilidad de la hipótesis.

#### nDCG@10: consultas preparadas al inglés

| Método              |  Media | IC95% por familias |
| ------------------- | -----: | -----------------: |
| BM25                | 0,5797 |   [0,3959; 0,7575] |
| Semántica           | 0,4975 |   [0,3757; 0,6046] |
| Híbrida             | 0,6304 |   [0,4981; 0,7518] |
| Híbrida + reranking | 0,9730 |   [0,9388; 0,9990] |

| Comparación B−A       | Delta media | IC95% de la diferencia | p Holm, seis pares |
| --------------------- | ----------: | ---------------------: | -----------------: |
| Semántica − BM25      |     −0,0822 |      [−0,2777; 0,1012] |            0,81055 |
| Híbrida − BM25        |     +0,0507 |      [−0,1139; 0,1879] |            0,81055 |
| Reranking − BM25      |     +0,3933 |       [0,2226; 0,5673] |            0,00391 |
| Híbrida − Semántica   |     +0,1329 |       [0,0428; 0,2185] |            0,05273 |
| Reranking − Semántica |     +0,4755 |       [0,3796; 0,5797] |            0,00146 |
| Reranking − Híbrida   |     +0,3426 |       [0,2321; 0,4627] |            0,00146 |

Para reranking frente a híbrida hay 14 victorias, dos empates y cero derrotas entre las 16 consultas. Con Holm global de 84 contrastes, p=0,02051. La diferencia híbrida–BM25 no queda respaldada por el contraste utilizado en esta muestra. El IC de la diferencia híbrida–semántica no cruza cero, pero p ajustado supera .05: los IC mostrados son individuales, no simultáneos ni ajustados por Holm.

Las hipótesis para el estudio futuro se declaran en el protocolo, por ejemplo H1: reranking mejora nDCG frente a híbrida. **No se atribuye preregistro a una hipótesis sobre resultados que ya habíamos visto.**

Archivos: [medias e intervalos de las siete métricas](../../../evaluation/methodology-2026-12-03/means-confidence-intervals.csv), [84 comparaciones con efectos y ajustes](../../../evaluation/methodology-2026-12-03/paired-comparisons.csv), [valores por consulta](../../../evaluation/methodology-2026-12-03/per-query.csv), [configuración](../../../evaluation/methodology-2026-12-03/statistical-config.json), [script](../../../evaluation/methodology-2026-12-03/statistical_analysis.py).

### 4. Jueces LLM y repetibilidad

#### Repeticiones

La crítica sigue siendo válida para el experimento completo. La generación histórica tiene una ejecución por caso y no fija temperature ni seed. El criterio 2 añadió una prueba de tres preguntas con orden original, repetición del original, reverso y permutación de candidatos. **Eso no equivale a cinco repeticiones de todas las consultas bajo una misma condición.**

Tampoco se pueden combinar como repeticiones respuestas generadas con tamaños, contextos o prompts distintos. Fijar temperature o seed, si el proveedor los admite, mejora el control pero no garantiza determinismo. Deben conservarse configuración, identificadores de ejecución, respuestas, candidatos, uso, latencia y fallos.

Se propone N=5 para generación y reranking. Para cada pregunta se calcula media y desvío entre repeticiones; luego se agrega entre preguntas. Si se calculan IC, se utiliza una estructura jerárquica por consulta y repetición, sin tratar cinco respuestas de la misma pregunta como cinco preguntas independientes. Las repeticiones del juez se realizan además sobre respuestas congeladas para separar variabilidad del generador y del evaluador.

#### Validación contra humanos

RAGAS y DeepEval usan gpt-4o-mini en los archivos inspeccionados. Son dos frameworks con prompts distintos, **no dos modelos evaluadores independientes**. No existe aún una calibración contra una muestra humana de afirmaciones que permita atribuirles exactitud conocida.

El procedimiento propuesto es anotar afirmaciones de las mismas respuestas congeladas y calcular su respaldo humano por respuesta. Después se mide Spearman e IC por consulta, diferencias de escala y errores de admisión/rechazo. Si se alinean etiquetas binarias por afirmación, se reporta confusión y acuerdo. No se correlaciona una etiqueta de chunk con una puntuación de respuesta como si fueran la misma unidad.

Para evaluar sesgo de modelo se añade un segundo evaluador identificado y congelado, preferentemente de otra familia, sobre las mismas respuestas y evidencias. La comparación entre modelos tampoco sustituye los juicios humanos.

#### Referencias de respuesta

Los archivos de consultas ya contienen `expected_answer`, pero su origen es un borrador del asistente. La confirmación de chunks positivos no lo convierte automáticamente en una respuesta de oro redactada y validada por personas. Además, los evaluadores actuales no reciben ese campo como referencia.

Conviene revisar referencias en una muestra estratificada y añadir corrección factual frente a referencia y ContextRecall de RAGAS. Este último mide atribución de afirmaciones de la referencia al contexto, no es el mismo denominador que Recall@5 de IDs de chunks. La referencia debe conservar versión, condiciones, unidades y fuentes, y también puede ser incompleta.

La frase “las métricas sin referencia solo miden coherencia” es demasiado amplia. Faithfulness mide respaldo respecto del contexto y answer relevancy relación con la pregunta; ninguna por sí sola garantiza que la respuesta sea correcta y completa frente al contrato esperado. Por otro lado, las métricas de recuperación sí utilizan qrels como referencia.

**Estado:** no están completas las repeticiones sistemáticas, la correlación humana, el segundo modelo ni las métricas con referencias humanas. No se rellenaron resultados ficticios.

### 5. Cobertura del chat real

La generación evaluada usa historial vacío. El chat real pasa el historial a `conversationQuery` antes de preparar la búsqueda y también al generador, con límites de mensajes y caracteres. Por tanto, todavía no hay validación extremo a extremo de conversaciones de varios turnos.

Los casos futuros deben incluir seguimientos como “¿y en la versión anterior?”, sustitución de API, corrección de versión, comparación entre dos versiones, cambio de tema y preguntas que pidan datos de abonados tras una conversación técnica. Para cada turno se debe fijar el alcance esperado y comprobar que las citas correspondan a las fuentes actuales, no a índices del turno previo.

Primero se prueban conversaciones con historial fijo para reproducibilidad. Después se añade una condición con respuestas previas producidas por el propio sistema para observar propagación de errores. Las conversaciones completas son la unidad de remuestreo; no se reparten sus turnos entre dev y test.

El criterio 2 ya aporta cuatro casos fuera de alcance por método, con abstención correcta en esa muestra según clasificación automática, y ocho pares afirmación–fuente preparados para revisión. Eso es evidencia útil, pero no equivale a cita semánticamente verificada por una persona ni a evaluación de varios turnos. La precisión manual continúa pendiente.

Los fallos de reranking deben informarse con tasa y latencia, además de excluirse de las métricas condicionadas al éxito. Si cada método se promedia sobre un conjunto diferente de éxitos puede aparecer sesgo de selección. Se debe declarar una comparación común por consulta y separar la calidad del fallback de la del reranker aplicado. El análisis histórico actual utiliza las 16 preguntas con resultados completos de los cuatro métodos.

### Reproducir

```bash
.venv/bin/python evaluation/methodology-2026-12-03/statistical_analysis.py
.venv/bin/python evaluation/methodology-2026-12-03/pool_audit.py
.venv/bin/python -m unittest discover -s tests_python
```

Los análisis usan entradas congeladas y no hacen llamadas a modelos, búsquedas remotas ni cambios en la base de datos. El auditor conserva plantillas de anotación que ya existan para no sobrescribir trabajo de personas.

### Referencias

- Smucker, M. D., Allan, J., y Carterette, B. (2007), [A Comparison of Statistical Significance Tests for Information Retrieval Evaluation](https://maroo.cs.umass.edu/pdf/IR-591.pdf). La elección del contraste debe corresponder a la comparación pareada; el resultado de ese trabajo no sustituye las pruebas sobre nuestros datos.
- Scikit-learn, [Cohen kappa score](https://scikit-learn.org/stable/modules/generated/sklearn.metrics.cohen_kappa_score.html), definición de acuerdo y opciones de ponderación.
- RAGAS, [Context Recall](https://docs.ragas.io/en/stable/concepts/metrics/available_metrics/context_recall/) y [Factual Correctness](https://docs.ragas.io/en/stable/concepts/metrics/available_metrics/factual_correctness/), métricas basadas en referencia.

## Alcance y limitaciones

### Respuesta general

La observación principal es válida: el laboratorio ayuda a explorar una consulta, pero eso no acredita por sí solo un experimento completo. Existen además evaluaciones por lote persistidas, que no estaban contempladas en una revisión exclusiva del componente. Esa evidencia corrige algunas descripciones del estado actual, aunque no resuelve la falta de test independiente y doble anotación.

Este documento conserva el alcance y la fecha de su estudio de origen. Las instrucciones, propuestas y plantillas no prueban que la tarea haya sido realizada. Los resultados históricos no sustituyen el test prospectivo pendiente ni una revisión humana independiente.

### 6. Amenazas a la validez

| Tipo       | Amenaza observada                                                     | Consecuencia y mitigación                                                                               |
| ---------- | --------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------- |
| Interna    | Consultas empleadas para ajustar y para reportar                      | Optimismo de selección; reservar nuevas familias de preguntas y congelar configuración antes del test   |
| Interna    | Pool derivado de dos recuperadores y profundidad limitada             | Relevantes fuera del pool; ampliar profundidad y corridas, distinguir no juzgado y medir cobertura      |
| Interna    | Juicios originados en el asistente, sin dos anotadores independientes | Error de etiquetas no cuantificado; doble anotación ciega, kappa y adjudicación conservando originales  |
| Interna    | LLM no determinista y fallos que pueden depender de dificultad        | Ranking y respuesta variables; repeticiones, variación por consulta y reporte de fallos/fallback        |
| Interna    | Paráfrasis y preguntas de una misma API relacionadas                  | Incertidumbre subestimada si se suponen independientes; agrupación por familia y sensibilidad adicional |
| Externa    | Ocho APIs, versiones congeladas y preguntas técnicas construidas      | No generaliza a todo CAMARA, otros idiomas, operadores, datos en vivo ni preguntas reales de usuarios   |
| Externa    | Historial vacío y una configuración de modelos/proveedores            | No describe todavía chat conversacional ni cambios futuros de modelo                                    |
| Constructo | Recall e ideal de nDCG basados en relevantes conocidos                | No prueban recuperación de todos los relevantes existentes                                              |
| Constructo | Faithfulness sin referencia y validación numérica de citas            | Respaldo global no equivale a corrección completa ni respaldo de la cita concreta                       |
| Constructo | ContextRecall de RAGAS frente a Recall@k de chunks                    | Unidades y denominadores distintos; nombrarlos y reportarlos por separado                               |
| Constructo | Exclusión de consultas sin respuesta de ranking                       | Correcta bajo la política declarada, pero debe acompañarse de abstención y falsas abstenciones          |
| Constructo | Significación estadística en una muestra usada para desarrollar       | No equivale a utilidad práctica, causalidad ni validación confirmatoria                                 |

### Qué puede responderse ahora

Se incorporaron guía escrita, ampliación del pool piloto y estadísticas reproducibles con IC, tests pareados, Holm y efectos. La evaluación ya está persistida fuera del navegador. Se reconoce explícitamente que el conjunto actual es desarrollo y que el estudio no cumple todavía doble anotación, test reservado, repeticiones completas, calibración humana ni conversaciones ejecutadas.

La propuesta de estudio futura tiene diseño concreto y separa lo que requiere participación de anotadores. No se presenta una planificación como si fueran seis entregables terminados.

No corresponde afirmar que el criterio está cerrado: faltan un conjunto nuevo realmente construido y revisado, dos anotadores independientes, repeticiones sistemáticas, calibración humana de jueces y conversaciones ejecutadas. Los documentos que proponen esos pasos no se presentan como resultados obtenidos.

Esto añade análisis estadístico, pero **no convierte el conjunto usado para desarrollar en test independiente**. Los intervalos dependen de la distribución empírica de estas preguntas y de juicios congelados. No incorporan incertidumbre por anotación, selección de preguntas, ajuste de hiperparámetros, variación del LLM o APIs no observadas. Los grupos conocidos tampoco garantizan independencia total.

Para métricas en el borde, como HitRate=1 en todas las consultas de un método, un bootstrap empírico puede producir un intervalo degenerado: no significa certeza de éxito poblacional.

Las herramientas de revisión se describen en el [catálogo de entrega](../README.md#herramientas-de-revisión).
