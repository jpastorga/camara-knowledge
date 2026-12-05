# Publicación de la evidencia histórica

Versión editorial en español. [Original preservado](../../evaluation/PUBLICATION.md).
Estado: evidencia histórica del estudio de 20 consultas, anterior al prospectivo.

## Material publicado

La publicación incorporó 225 archivos de investigación seleccionados. El commit
de aplicación inmediatamente anterior fue
`c25cb866d5a995fcacd3487a405918a5cf7f97ab`. El
[manifiesto original](../../evaluation/publication-manifest.json) enumera rutas y
hashes SHA-256. Las frases fechadas «local», «no publicado» o «publicación
pendiente» de los informes describen su estado al redactarlos.

La evaluación histórica usa 20 consultas, 16 con relevantes conocidos y cuatro
sin respuesta, sobre el snapshot `cd6092c2-ccf0-592a-aeeb-12962fade770`: ocho APIs,
41 combinaciones API–versión y 589 chunks. El ajuste y las ablaciones reutilizaron
esas consultas. Su banco ampliado era un borrador; no se convierte en el test
actual por esta publicación. Ver [estado vigente](../../evaluation/README.md).

El corpus seleccionado y los rankings están en
`artifacts/evaluation/selected-2026-11-29/`. Se excluyeron intentos anteriores
fallidos de stopwords, cachés de respuestas y embeddings, credenciales, notas
privadas y el empaquetador local. Las rutas de reintentos en metadatos v4
conservan procedencia aunque esas carpetas no se entreguen.

## Revisión offline

Desde la raíz, con Python 3.12 y las dependencias declaradas:

```sh
.venv/bin/python -m scripts.verify_research
.venv/bin/python -m unittest tests_python.test_parameter_sweep tests_python.test_ir_understanding tests_python.test_rag_pipeline_study tests_python.test_methodology_statistics tests_python.test_recompute_evaluation tests_python.test_stopword_evaluation
.venv/bin/python -m scripts.recompute_evaluation --directory evaluation/selected-2026-11-29-en --output artifacts/recomputed-en
```

La reconstrucción escribe en un directorio nuevo. Los checks no llaman a
proveedores. Las pruebas del producto tienen su propia colección pytest;
las ejecuciones opcionales de generación y jueces requieren dependencias RAGAS
y credenciales. Ver [guía de revisión](../../REVIEWING.md).

## Alcance y limitaciones

Publicar no vuelve a ejecutar experimentos ni convierte el commit actual en el
código de una ejecución anterior. Metadatos, artefactos y hashes originales se
conservan. Las etiquetas históricas mantienen su origen asistente; los registros
humanos posteriores del estudio prospectivo no cambian esa procedencia.

Las cachés privadas omitidas impiden una repetición offline completa de todas
las llamadas originales. Recalcular métricas sí está soportado. No usar
`--collect` ni colectores para inspeccionar resultados: pueden consumir APIs.
Conservar los originales y elegir un directorio nuevo para análisis derivados.
