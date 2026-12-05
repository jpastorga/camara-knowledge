# Tres explicaciones para la defensa

[Informe vigente](../estudio.md) · [Evidencia y antecedentes](../../evaluation/README.md)

## Qué controlan k1 y b

«BM25 premia coincidencias léxicas, pero limita cuánto ayuda repetir una palabra.
`k1` controla esa saturación: con un valor menor, repetir el término aporta menos
beneficio adicional. `b` controla la normalización por longitud: 0 la elimina y
1 la aplica completamente. Esto importa porque nuestros chunks OpenAPI tienen
longitudes distintas y repiten nombres de campos y envoltorios YAML».

Ejemplo ilustrativo: dos chunks contienen `phoneNumber`; uno repite el término
muchas veces dentro de una respuesta extensa. Un k1 menor reduce el beneficio
marginal de esas repeticiones; b determina cuánto se corrige por la longitud del
chunk. Sin calcular todas las frecuencias e IDF, ese ejemplo no predice cuál gana.

En el dev prospectivo se compararon 12 parejas BM25 y 36 configuraciones híbridas.
BM25 eligió **k1=0,9/b=0,5**, e híbrida **k1=0,9/b=0,3/RRF60**, sobre 32
necesidades respondibles. La mejor pareja de BM25 aislado no tiene por qué ser
la mejor al fusionar listas. El reranking de la comparación principal de 32 casos con fallback usó candidatos
baseline 1,5/0,75, no candidatos ajustados. El barrido histórico de 16 casos
prefirió RRF30; son muestras distintas.
[Grilla prospectiva](../../evaluation/prospective-study-2026-12-04/dev/parameter-grid.csv).

## Por qué el bootstrap remuestrea familias

«Una paráfrasis o una traducción no es una nueva observación independiente.
Si remuestreo cada texto por separado, puedo exagerar la información disponible.
Por eso remuestreo familias completas: cada familia seleccionada aporta todas
sus consultas. Después calculo la media ponderada por consulta».

Ejemplo real: las consultas históricas **s13 y s14** comparten qrels y son una
pareja de reformulaciones. Se conservan juntas en los remuestreos. En ese
experimento había 16 consultas respondibles y 14 familias; el análisis secundario
prospectivo de 31 rerankings exitosos agrupa diez familias. Los dos análisis usan
20.000 remuestreos. La comparación principal de 32 consultas con fallback todavía
no tiene intervalos recalculados.

Para comparar dos métodos, usar las mismas familias seleccionadas en cada
réplica y calcular la diferencia de medias. Los tests pareados exactos por
familia y Holm son pasos distintos del bootstrap. En el subconjunto de 31 consultas, el IC95%
individual del delta reranking–híbrida es [0,2055; 0,3701], mientras que
p Holm-36=0,14063: el intervalo individual no incorpora esa corrección múltiple.
[Método histórico](../../evaluation/methodology-2026-12-03/README.md),
[intervalos del análisis secundario](../../evaluation/prospective-study-2026-12-04/dev/means-confidence-intervals.csv).

## Cómo el chunking conserva restricciones OpenAPI

«No cortamos el YAML cada cierto número de caracteres. Separamos overview,
request y respuestas por código HTTP, resolvemos referencias y subdividimos por
estructura cuando hace falta. Cada chunk conserva procedencia, API, versión,
operación y sección; las restricciones del padre se conservan cuando corresponde».

Ejemplo comprobado por tests: un esquema tiene `required: [field_0]` y muchas
propiedades. Al subdividirlo, los fragmentos de propiedades conservan esa regla
en `parent_constraints`. Así, leer la definición de un campo no implica perder
su obligatoriedad por haber separado el bloque padre. También se comprueba la
conservación de restricciones anidadas y descripciones largas. Cuando las
restricciones son demasiado extensas para repetirse, el chunking conserva
evidencia recuperable en secciones separadas; no garantiza que todo esté en un
único fragmento.

El límite original es 6000 caracteres por chunk y se exige YAML válido. Los
esquemas ya expandidos en operaciones no se duplican como unidades separadas.
[Implementación](../../scripts/camara/structured_chunks.py),
[pruebas de restricciones heredadas](../../tests_python/test_pipeline.py),
[pruebas de restricciones extensas](../../tests_python/test_structured_chunks.py).

## Alcance y limitaciones

Los parámetros elegidos son candidatos seleccionados en dev; no constituyen
un óptimo universal. Agrupar familias reduce dependencias conocidas, pero no
elimina toda dependencia entre APIs ni incertidumbre de etiquetas. Conservar
YAML y restricciones no asegura que el recuperador reúna todos los fragmentos
necesarios: ocho propuestas de test fueron excluidas por evidencia ausente del
índice. El test restante requiere anotación antes de afirmar generalización.
