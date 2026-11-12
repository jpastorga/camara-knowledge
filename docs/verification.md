# Verificación de la implementación

Verificado localmente el 12 de noviembre de 2026:

- 33 pruebas TypeScript pasan, incluidas búsqueda/fusión/reranking, fallos de proveedores, streaming, citas, RLS, cuotas, membresía revocada, límites de contexto y paginación.
- 27 pruebas Python pasan, incluidas extracción y referencias OpenAPI, selección de releases, movimientos históricos del catálogo, restauración por SHA, reanudación, versionado del procesamiento, validación de snapshots y métricas.
- 10 pruebas de navegador pasan en escritorio y móvil, usando fixtures explícitos: acceso, corpus vacío, chat con fuentes, catálogo, comparación, historial antiguo y carreras de respuestas.
- Comprobación de tipos y build de Next.js pasan. La página real de acceso fue inspeccionada en Chromium sin errores JavaScript ni desbordamiento horizontal.
- Auditoría del corpus: 98 repositorios examinados, 62 incluidos, 84 APIs y 735 documentos. El manifiesto fijado por SHA está en `corpus/manifest.json` y no tiene errores ni APIs pendientes del catálogo.
- Revisión de código completada; se aplicaron las siete observaciones confirmadas. La transferencia a un proveedor externo de revisión fue rechazada automáticamente; se realizó revisión local sin transferir código.

## Límites de la verificación

No se ejecutaron migraciones, carga de embeddings ni generación/reranking contra proveedores reales porque faltan credenciales privadas. La clave de OpenCode encontrada en la sesión local respondió HTTP 401 Invalid credential y no se incorporó al proyecto.

Las 100 consultas de evaluación son candidatas sin revisión humana. No se inventaron juicios de relevancia, métricas ni resultados de experimentos. El informe final requiere anotación y ejecución sobre un snapshot cargado.

El proyecto Vercel se creó y recibió únicamente la configuración pública de Supabase. La integración nativa con GitHub requiere añadir una Login Connection en Vercel; la publicación manual mediante CLI es independiente de ese enlace.

## Decisiones verificadas tras la revisión

La membresía se exige tanto en el backend como en políticas restrictivas de PostgreSQL. Los mensajes de usuario tienen un máximo de 2000 caracteres almacenados, los del asistente 32000, y el historial enviado al modelo tiene un presupuesto total de 12000 caracteres.

Las preguntas de seguimiento incorporan hasta tres preguntas anteriores de usuario dentro del límite de recuperación de 2000 caracteres. No se agregan llamadas generativas para reescribirlas. El laboratorio sigue evaluando consultas individuales sobre el mismo corpus y filtros.

El historial utiliza cursores estables por fecha/ID, permite cargar mensajes anteriores y descarta respuestas de listado obsoletas. Las transformaciones de ingesta tienen versión explícita; al cambiarlas debe incrementarse `PIPELINE_VERSION` para construir otro snapshot.
