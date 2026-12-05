# Alcance de publicación del estudio prospectivo

Versión editorial en español. [Original preservado](../../../evaluation/prospective-study-2026-12-04/PUBLICATION.md).

## Material publicado y trazabilidad

El paquete prospectivo conserva la evidencia histórica. Los artefactos fuente
se copiaron byte por byte o se comprimieron determinísticamente con gzip;
dos declaraciones se redactaron después para quitar citas privadas de
conversaciones. El CSV exporta campos científicos sin columnas de notas de
trabajo personales o del asistente. `queries.json` conserva los textos bilingües
completos y la pertenencia a las particiones.

La corrección de identificadores a `humano-A`/`humano-B` y la declaración
posterior de independencia se conservan como procedencia declarada por el
responsable. Los hashes originales y el registro de corrección representan los
metadatos anteriores sin duplicar planillas. No cambiaron grados, fechas ni
comentarios de anotación.

El snapshot analítico dev precede a la confirmación de independencia: conserva
sus estados pendientes originales. La declaración posterior y
`dev/current-annotation-status.json` registran el estado declarado actual. El
test se congeló después de esa confirmación y antes de embeddings o recuperación.

## Revisión reproducible

El código registrado es para inspección. `source-map.json` traduce rutas locales
a publicadas; `review.py` comprueba hashes originales descomprimidos, salvo las
dos declaraciones redactadas. Para ellas verifica bytes publicados y campos no
privados conservados; los hashes originales son referencias históricas. Solo
los campos de conversación identificados pueden redactarse mediante ese mecanismo.
Se reutiliza el corpus canónico; se incluyen fingerprints de vectores, sin los
vectores ni cachés de proveedores.

No se necesitan llamadas a proveedores para verificar, reconstruir métricas dev,
preparar paquetes test en blanco o analizar etiquetas completadas. Ver
[informe y comandos](README.md#revisión-y-análisis-offline).

## Alcance y limitaciones

Se excluyen credenciales, cachés privadas, `*.private.json`, el empaquetador local,
presentación/PDF, ZIPs, directorios de chunks duplicados, backups de autoría,
notas personales y versiones intermedias del banco. Las planillas y comentarios
dev forman parte explícita de la evidencia publicada. Las colecciones originales
permanecen localmente bajo `artifacts/`.

No se afirma repetición offline completa de embeddings y LLM. Se excluyeron ocho
propuestas test por evidencia faltante: quedan 56 propuestas respondibles y
16 negativas. Juicios y métricas finales test, evaluación de generación/citas/
abstención y calibración del juez no están completos en este paquete.
