# Operación del corpus

Ejecutar desde la raíz con Python 3.12+ y `pip install -r requirements.txt`. Todos los comandos leen `.env.local` sin imprimir secretos; las variables ya presentes en el entorno tienen prioridad.

- `python -m scripts.ingest discover`: inventaría todos los repositorios públicos de CAMARA y contrasta el portfolio oficial fijado por SHA. No necesita claves de Supabase/Gemini. Utiliza `GITHUB_TOKEN`/`GH_TOKEN` o la sesión de `gh` si existen; sin autenticación se aplica el límite público de GitHub. Los archivos se guardan en `artifacts/corpus/`.
- `python -m scripts.ingest discover --repositories NumberVerification SimSwap --output artifacts/smoke/manifest.json`: comprobación parcial, nunca publicable como cobertura completa.
- `python -m scripts.ingest index`: requiere `SUPABASE_SECRET_KEY`, `GEMINI_API_KEY` y `NEXT_PUBLIC_SUPABASE_URL`. Verifica hashes, reanuda fragmentos y postings, y publica solo después de completar la cobertura y construir BM25. Al volver a ejecutar el mismo manifiesto/modelo no modifica un snapshot completo.
- `python -m scripts.admin inspect`: requiere `DATABASE_URL`; muestra nombres de tablas y estado de RLS, nunca filas de usuarios.
- `python -m scripts.admin migrate`: inspecciona primero, aplica migraciones aditivas y registra hashes en una transacción. No ejecutarlo desde previews de Vercel. No editar migraciones ya aplicadas.
- `python -m scripts.admin quota 100`: cambia el límite diario en la base, usando la clave secreta.
- `python -m scripts.admin create-user correo@ejemplo.com`: solicita y confirma una contraseña oculta, crea la cuenta y agrega membresía. No requiere SMTP.
- `python -m scripts.admin grant-access correo@ejemplo.com`: agrega membresía a una cuenta existente, sin exponer su contraseña.
- `python -m scripts.admin disable-signup`: requiere `SUPABASE_ACCESS_TOKEN` de administración y deshabilita el registro público mediante la Management API. Alternativa manual: Supabase Dashboard → Authentication → Sign In / Providers → desactivar **Allow new users to sign up**. Verificar que el ajuste quedó guardado. La membresía `ck_members` sigue siendo obligatoria aunque existan cuentas externas al proyecto.

GitHub Actions se ejecuta manualmente. La primera ejecución puede descubrir únicamente; para indexar activar `index` y configurar `NEXT_PUBLIC_SUPABASE_URL` como variable de repositorio y `SUPABASE_SECRET_KEY`/`GEMINI_API_KEY` como secretos. Ningún workflow aplica migraciones automáticamente. Los artefactos de la ingesta contienen solo documentación pública, embeddings, manifiesto y diagnósticos; no contienen claves.

La selección busca una release estable por cada API presente en la rama principal, por orden de publicación; si una API falta en la última release del repositorio, revisa las anteriores. Si no existe publicación estable usa prerelease o commit marcado experimental. Una API del portfolio no encontrada queda reportada y bloquea cobertura completa hasta revisar si fue retirada o renombrada. Las referencias explícitas a versiones de Commonalities/ICM se conservan y descargan; no se presupone compatibilidad cuando la documentación no la declara.
