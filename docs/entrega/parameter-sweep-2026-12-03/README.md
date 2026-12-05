# Calibración exploratoria de BM25 y RRF

Versión editorial en español. [Original preservado](../../../evaluation/parameter-sweep-2026-12-03/README.md) · [Índice de entrega](../README.md).
Estado: **Evidencia histórica o auxiliar del 3 de diciembre de 2026**. Las propuestas y pendientes históricos se leen con su fecha;
los resultados actuales están en el estudio prospectivo. Los comandos y rutas
en código se interpretan desde la raíz del repositorio.

## Objetivo

Comparar parámetros BM25 y RRF y contrastar la fusión por posiciones con una combinación lineal normalizada.

## Método y muestra

Mismos 589 chunks y 20 necesidades históricas bilingües: medias sobre las 16 respondibles, con embeddings y candidatos semánticos congelados. No se recalculó reranking.

## Resultados y evidencia

Fecha: 3 de diciembre de 2026. Estudio local; no modifica los parámetros de la aplicación ni los resultados históricos de la presentación.

### Diseño

Se compararon los mismos 589 chunks estructurales de 41 documentos API-versión, con los mismos juicios de relevancia y las 20 consultas congeladas. La condición principal usa sus traducciones congeladas al inglés, como la búsqueda actual; el español se conserva como análisis de sensibilidad. Son dos redacciones de las mismas preguntas, no 40 observaciones independientes.

La selección maximiza el promedio de nDCG@10 en las 16 consultas con respuesta conocida. Las cuatro sin respuesta se conservan en los rankings, con métricas de relevancia indefinidas, y se excluyen del promedio. Este barrido no mide abstención. Los grados de relevancia son 0, 1 y 2; nDCG usa ganancia 2^grado−1 y descuento log2(posición+1).

- BM25: k1 ∈ {0,9; 1,2; 1,5; 2,0}, b ∈ {0,3; 0,5; 0,75}: 12 combinaciones.
- Híbrida: las 12 combinaciones anteriores × k_RRF ∈ {10; 30; 60}: 36 combinaciones.
- Cada índice aporta hasta 50 candidatos; se fusiona su unión y se evalúan los primeros 10. No se aplican filtros de API, versión ni stopwords.
- Los candidatos semánticos se obtuvieron una vez y se congelaron, junto con los embeddings de las consultas. Los barridos posteriores se ejecutan sin llamadas a servicios externos.
- Además de nDCG@10, se registran P@5, Recall@5, HitRate@5, MRR@10 y MAP@10 para cada configuración y consulta.

El protocolo inicial selecciona primero k1 y b para BM25 y después k_RRF con esa pareja fija. También informa el máximo conjunto entre las 36 configuraciones híbridas. Es importante distinguir ambos criterios: la pareja óptima para BM25 solo puede diferir de la óptima para la fusión.

Como comparación adicional se evaluó una combinación lineal con normalización min-max por consulta sobre cada lista de 50 candidatos y peso BM25 α ∈ {0; 0,25; 0,5; 0,75; 1}. Un chunk ausente aporta cero y una lista con rango de puntajes cero se normaliza a cero. Inicialmente se comparó con la pareja óptima de BM25; después se amplió exploratoriamente a las 12 parejas (60 configuraciones). No se presenta esa ampliación como un análisis preespecificado.

### Resultados principales: consultas en inglés

| Método / selección                       |  k1 |    b | k_RRF / α |  nDCG@10 |
| ---------------------------------------- | --: | ---: | --------: | -------: |
| BM25 inicial                             | 1,5 | 0,75 |         — | 0,579652 |
| BM25: mejor de 12                        | 0,9 |  0,5 |         — | 0,609898 |
| Semántica                                |   — |    — |         — | 0,497486 |
| RRF inicial                              | 1,5 | 0,75 |      k=60 | 0,630352 |
| RRF después de ajustar BM25              | 0,9 |  0,5 |      k=30 | 0,667090 |
| RRF: mejor combinación conjunta de 36    | 0,9 |  0,3 |      k=30 | 0,686851 |
| Lineal: mejor combinación conjunta de 60 | 2,0 |  0,3 |    α=0,75 | 0,679395 |

BM25 mejora 0,030245 puntos absolutos de nDCG@10 respecto del valor inicial; la mejor híbrida mejora 0,056499. Estas diferencias se calcularon sobre las consultas usadas para seleccionar los parámetros.

| Configuración                 |    P@5 | Recall@5 | HitRate@5 | MRR@10 | MAP@10 | nDCG@10 |
| ----------------------------- | -----: | -------: | --------: | -----: | -----: | ------: |
| BM25 inicial                  | 0,1500 |   0,4271 |    0,6250 | 0,5885 | 0,4410 |  0,5797 |
| BM25 ajustado                 | 0,1625 |   0,4896 |    0,6875 | 0,6024 | 0,4525 |  0,6099 |
| Semántica                     | 0,2000 |   0,5854 |    0,8125 | 0,4284 | 0,3497 |  0,4975 |
| RRF inicial                   | 0,2375 |   0,6792 |    0,9375 | 0,5792 | 0,4707 |  0,6304 |
| RRF ajustado conjuntamente    | 0,2375 |   0,7104 |    1,0000 | 0,6948 | 0,5280 |  0,6869 |
| Lineal ajustada conjuntamente | 0,2000 |   0,5958 |    0,8750 | 0,6910 | 0,5246 |  0,6794 |

No se recalculó el reranking: el estudio aísla recuperación y fusión. Sus resultados históricos no representan un reranker alimentado por esta configuración ajustada.

### Justificación de cada parámetro

**k1 controla la saturación de la frecuencia de un término.** Un valor menor reduce el beneficio adicional de repetir muchas veces el mismo término dentro de un chunk. k1=0,9 produjo el mayor nDCG@10 de BM25 y también integra la mejor configuración híbrida en inglés. Esto respalda elegirlo dentro de esta grilla y este conjunto; no demuestra por sí solo qué propiedad del corpus causó la mejora.

**b controla la normalización por longitud.** b=0 elimina esa normalización y b=1 la aplica completamente. Para BM25 independiente, b=0,5 gana con nDCG@10=0,609898, frente a 0,589470 con b=0,75 y 0,571128 con b=0,3, manteniendo k1=0,9. Para maximizar el resultado final híbrido, la mejor pareja es k1=0,9 y b=0,3. La fusión aprovecha la complementariedad de los rankings: no necesariamente premia el mejor BM25 aislado.

**k_RRF regula cuánto pesan las primeras posiciones frente al consenso entre listas.** Se utiliza score(chunk)=Σ 1/(k_RRF+posición), con posiciones desde 1. Un k menor acentúa las diferencias entre las posiciones; uno mayor las aplana. Con k1=0,9 y b=0,3:

| k_RRF |  nDCG@10 |
| ----: | -------: |
|    10 | 0,640625 |
|    30 | 0,686851 |
|    60 | 0,686213 |

k_RRF=30 es el máximo observado, pero su ventaja sobre 60 es solo 0,000639. La evidencia para preferir 30 a 60 es débil con 16 consultas; no corresponde presentar una diferencia tan pequeña como una superioridad general comprobada.

Si se desea una única configuración candidata para el sistema híbrido, corresponde **k1=0,9; b=0,3; k_RRF=30** según la optimización conjunta. Si cada método se ajusta por separado para una comparación experimental, BM25 usa **k1=0,9; b=0,5** y hay que declarar esa diferencia. Ninguna de estas recomendaciones se aplicó todavía a la aplicación.

### Por qué RRF y qué demuestra la comparación lineal

BM25 y similitud coseno tienen escalas distintas: sumar sus puntajes originales no establece una ponderación comparable. **RRF combina posiciones**, por lo que no necesita calibrar esas escalas ni elegir una función de normalización. Esa es una justificación del diseño.

Una suma de puntajes normalizados sí es una alternativa válida. Exige decidir cómo normalizar y ajustar α; min-max depende de los extremos de cada lista. RRF descarta la magnitud de los puntajes, lo que simplifica la combinación pero también pierde información. La diferencia de escalas no prueba que RRF supere una suma correctamente normalizada.

En inglés, el mejor RRF conjunto logra 0,686851 y la mejor lineal conjunta 0,679395: diferencia de 0,007456 a favor de RRF. Sin embargo, fijando la pareja óptima de BM25 (0,9; 0,5), la lineal con α=0,5 alcanza 0,674923 y supera al mejor RRF de esa pareja (0,667090). La conclusión depende del ajuste comparado.

### Sensibilidad al idioma

| Selección en español   | Parámetros           |  nDCG@10 |
| ---------------------- | -------------------- | -------: |
| BM25 inicial           | k1=1,5; b=0,75       | 0,567900 |
| BM25 óptimo            | k1=0,9; b=0,75       | 0,619957 |
| RRF inicial            | k1=1,5; b=0,75; k=60 | 0,620508 |
| RRF óptimo conjunto    | k1=1,5; b=0,3; k=30  | 0,672577 |
| Lineal óptima conjunta | k1=1,2; b=0,3; α=0,5 | 0,701372 |

En español gana la combinación lineal. Los parámetros óptimos cambian con la redacción y el idioma; el estudio no respalda afirmar que RRF sea universalmente superior.

### Reproducción y archivos

Desde la raíz del repositorio, con el entorno local existente y el caché congelado:

```bash
.venv/bin/python evaluation/parameter-sweep-2026-12-03/run.py
.venv/bin/python -m unittest tests_python.test_parameter_sweep -v
```

La reproducción usa archivos locales y no requiere credenciales ni llamadas nuevas. `--collect` solo es necesario si faltan candidatos en el caché; esa recolección sí utiliza embeddings y lectura de la base de datos.

- [grid.csv](../../../evaluation/parameter-sweep-2026-12-03/grid.csv): las 218 filas agregadas, incluidos ambos idiomas y la referencia semántica.
- [per-query.csv](../../../evaluation/parameter-sweep-2026-12-03/per-query.csv): 4.360 filas con las seis métricas por consulta y configuración.
- [selections.json](../../../evaluation/parameter-sweep-2026-12-03/selections.json): configuraciones seleccionadas y métricas completas.
- [rankings.json](../../../evaluation/parameter-sweep-2026-12-03/rankings.json): top 10 de cada consulta y configuración.
- [protocol.json](../../../evaluation/parameter-sweep-2026-12-03/protocol.json): parámetros, limitaciones y hashes de entradas y código.
- [baseline-validation.json](../../../evaluation/parameter-sweep-2026-12-03/baseline-validation.json): comparación con las evaluaciones archivadas.
- [dense-top50.json](../../../evaluation/parameter-sweep-2026-12-03/dense-top50.json): candidatos semánticos y embeddings congelados para las 40 redacciones.
- [run.py](../../../evaluation/parameter-sweep-2026-12-03/run.py): reconstrucción de BM25, barrido y comparación de fusiones.

### Referencias

Robertson y Zaragoza (2009), [The Probabilistic Relevance Framework: BM25 and Beyond](https://www.staff.city.ac.uk/~sbrp622/papers/foundations_bm25_review.pdf), explica la formulación y los parámetros de BM25.

Cormack, Clarke y Büttcher (2009), [Reciprocal Rank Fusion outperforms Condorcet and individual Rank Learning Methods](https://cormack.uwaterloo.ca/cormack/cormacksigir09-rrf.pdf), presenta la fusión basada en posiciones. El uso de k=60 en ese trabajo no sustituye el ajuste sobre este corpus.

## Alcance y limitaciones

Este documento conserva el alcance y la fecha de su estudio de origen. Las instrucciones, propuestas y plantillas no prueban que la tarea haya sido realizada. Los resultados históricos no sustituyen el test prospectivo pendiente ni una revisión humana independiente.

### Alcance y validación

Este es un ajuste exploratorio sobre consultas ya usadas durante el desarrollo, sin un conjunto reservado de validación. Incluye paráfrasis relacionadas y los juicios negativos no equivalen a una revisión exhaustiva independiente de todos los chunks. Seleccionar el máximo de muchas configuraciones puede sobreestimar la mejora. La siguiente comprobación adecuada sería congelar la configuración candidata y evaluarla en consultas nuevas, sin volver a ajustarla sobre ellas.

La reconstrucción local reproduce exactamente el nDCG inicial de BM25, semántica y RRF en ambos idiomas. Reproduce los rankings BM25 completos de 20/20 consultas en español y 18/20 en inglés; por ello no se afirma identidad de todos los rankings archivados. Los archivos históricos se mantienen intactos.

Las herramientas de revisión se describen en el [catálogo de entrega](../README.md#herramientas-de-revisión).
