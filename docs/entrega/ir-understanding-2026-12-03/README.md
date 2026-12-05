# Evidencia para el criterio de comprensión de recuperación

Versión editorial en español. [Original preservado](../../../evaluation/ir-understanding-2026-12-03/README.md) · [Índice de entrega](../README.md).
Estado: **Evidencia histórica o auxiliar del 3 de diciembre de 2026**. Las propuestas y pendientes históricos se leen con su fecha;
los resultados actuales están en el estudio prospectivo. Los comandos y rutas
en código se interpretan desde la raíz del repositorio.

## Objetivo

Medir tokenización, stemming, stopwords, planes de búsqueda densa y cobertura del pool.

## Método y muestra

Factorial léxico sobre las mismas 16 necesidades respondibles históricas; 59 casos SQL y probes ANN se informan por condición. La tabla de cuatro métodos usa sus rankings originales.

## Resultados y evidencia

Estudio exploratorio del 3 de diciembre de 2026. Los experimentos son locales. No se modificaron el índice publicado, los parámetros de la aplicación ni las evaluaciones históricas.

### 1. Parámetros: el barrido ya está hecho

Se probaron las 12 parejas de BM25 y las 36 combinaciones híbridas solicitadas, seleccionando por nDCG@10. El [informe del barrido](../parameter-sweep-2026-12-03/README.md) conserva la grilla completa, las seis métricas y la comparación con fusión lineal normalizada.

| Condición en inglés      |  k1 |    b | k_RRF | nDCG@10 |
| ------------------------ | --: | ---: | ----: | ------: |
| BM25 original            | 1,5 | 0,75 |     — |  0,5797 |
| BM25 óptimo de la grilla | 0,9 |  0,5 |     — |  0,6099 |
| Híbrida original         | 1,5 | 0,75 |    60 |  0,6304 |
| Híbrida óptima conjunta  | 0,9 |  0,3 |    30 |  0,6869 |

k1 controla la saturación de frecuencia; b, la normalización por longitud; k_RRF, el contraste entre primeras posiciones y consenso. La mejor pareja de BM25 independiente no coincide necesariamente con la mejor para la fusión. La diferencia entre k_RRF=30 y 60 en la pareja híbrida ganadora es de solo 0,000639: es una preferencia observada, no una ventaja general demostrada.

RRF combina posiciones, evitando calibrar las escalas distintas de BM25 y coseno. Una combinación lineal normalizada es válida y se midió: su mejor nDCG en inglés fue 0,6794 frente a 0,6869 de RRF; en español ganó la lineal. La diferencia de escalas justifica evitar la suma directa de puntajes originales; no demuestra que RRF siempre gane a una suma normalizada.

### 2. Tokenización, stemming y stopwords

Se implementó un índice experimental que conserva el identificador completo y añade sus partes, separando antes de convertir a minúsculas:

```text
phoneNumber        → phonenumber, phone, number
check_sim_swap     → check_sim_swap, check, sim, swap
HTTPResponse       → httpresponse, http, response
```

El mismo análisis se aplica a documentos y consultas. Las palabras simples se emiten una vez por aparición. El stemming inglés usa Snowball 3.0.1; en el modo expandido, se conserva sin stemming el identificador compuesto completo y se aplica stemming a sus partes y a las palabras simples. Por ejemplo, `phoneNumbers` conserva `phonenumbers` y agrega `phone`, `number`.

La longitud de BM25 se recalcula en tokens emitidos por cada variante, incluidos completos y partes. La expansión lleva la longitud media de 186,38 a 221,69 tokens: no es solamente una expansión de la consulta sobre el índice anterior. También cambian frecuencias documentales y normalización.

Se cruzaron tres factores: tokenizador original/expandido, stemming apagado/encendido y stopwords apagadas/encendidas. La eliminación de stopwords se aplica solo a la consulta, como el flag actual, usando exactamente la lista conservadora de 11 palabras del proyecto. No es una comparación de todas las listas posibles de stopwords. Los embeddings y candidatos semánticos permanecen fijos.

#### Antes y después, manteniendo k1=1,5 y b=0,75

Promedios sobre las mismas 16 consultas respondibles en inglés:

| Variante BM25                            | nDCG@10 | Recall@10 |
| ---------------------------------------- | ------: | --------: |
| Original                                 |  0,5797 |    0,7104 |
| Original + stopwords                     |  0,5329 |    0,7104 |
| Original + stemming                      |  0,6032 |    0,7604 |
| Original + stemming + stopwords          |  0,5804 |    0,7604 |
| Completo y partes                        |  0,5359 |    0,6896 |
| Completo y partes + stopwords            |  0,5412 |    0,7208 |
| Completo y partes + stemming             |  0,5910 |    0,7917 |
| Completo y partes + stemming + stopwords |  0,5891 |    0,7917 |

La expansión resuelve la falta de coincidencia léxica de “phone number” con `phoneNumber`, pero por sí sola empeora el promedio. Agregar tokens también puede introducir coincidencias menos específicas y modificar el orden por frecuencia y longitud; no se atribuye la caída a una única causa sin una ablación adicional.

Hay mejoras y pérdidas concretas. En s07, la expansión sin stemming pasa de nDCG=0 a 0,3558 y Recall@10=0 a 0,5; en s08 pasa de nDCG=0,2943 a 0 y Recall@10=0,5 a 0. Estas diferencias impiden presentar la expansión como una mejora automática.

#### Sensibilidad con la pareja BM25 previamente ajustada

Sin volver a ajustar parámetros para cada tokenizador, se repitió el factorial con k1=0,9 y b=0,5:

| Variante BM25                            | nDCG@10 | Recall@10 |
| ---------------------------------------- | ------: | --------: |
| Original                                 |  0,6099 |    0,7604 |
| Solo stemming                            |  0,6570 |    0,7396 |
| Completo y partes, sin stemming          |  0,6041 |    0,7604 |
| Completo y partes + stemming             |  0,6789 |    0,8333 |
| Completo y partes + stemming + stopwords |  0,6482 |    0,8333 |

La combinación de expansión y stemming es una candidata para validación posterior. Es una comparación dentro de la misma pareja de parámetros; no hay que atribuir toda la diferencia frente al BM25 original a la tokenización mezclando condiciones. Tampoco se probó toda la grilla de parámetros nuevamente con cada tokenizador.

La recomendación para el flag actual sigue siendo dejarlo apagado en la condición original: su efecto negativo ya figuraba en el [experimento anterior de stopwords](../../../evaluation/selected-2026-11-29-stopwords-v4/comparativa.csv) y esta reproducción local coincide. El efecto depende del resto del análisis: con la pareja ajustada y stemming sin expansión, por ejemplo, activar stopwords mejora ligeramente nDCG. No se concluye que eliminar stopwords siempre perjudique.

Los [resultados completos](../../../evaluation/ir-understanding-2026-12-03/tokenization-summary.csv) incluyen P@5, Recall@5, HitRate@5, MRR@10, MAP@10, nDCG@10 y Recall@10 para ambos idiomas y para BM25 y RRF. Se calculan 64 filas agregadas y 1.280 filas por consulta. RRF mantiene k=60 con parámetros originales y k=30 en la sensibilidad ajustada. El reranker no se volvió a ejecutar, por lo que no hay resultados nuevos de reranking atribuibles a la tokenización.

### 3. HNSW frente a búsqueda exacta

La base tiene pgvector **0.8.2**, ef_search=40 e iterative_scan=off. La tabla contiene 1.489 chunks distribuidos entre tres snapshots; el snapshot evaluado tiene 589. El índice HNSW abarca la tabla completa: los otros snapshots importan al recorrerlo y luego filtrar.

Se probaron 59 casos: 20 consultas con filtro de snapshot, 19 con API y 20 con API+versión. Las versiones de consultas comparativas se probaron por separado; no se inventó un filtro para una API ausente del corpus. Se reutilizaron los embeddings congelados. Toda la recolección ocurrió en transacciones REPEATABLE READ READ ONLY y los ajustes fueron SET LOCAL, sin cambios persistentes.

**El cuerpo de la función real no utilizó HNSW en los casos medidos.** Se inspeccionó el cuerpo SQL completo de `ck_search_dense`, incluida su proyección de contenido y desempate por id, y se ejecutó la función real mediante la conexión SQL de solo lectura del estudio. Los 59 planes del cuerpo eligieron filtrado por índice de metadatos y ordenación exacta; los 59 rankings de la función coincidieron con la referencia exacta. Tener un índice HNSW creado no equivale a usarlo en una consulta. No se inspeccionó el plan interno de cada petición HTTP de usuarios autenticados: su contexto de permisos y planificación puede diferir del de esta conexión SQL.

Para medir el límite de ANN, se forzó adicionalmente el índice HNSW con ordenación nativa por distancia. Esto se distingue de la función real, que ordena por distancia e id. La referencia exacta deshabilita indexscan de modo local y conserva filtros y desempate. Las consultas de sondeo proyectan id y distancia; sus tiempos no se confunden con los de la función completa.

El recall de vecinos se define como |ANN_top-k ∩ exact_top-k| / min(k, chunks elegibles). Es una métrica de fidelidad del índice aproximado, independiente de los juicios de relevancia. Cuando hay menos de 50 chunks elegibles, el denominador es la cantidad disponible. Se registra también una variante tolerante a empates en distancia; no cambió los promedios mostrados.

| Configuración                                | Snapshot: recall ANN@50 | API: recall ANN@50 | API+versión: recall ANN@50 |
| -------------------------------------------- | ----------------------: | -----------------: | -------------------------: |
| Plan por defecto del sondeo                  |                  1,0000 |             1,0000 |                     1,0000 |
| HNSW forzado, ef=40                          |                  0,5510 |             0,5874 |                     0,4396 |
| HNSW forzado, ef=100                         |                  0,9790 |             0,9926 |                     0,8225 |
| HNSW forzado, ef=200                         |                  1,0000 |             1,0000 |                     0,9633 |
| HNSW forzado, ef=100, iterative=strict_order |                  0,9850 |             1,0000 |                     1,0000 |

Con ef=40, el HNSW forzado devolvió menos resultados de los esperados en 20/20 casos de snapshot, 17/19 de API y 18/20 de API+versión. Con ef=200 todavía hubo seis listas incompletas para API+versión. La búsqueda iterativa con ef=100 completó todas las listas, pero el recall de vecinos de snapshot siguió siendo 0,985: completar la cantidad solicitada no garantiza recuperar exactamente los mejores vecinos.

La ordenación `strict_order` ordena correctamente los candidatos encontrados por distancia; no convierte HNSW en búsqueda exacta.

#### Decisión para este corpus

Se justifica conservar la búsqueda exacta sobre el conjunto filtrado actual. La mediana de ejecución del cuerpo completo fue 4,7835 ms para snapshot, 0,791 ms para API y 0,2115 ms para API+versión. Son tiempos del servidor de una ejecución por caso, con calentamiento y carga no controlados, no una prueba de latencia extremo a extremo ni una comparación estadística de rendimiento.

El plan elegido automáticamente puede cambiar con el volumen, las estadísticas y la configuración. Por eso, esta medición justifica la operación actual y debe repetirse al crecer el corpus. Si se adopta ANN, hay que medir nuevamente ef_search y búsqueda iterativa contra la referencia exacta; no basta con fijar ef_search por encima de 50.

Archivos: [resumen ANN](../../../evaluation/ir-understanding-2026-12-03/ann-summary.csv), [cada caso](../../../evaluation/ir-understanding-2026-12-03/ann-per-query.csv), [planes y rankings de los sondeos](../../../evaluation/ir-understanding-2026-12-03/ann-raw.json), [entorno](../../../evaluation/ir-understanding-2026-12-03/ann-environment.json), [planes del cuerpo completo y resultados de la función real](../../../evaluation/ir-understanding-2026-12-03/live-function-plans.json).

### 4. Pooling y juicios incompletos

#### Párrafo para el informe

Para auditar la evaluación se reconstruyó, para cada consulta, un pool formado por la unión sin duplicados de los primeros 10 chunks de BM25, búsqueda semántica, híbrida y híbrida con reranking. Se conservó qué método aportó cada chunk y se aplicaron los mismos juicios de relevancia a todos los métodos. El pool se reconstruyó después de la anotación original: no se afirma que el experimento inicial haya seguido prospectivamente un protocolo de pooling. Los juicios disponibles combinan revisión del contenido y exclusión por API o versión; no garantizan haber identificado todos los chunks relevantes. Recall y el ideal de nDCG se calculan respecto de los relevantes conocidos. Una evaluación ampliada debe conservar la diferencia entre un chunk no juzgado y uno juzgado irrelevante, y puede complementar las métricas convencionales con bpref o con listas condensadas, explicitando sus límites.

#### Evidencia y límites de la cobertura

| Pool reconstruido | Pares consulta–chunk | Relevantes conocidos incluidos | Relevantes conocidos totales |
| ----------------- | -------------------: | -----------------------------: | ---------------------------: |
| Español           |                  399 |                             28 |                           32 |
| Inglés            |                  388 |                             30 |                           32 |

Los qrels contienen formalmente un grado para los 589 chunks de cada una de las 20 consultas (11.780 pares): 11.465 ceros por exclusión de alcance, 283 ceros por revisión de contenido y 32 positivos. Esa completitud del archivo no equivale a una revisión semántica exhaustiva e independiente. Los 32 positivos y los cuatro casos sin respuesta fueron confirmados por el usuario; no se certificó una revisión individual de todos los ceros.

No se recortaron los qrels a los positivos presentes en el pool: hay cuatro positivos conocidos fuera del pool español y dos fuera del inglés. Quitarlos reduciría artificialmente el denominador de Recall y podría alterar el ideal de nDCG. Cada idioma usa exactamente los mismos juicios originales.

Se entregan un [pool con procedencia y grados existentes](../../../evaluation/ir-understanding-2026-12-03/pool-audit.json), su [cobertura por consulta](../../../evaluation/ir-understanding-2026-12-03/pool-coverage.csv) y una [cola de revisión ciega](../../../evaluation/ir-understanding-2026-12-03/pool-blind-review.json), que oculta método, posición y grado y usa un orden reproducible. Esto prepara una revisión del pool; no inventa anotaciones nuevas ni convierte los negativos existentes en confirmaciones independientes.

**bpref** evalúa preferencias entre relevantes y no relevantes juzgados, ignorando los no juzgados. No permite recuperar relevantes desconocidos ni corrige automáticamente sesgos del pool. Las **listas condensadas** eliminan los no juzgados antes de recalcular métricas; por eso promueven posiciones y cambian el significado del corte. También pueden favorecer sistemas que no contribuyeron al pool. No se calculan como si los ceros actuales fueran desconocidos: hace falta primero registrar de forma válida el estado de juicio; alterar etiquetas solo para obtener otra métrica sería incorrecto.

#### MAP es un promedio entre consultas

AP@10(q) suma Precision@r en los rangos relevantes hasta 10 y divide por la cantidad total de relevantes conocidos de q. **MAP@10 = Σ AP@10(q) / número de consultas evaluables.** No es el AP de una sola consulta. Se conserva el denominador total de relevantes, aunque alguno quede fuera del top 10.

La política original excluye las cuatro consultas sin relevantes conocidos, cuyo AP se considera indefinido: el promedio principal usa las 16 respondibles. Para transparentar otra convención posible, también se informa el promedio sobre 20 asignando AP=0 a esas cuatro, sin mezclarlo con la columna principal:

| Método, inglés original | MAP@10 sobre 16 | Promedio sobre 20 si las cuatro sin respuesta valen 0 |
| ----------------------- | --------------: | ----------------------------------------------------: |
| BM25                    |          0,4410 |                                                0,3528 |
| Semántica               |          0,3497 |                                                0,2797 |
| Híbrida                 |          0,4707 |                                                0,3765 |
| Híbrida + reranking     |          0,9128 |                                                0,7303 |

El [archivo de agregación](../../../evaluation/ir-understanding-2026-12-03/map-aggregation.csv) conserva ambos idiomas. No se modificó la política de los resultados históricos.

### 5. Ponderación de campos: discusión opcional

Las claves repetidas del envoltorio YAML, como `api`, `kind` y `data`, cuentan como tokens en el índice actual. Una extensión a evaluar sería BM25F, con estadísticas y normalización por campo y pesos distintos para título, path e información descriptiva. Otra ablación sería excluir solo claves estructurales del envoltorio al construir el texto indexable, manteniendo el YAML íntegro como evidencia.

### Tabla comparativa de referencia: los cuatro métodos

Resultados históricos en inglés, misma condición original, sin mezclarlos con los experimentos nuevos:

| Método              | nDCG@10 | Recall@10 | MAP@10 |
| ------------------- | ------: | --------: | -----: |
| BM25                |  0,5797 |    0,7104 | 0,4410 |
| Semántica           |  0,4975 |    0,8271 | 0,3497 |
| Híbrida             |  0,6304 |    0,8917 | 0,4707 |
| Híbrida + reranking |  0,9730 |    0,9375 | 0,9128 |

### Reproducir

Desde la raíz, con el corpus y los archivos privados ya presentes:

```bash
.venv/bin/python -m pip install --no-cache-dir --target /tmp/camara-ir-study-deps -r evaluation/ir-understanding-2026-12-03/requirements.txt
.venv/bin/python evaluation/ir-understanding-2026-12-03/tokenization.py
.venv/bin/python evaluation/ir-understanding-2026-12-03/pooling.py
.venv/bin/python evaluation/ir-understanding-2026-12-03/ann.py
.venv/bin/python -m unittest discover -s tests_python -v
```

Los tres análisis anteriores usan entradas congeladas, sin nuevas llamadas externas. Para volver a medir la base en modo de solo lectura se puede ejecutar `ann.py --collect` y `live_function.py`, que requieren `DATABASE_URL` local. Esas recolecciones nuevas pueden producir tiempos y planes distintos; se deben archivar como otra ejecución en lugar de reemplazar sin registro la evidencia de este estudio.

Se conserva el [protocolo previo a las mediciones](protocol.md). El barrido de parámetros no se repite dentro de este experimento y los valores candidatos no se aplicaron a producción.

### Fuentes

- [pgvector: HNSW, filtrado, búsqueda iterativa y referencia exacta](https://github.com/pgvector/pgvector). La documentación describe el filtrado posterior al recorrido y las opciones disponibles desde 0.8.0.
- [Supabase: HNSW indexes](https://supabase.com/docs/guides/ai/vector-indexes/hnsw-indexes).
- [Snowball: algoritmo inglés](https://snowballstem.org/algorithms/english/stemmer.html) y [paquete 3.0.1](https://pypi.org/project/snowballstemmer/3.0.1/).
- Buckley y Voorhees (2004), [Retrieval Evaluation with Incomplete Information](https://www.nist.gov/publications/retrieval-evaluation-incomplete-information), sobre bpref y juicios incompletos.
- Sakai (2013), [The Unreusability of Diversified Search Test Collections](https://research.nii.ac.jp/ntcir/workshop/OnlineProceedings10/pdf/EVIA/01-EVIA2013-SakaiT.pdf), discusión de pooling, no contribuyentes y límites de listas condensadas. Sus resultados de diversidad no se extrapolan como resultados experimentales sobre CAMARA.

## Alcance y limitaciones

El estudio es exploratorio y reutiliza consultas de desarrollo, con paráfrasis relacionadas y juicios históricos de origen asistente. La completitud formal de los qrels no acredita revisión semántica independiente. Los planes SQL medidos no representan necesariamente las peticiones HTTP autenticadas. No se integraron variantes ni se ejecutaron nuevos jueces o rerankings.

Los resultados de tokenización y ajuste se informan en sus propias tablas. No se ejecutaron generación, reranking ni jueces nuevos para este estudio. Todas las mejoras son exploratorias sobre consultas previamente utilizadas, con paráfrasis relacionadas y sin validación reservada.

No se deben eliminar indiscriminadamente todas las claves YAML: nombres como `phoneNumber`, `required`, `minimum` y `format` forman parte del contrato consultado. Ponderar campos o limpiar envoltorios también requiere medición; no se presenta aquí como una mejora comprobada ni como BM25F implementado.

Al incorporar métodos nuevos, conviene ampliar el pool con sus candidatos y revisar antes de atribuir las diferencias exclusivamente al algoritmo.

Las herramientas de revisión se describen en el [catálogo de entrega](../README.md#herramientas-de-revisión).
