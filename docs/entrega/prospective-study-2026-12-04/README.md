# Estudio prospectivo CAMARA — 4 de diciembre de 2026

Versión editorial en español. [Original preservado](../../../evaluation/prospective-study-2026-12-04/README.md).
Estado: **resultados actuales de desarrollo; test congelado, pendiente de juicios**.
Los comandos se ejecutan desde la raíz del repositorio.

## Objetivo y método

Comparar BM25, recuperación semántica, híbrida y reranking en ocho APIs,
seleccionar configuraciones usando desarrollo y reservar preguntas para test.
El corpus tiene 41 combinaciones API–versión y 589 chunks. La recuperación densa
es coseno exacto local sobre vectores normalizados L2 de 768 dimensiones de
`text-embedding-3-small`. No se aplicaron filtros automáticos de API/versión;
los juicios sí exigen respetar el alcance de cada pregunta.

El banco contiene 120 necesidades con textos españoles e ingleses emparejados:
40 dev y 80 propuestas test. La revisión del usuario corresponde al español y
sus referencias propuestas; la equivalencia de las traducciones sigue sin
validación humana independiente. Ocho propuestas respondibles de test fueron
excluidas antes de recoger rankings porque nombres de componentes o reglas del
YAML fuente no estaban presentes en los chunks indexados. Quedaron 72 consultas:
56 propuestas respondibles y 16 negativas.

Dev contiene 32 necesidades respondibles y ocho negativas. A registra 1.733 pares
y B registra 377 pares de ocho necesidades (20% de dev). Los grados son 0
irrelevante, 1 parcial y 2 evidencia directa para al menos un componente pedido.
Un desconocido no se convierte en cero. La consulta de recuperación es el inglés
congelado; no se ejecuta la reescritura dinámica del chat.

## Resultados de desarrollo condicionados al éxito del reranker

La comparación común usa **31 necesidades respondibles**, agrupadas en diez
familias, con BM25 1,5/0,75 y RRF60. Un fallo del reranker excluye una de las 32
de los cuatro métodos; se conservan aparte los denominadores por método
disponible. Las ocho negativas son N/A en las medias de ranking.

| Método              |    P@5 |    R@5 |  Hit@5 | MRR@10 | MAP@10 | nDCG@10 |
| ------------------- | -----: | -----: | -----: | -----: | -----: | ------: |
| BM25                | 0,2258 | 0,6435 | 0,8387 | 0,5823 | 0,4463 |  0,5483 |
| Semántica           | 0,1613 | 0,5108 | 0,6452 | 0,4049 | 0,3515 |  0,4493 |
| Híbrida             | 0,2323 | 0,6597 | 0,8710 | 0,6382 | 0,5019 |  0,6034 |
| Híbrida + reranking | 0,3806 | 0,9306 | 1,0000 | 0,9839 | 0,9081 |  0,9145 |

Hay 69 pares positivos en dev. Los techos macro P@5 según los positivos conocidos
son 0,43125 sobre 32 necesidades y 0,43226 sobre las 31 comunes; no son techos de
todo el corpus. AP divide por todos los relevantes conocidos y MAP promedia AP
entre consultas; nDCG usa ganancia `2^grado−1`.

Los [intervalos](../../../evaluation/prospective-study-2026-12-04/dev/means-confidence-intervals.csv)
usan 20.000 remuestreos de familias y medias ponderadas por consulta. Las
[comparaciones pareadas](../../../evaluation/prospective-study-2026-12-04/dev/paired-comparisons.csv)
usan cambios de signo exactos por familia, Holm entre seis pares por métrica y
un ajuste conservador entre las 36 comparaciones.

Reranking–híbrida: +0,3110, IC95% individual [0,2055; 0,3701], p Holm-seis=0,02344
y Holm-36=0,14063. Híbrida–BM25: +0,0551, IC95% [−0,0502; 0,2327],
p Holm-seis=0,60547. Son deltas calculados antes de redondear y comparaciones
exploratorias; no prueban superioridad en un test independiente ni equivalencia.

## Análisis de sensibilidad con fallback híbrido

La comparación inicial excluyó de todos los métodos una consulta en la que falló el reranker. Esta selección condiciona el resultado al éxito del componente y sobreestima la ventaja operativa observada. Al incorporar el fallback híbrido previsto por la aplicación, nDCG@10 resulta 0,9117 para híbrida con reranking frente a 0,6104 para híbrida, sobre 32 consultas respondibles. La diferencia es +0,3013. El análisis de 31 consultas se conserva como resultado condicionado al reranking exitoso.

| Método                         |    P@5 |    R@5 |  Hit@5 | MRR@10 | MAP@10 | nDCG@10 |
| ------------------------------ | -----: | -----: | -----: | -----: | -----: | ------: |
| BM25                           | 0,2188 | 0,6234 | 0,8125 | 0,5672 | 0,4339 |  0,5386 |
| Semántica                      | 0,1562 | 0,4948 | 0,6250 | 0,3974 | 0,3431 |  0,4384 |
| Híbrida                        | 0,2313 | 0,6547 | 0,8750 | 0,6495 | 0,5018 |  0,6104 |
| Híbrida + reranking (fallback) | 0,3750 | 0,9172 | 1,0000 | 0,9844 | 0,8953 |  0,9117 |

El cálculo reutiliza las métricas de las 32 consultas de
[dev/per-query.csv](../../../evaluation/prospective-study-2026-12-04/dev/per-query.csv).
Para `aligned-v2-location-verification-point_fact-01`, registrada en
[excluded-runs.csv](../../../evaluation/prospective-study-2026-12-04/dev/excluded-runs.csv),
se asigna al sistema con reranking el ranking híbrido conservado, conforme al
[fallback de la aplicación](../../../src/lib/retrieval.ts). No se repitieron
llamadas ni se modificaron rankings o juicios originales. El fallo corresponde
a 1/32 consultas respondibles (3,125%). Los intervalos y contrastes anteriores
corresponden exclusivamente a las 31 consultas; no se han recalculado para
este análisis de sensibilidad.

## Procedencia de la anotación

El responsable declaró dos anotadores humanos independientes, representados por
`humano-A`/`humano-B`, después de corregir identificadores de autor. La corrección
conserva metadatos originales; grados, fechas y comentarios no cambiaron. Se trata
de procedencia declarada, sin auditoría independiente de identidades.

Kappa ponderado=1,00 y acuerdo exacto=100% sobre 377 pares de ocho necesidades.
La matriz es `[[359,0,0],[0,8,0],[0,0,10]]`. El predominio de ceros y la unidad
de muestreo importan: no son 377 necesidades independientes. El acuerdo no
demuestra corrección ni exhaustividad de los juicios.

El snapshot numérico precede a la confirmación de independencia y conserva sus
campos históricos pendientes. Leerlo junto a la
[confirmación posterior](../../../evaluation/prospective-study-2026-12-04/annotation-independence-confirmation.json)
y el [estado actual](../../../evaluation/prospective-study-2026-12-04/dev/current-annotation-status.json).
Dos declaraciones fueron redactadas para quitar citas privadas de conversaciones;
la [traza de autoría](../../../evaluation/prospective-study-2026-12-04/authorship-trace-verification.json)
conserva hashes originales y alcance de la redacción. Los bytes privados no se
reproducen; se verifican los campos no privados retenidos. La procedencia de la anotación se documenta en los registros enlazados.

## Calibración y test congelado

La [grilla completa](../../../evaluation/prospective-study-2026-12-04/dev/parameter-grid.csv)
evalúa 12 configuraciones BM25 y 36 híbridas solo en las 32 respondibles dev.

| Sistema            | Candidato elegido    | nDCG@10 dev | Baseline sobre las mismas 32 |
| ------------------ | -------------------- | ----------: | ---------------------------: |
| BM25 independiente | k1=0,9; b=0,5        |      0,5503 |                       0,5386 |
| Híbrida            | k1=0,9; b=0,3; RRF60 |      0,6325 |                       0,6104 |

La selección independiente de b implica que no es una ablación exclusiva de la
fusión con componente léxico idéntico. El reranker del test reordena los primeros
30 candidatos de la híbrida seleccionada y devuelve diez. El reranking de la
tabla dev usó candidatos baseline: no se atribuye una mejora ajustada no medida.

El [registro de selección](../../../evaluation/prospective-study-2026-12-04/test/selection-record.json),
la [configuración](../../../evaluation/prospective-study-2026-12-04/test/selected-config.json),
las [consultas](../../../evaluation/prospective-study-2026-12-04/test/test-queries.json)
y el [congelamiento previo](../../../evaluation/prospective-study-2026-12-04/test/freeze-manifest.json)
conservan sus bytes. Completaron los 72 rerankings, sin recoger variantes de
parámetros sobre test. Los 3.201 pares A y 782 pares B de 16 necesidades están
sin graduar. La muestra B cubre 22,22% del test, dos necesidades por API.

## Revisión y análisis offline

Con Python 3.12 y las dependencias declaradas, sin credenciales ni modelos:

```sh
.venv/bin/python evaluation/prospective-study-2026-12-04/review.py verify
.venv/bin/python -m unittest discover -s evaluation/prospective-study-2026-12-04 -p test_review.py
```

El verificador comprueba hashes, seis métricas e intervalos dev, las 48 celdas
de calibración, acuerdo y entradas congeladas del test. Para preparar paquetes
en blanco en una ubicación nueva:

```sh
.venv/bin/python evaluation/prospective-study-2026-12-04/review.py materialize-annotations --output artifacts/test-annotation-packets
```

Entregar a cada persona solo su paquete: preguntas, chunks y CSV con grado,
autor y fecha vacíos. No mostrar rankings, referencias, etiquetas previas ni las
de otra persona. Conservar originales y calcular acuerdo antes de adjudicar;
ver [política de anotación](ANNOTATION.md). Una vez terminada la anotación:

```sh
.venv/bin/python evaluation/prospective-study-2026-12-04/review.py analyze-test --a artifacts/test-annotation-packets/anotador-A/anotaciones-A-test.csv --b artifacts/test-annotation-packets/anotador-B/anotaciones-B-test.csv --output artifacts/prospective-test-results
```

El analizador bloquea grados/autores/fechas faltantes, pares cambiados,
desacuerdos no resueltos y conflictos de respondibilidad. Produce seis métricas,
intervalos por familias, tests pareados, Holm, efectos, estratos e informe.
Su modo de etiquetas propuestas por asistente es exclusivamente exploratorio.
El test requiere su propia declaración de trabajo ciego e independiente.

## Alcance y limitaciones

**Dependencia de la construcción del banco respecto de IA.** Las 120 necesidades de información y sus referencias iniciales fueron propuestas con asistencia de IA. Aunque el reranker recibe únicamente la pregunta y los documentos candidatos, esta procedencia puede favorecer formulaciones y patrones de evidencia afines a los modelos de lenguaje. La revisión humana del banco y la anotación independiente declarada reducen la dependencia de las referencias propuestas, pero no garantizan representatividad respecto de consultas reales. Por ello, la ventaja observada se interpreta dentro de este banco. Evaluar su generalización requiere un conjunto adicional de necesidades formuladas de manera independiente.

El test aún no es un benchmark humano completado. Diez familias dev limitan la
potencia y generalización; los positivos conocidos no agotan la relevancia del
corpus. Las traducciones inglesas y los jueces requieren validación independiente.
Este estudio de recuperación no midió generación, respaldo semántico de citas ni
abstención extremo a extremo.

Los [tiempos y costos](../../../evaluation/prospective-study-2026-12-04/test/latency-cost-summary.json)
corresponden a recuperación local y llamadas a proveedores, con dos llamadas de
reranking concurrentes; no son latencias Supabase/Vercel. Se conserva uso de
embeddings y costo reportado del reranker. Precios faltantes de embeddings,
traducción e infraestructura y totales monetarios permanecen null.

El [manifiesto original](../../../evaluation/prospective-study-2026-12-04/publication-manifest.json)
y `source-map.json` trazan entradas y código. `recorded-code/` es procedencia,
no un punto de ejecución para revisar resultados: algunos colectores requieren
rutas y cachés excluidas. Se reutiliza el corpus canónico ya publicado. No se
incluyen credenciales, cachés privadas, vectores, notas personales ni duplicados.
La reconstrucción offline de métricas no reproduce todas las llamadas originales.
Ver [alcance de publicación](PUBLICATION.md).
