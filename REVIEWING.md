# Guía de revisión de CAMARA Knowledge

El [informe vigente](docs/estudio.md) presenta los resultados y sus condiciones.
El [índice de evidencia](evaluation/README.md) permite localizar datos, protocolos,
manifiestos y antecedentes. Esta guía describe cómo comprobarlos sin nuevas llamadas.

## Verificar sin credenciales

Desde la raíz del repositorio, en POSIX con Python 3.12:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install --require-hashes -r requirements-lock.txt
.venv/bin/python -m scripts.verify_research
.venv/bin/python evaluation/prospective-study-2026-12-04/review.py verify
.venv/bin/python -m unittest discover -s evaluation/prospective-study-2026-12-04 -p test_review.py
.venv/bin/python -m scripts.audit_pooling --verify evaluation/followup-2026-12-04/pooling.json
.venv/bin/python -m scripts.evaluate_followup --output evaluation/followup-2026-12-04 --verify
.venv/bin/python -m scripts.report_followup --directory evaluation/followup-2026-12-04
.venv/bin/python -m scripts.evaluate_cross_encoder verify --output evaluation/cross-encoder-dev
.venv/bin/python -m scripts.analyze_cross_encoder_judgments --verify --output evaluation/cross-encoder-judged
.venv/bin/python -m unittest tests_python.test_parameter_sweep tests_python.test_ir_understanding tests_python.test_rag_pipeline_study tests_python.test_methodology_statistics tests_python.test_recompute_evaluation tests_python.test_stopword_evaluation
```

Estos comandos usan entradas congeladas, sin llamadas a modelos ni base de datos.
`verify_research` falla ante artefactos faltantes/cambiados, métricas distintas,
denominadores o N/A inconsistentes. Comprueba 320 pares método/consulta de cuatro
condiciones históricas. Los cambios de `.gitignore`, `README.md` y
`evaluation/README.md` se informan aparte como archivos de navegación revisables.
El manifiesto identifica la publicación anterior.

El verificador prospectivo comprueba artefactos, seis métricas e intervalos dev,
48 celdas de calibración, acuerdo y entradas congeladas del test. Los comandos
de seguimiento comprueban pool, repeticiones, fuentes, uso y resúmenes. El reporte
del seguimiento verifica por defecto; no usar `--write` sobre la evidencia publicada.

Los tests del producto son independientes:

```sh
npm ci
npm test
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 .venv/bin/python -m pytest
```

Si faltan dependencias, instalar el lock o informar que el check no se ejecutó.
Examinar los skips en un entorno mínimo. El lock fija dependencias transitivas y
hashes; Python 3.12 es el objetivo de validación. La combinación OpenTelemetry
1.46.0/FastAPI 0.165.0 reprodujo ocho fallos de servicio; el lock usa 1.46.1.
Las pruebas de navegador requieren Chromium: ver
[verificación del producto](docs/guias/operacion.md#verificación-del-producto).

## Trazar las afirmaciones

| Pregunta                      | Implementación o evidencia                                                                                                    | Condición que debe revisarse                                                         |
| ----------------------------- | ----------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------ |
| ¿Qué configuró BM25?          | SQL en `supabase/migrations/202611110001_knowledge.sql`; [contrato](config/retrieval-contract.json)                           | Producción 1,5/0,75; dev selecciona valores por sistema, todavía sin validar en test |
| ¿Se expanden identificadores? | `src/lib/bm25-query.ts`, `scripts/camara/corpus.py` y [factorial histórico](evaluation/ir-understanding-2026-12-03/README.md) | Expansión/stemming son experimentales                                                |
| ¿Se usó HNSW?                 | [59 planes SQL](evaluation/ir-understanding-2026-12-03/live-function-plans.json)                                              | Todos fueron exactos; no se inspeccionó cada plan HTTP autenticado                   |
| ¿Son correctas las métricas?  | `src/lib/evaluation-metrics.ts`, `scripts/camara/metrics.py` y fixtures compartidas                                           | La consistencia aritmética no valida la relevancia de etiquetas                      |
| ¿Quién anotó?                 | [Procedencia de la anotación](docs/estudio.md#anotación)                                                                      | Históricos de origen asistente; dev con declaración de dos humanos independientes    |
| ¿Existe test reservado?       | [Freeze original](evaluation/prospective-study-2026-12-04/test/freeze-manifest.json)                                          | 72 consultas con rankings, sin juicios finales                                       |
| ¿Se verificaron citas?        | `CitationFilter` comprueba índices; [planilla de 60 pares](evaluation/followup-2026-12-04/citation-review.csv)                | Revisión automática disponible, precisión humana pendiente                           |
| ¿Compensa el reranking?       | [Comparación de contexto largo](docs/estudio.md#contexto-largo-y-generación)                                                  | Costos parciales, muestras dev y utilidad para usuarios sin medir                    |
| ¿Se probaron permisos?        | Migraciones RLS y `tests/database.test.ts`                                                                                    | Roles locales en PGlite, sin auditoría del proyecto desplegado                       |

## Preparar la anotación del test

El test requiere juicios ciegos propios y doble anotación sobre las 16/72
necesidades fijadas. La [política original](evaluation/prospective-study-2026-12-04/ANNOTATION.md)
describe grados, revisión de ausencia para negativos y adjudicación.
Para crear paquetes en blanco en una ubicación nueva:

```sh
.venv/bin/python evaluation/prospective-study-2026-12-04/review.py materialize-annotations --output artifacts/test-annotation-packets
```

Entregar a cada persona solo su paquete: preguntas, chunks y CSV con grado,
autor y fecha vacíos. No mostrar rankings, referencias, etiquetas previas ni las
de otra persona. Conservar las anotaciones originales y calcular acuerdo antes
de adjudicar. El [formulario de proceso](evaluation/followup-2026-12-04/ANNOTATION_PROCESS.md)
está disponible para documentar cómo se realizó la anotación.

Una vez terminada y adjudicada:

```sh
.venv/bin/python evaluation/prospective-study-2026-12-04/review.py analyze-test --a artifacts/test-annotation-packets/anotador-A/anotaciones-A-test.csv --b artifacts/test-annotation-packets/anotador-B/anotaciones-B-test.csv --output artifacts/prospective-test-results
```

El analizador bloquea grados, autores o fechas faltantes, pares cambiados,
desacuerdos no resueltos y conflictos de respondibilidad. Produce seis métricas,
intervalos por familias, contrastes pareados, Holm, efectos y estratos.
Su modo de etiquetas propuestas por asistente es exploratorio.

## Conservar la evidencia

Los checks comprueban integridad y consistencia aritmética. El alcance científico
y las validaciones pendientes están en las
[limitaciones del informe](docs/estudio.md#alcance-y-limitaciones).

Para revisar, usar los comandos offline anteriores. Para nuevas colecciones o
análisis derivados, elegir salidas bajo `artifacts/`, fuera de los paquetes
publicados. Los [alcances de publicación histórica](evaluation/PUBLICATION.md)
y [prospectiva](evaluation/prospective-study-2026-12-04/PUBLICATION.md)
describen procedencia, exclusiones y límites de reproducción.

## Herramientas de revisión

Para la revisión metodológica y editorial utilicé las guías
`scientific-critical-thinking` y `scientific-writing` de Scientific Agent Skills.
Su uso aporta procedimientos de revisión; no constituye validación humana.

Kassis, T., Agarwal, V., He, Y., Patel, D., y Brueckner, A. M. (2026).
[Scientific Agent Skills: A Library of Procedural Knowledge for Research Agents](https://doi.org/10.48550/arXiv.2609.00065).
