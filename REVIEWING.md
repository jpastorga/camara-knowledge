# Guía de revisión de CAMARA Knowledge

Leer primero el [resumen ejecutivo](evaluation/EXECUTIVE_SUMMARY.md), después
el [estudio prospectivo](docs/entrega/prospective-study-2026-12-04/README.md)
y el [seguimiento A–H](docs/entrega/followup-2026-12-04/README.md). El
[índice de investigación](evaluation/README.md) distingue resultados actuales,
test pendiente y evidencia histórica.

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

| Pregunta                      | Implementación o evidencia                                                                                                      | Condición que debe revisarse                                                         |
| ----------------------------- | ------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------ |
| ¿Qué configuró BM25?          | SQL en `supabase/migrations/202611110001_knowledge.sql`; [contrato](config/retrieval-contract.json)                             | Producción 1,5/0,75; dev selecciona valores por sistema, todavía sin validar en test |
| ¿Se expanden identificadores? | `src/lib/bm25-query.ts`, `scripts/camara/corpus.py` y [factorial histórico](docs/entrega/ir-understanding-2026-12-03/README.md) | Expansión/stemming son experimentales                                                |
| ¿Se usó HNSW?                 | [59 planes SQL](evaluation/ir-understanding-2026-12-03/live-function-plans.json)                                                | Todos fueron exactos; no se inspeccionó cada plan HTTP autenticado                   |
| ¿Son correctas las métricas?  | `src/lib/evaluation-metrics.ts`, `scripts/camara/metrics.py` y fixtures compartidas                                             | La consistencia aritmética no valida la relevancia de etiquetas                      |
| ¿Quién anotó?                 | [Procedencia de la anotación](docs/entrega/prospective-study-2026-12-04/README.md#procedencia-de-la-anotación)                  | Históricos de origen asistente; dev con declaración de dos humanos independientes    |
| ¿Existe test reservado?       | [Freeze original](evaluation/prospective-study-2026-12-04/test/freeze-manifest.json)                                            | 72 consultas con rankings, sin juicios finales                                       |
| ¿Se verificaron citas?        | `CitationFilter` comprueba índices; [planilla de 60 pares](evaluation/followup-2026-12-04/citation-review.csv)                  | Revisión automática disponible, precisión humana pendiente                           |
| ¿Compensa el reranking?       | [Comparación de contexto largo](docs/entrega/followup-2026-12-04/README.md)                                                     | Costos parciales, muestras dev y utilidad para usuarios sin medir                    |
| ¿Se probaron permisos?        | Migraciones RLS y `tests/database.test.ts`                                                                                      | Roles locales en PGlite, sin auditoría del proyecto desplegado                       |

## Qué falta para el resultado final

El test necesita juicios ciegos propios, doble anotación sobre la muestra fijada
de 16/72 necesidades, acuerdo antes de adjudicar y revisión documentada de
ausencia para negativos. La revisión del banco y la anotación dev no lo sustituyen.
El analizador bloquea entradas incompletas, pares cambiados, desacuerdos y
conflictos de respondibilidad; su modo de etiquetas del asistente es exploratorio.

En el pool dev ampliado, ningún positivo depende exclusivamente del reranker.
Sus nueve positivos exclusivos entre cuatro top10 ya estaban en otras fuentes
del pool. El juez de abstención del seguimiento clasificó algunas respuestas
explícitas de ausencia de capacidad como no abstención: su 50% no es una tasa
humana validada de error. Ver las condiciones junto a esas tablas.

## Alcance y limitaciones

Los checks prueban integridad y consistencia, sin establecer verdad de las
etiquetas ni independencia de personas. Kappa=1,00 sobre 377 pares de ocho
necesidades no autentica identidades o procedimiento. Las confirmaciones
posteriores se conservan sin reescribir el snapshot numérico anterior.

ANN Recall@50 mide coincidencia con vecinos exactos; Recall@k mide relevantes.
Forzar HNSW con ef_search=40 obtuvo ANN Recall@50 de 0,5510 sin filtro API,
0,5874 con API y 0,4396 con API/versión; no describe la búsqueda exacta elegida
por los planes por defecto. ef_search=200 tampoco garantizó recall ANN perfecto.

La comparación pareada usa consultas comunes y separa fallos/fallback del
reranker. Los dos frameworks con `gpt-4o-mini` no son jueces independientes.
Faltan calibración humana, precisión manual de citas y evaluación desplegada
de conversaciones; los diálogos controlados emplean un filtro API oracle.

Los [alcances de publicación](docs/entrega/PUBLICATION.md) y
[del prospectivo](docs/entrega/prospective-study-2026-12-04/PUBLICATION.md)
describen exclusiones y límites de reproducción. No ejecutar colectores,
`--collect`, migraciones ni proveedores para revisar. Para análisis derivados,
elegir salidas nuevas fuera de los paquetes publicados.
