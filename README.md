# CAMARA Knowledge

CAMARA Knowledge estudia la recuperación de información sobre ocho APIs de
telecomunicaciones. En **32 consultas respondibles de desarrollo**, la búsqueda
híbrida con reranking LLM y fallback híbrido obtuvo **nDCG@10 de 0,9101**, frente a
**0,6104** de la búsqueda híbrida (+0,2997). El test congelado de **72 consultas
sigue pendiente de anotación**.

El proyecto incluye un asistente sobre especificaciones oficiales de
[CAMARA](https://github.com/camaraproject), con citas a commits inmutables,
acceso por invitación y un laboratorio para comparar recuperadores.

## Resultado y estado vigente

La comparación incluye un fallo del reranker, resuelto con el ranking híbrido.
Los cinco métodos se comparan con el pool ampliado de 1.740 pares juzgados.
Es un resultado exploratorio de recuperación en desarrollo; los intervalos y
contrastes para las 32 consultas están pendientes de recálculo.

| Método                               | nDCG@10 |
| ------------------------------------ | ------: |
| BM25                                 |  0,5386 |
| Semántica                            |  0,4383 |
| Híbrida                              |  0,6104 |
| Híbrida + reranking LLM con fallback |  0,9101 |
| Híbrida + Cross-Encoder              |  0,8304 |

El [informe vigente](docs/estudio.md) reúne el método, las seis métricas,
los experimentos complementarios y las limitaciones.

| Material                                                                                     | Estado                                             |
| -------------------------------------------------------------------------------------------- | -------------------------------------------------- |
| [Comparación de recuperación](docs/estudio.md#resultado-principal-32-consultas-con-fallback) | Resultados de desarrollo                           |
| [Test de 72 consultas](docs/estudio.md#calibración-y-test-pendiente)                         | Congelado, pendiente de juicios                    |
| [Experimentos complementarios](docs/estudio.md#experimentos-complementarios)                 | Pool, repeticiones, contexto largo y diálogos      |
| [Cross-Encoder](docs/estudio.md#cross-encoder-en-el-banco-de-desarrollo)                     | Evaluado en las 32 respondibles, con pool ampliado |

El corpus contiene **8 APIs, 41 combinaciones estables API–versión y 589 chunks**:
SIM Swap, Device Swap, KYC Match, KYC Fill-in, KYC Tenure, Location Retrieval,
Location Verification y Number Verification. Las fuentes están en el
[manifiesto seleccionado](corpus/selected-manifest.json) y el
[catálogo de versiones](corpus/selected-versions.json).

## Instalación mínima

Para el chat: Node 22.14–24, un proyecto Supabase con corpus publicado,
una cuenta autorizada y claves de OpenAI y OpenCode.

```sh
npm ci
cp .env.example .env.local
# Completar las variables según la guía de configuración.
npm run dev
```

La [guía de configuración](docs/guias/configuracion.md) explica el entorno,
el acceso y la preparación de consultas. El
[laboratorio local](docs/guias/laboratorio.md) añade Python 3.12 y RAGAS/DeepEval.
Las búsquedas reales utilizan servicios externos.

Para verificar la evidencia sin credenciales ni llamadas a modelos:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install --require-hashes -r requirements-lock.txt
.venv/bin/python -m scripts.verify_research
.venv/bin/python evaluation/prospective-study-2026-12-04/review.py verify
```

## Documentación

- [Informe vigente](docs/estudio.md): resultados, método y limitaciones.
- [Evidencia y antecedentes](evaluation/README.md): datos, protocolos y estudios originales.
- [Guía de revisión](REVIEWING.md): verificaciones offline y anotación del test.
- [Configuración](docs/guias/configuracion.md): arquitectura, entorno y consultas.
- [Laboratorio](docs/guias/laboratorio.md): comparación, evaluación y exportación.
- [Operación](docs/guias/operacion.md): corpus, administración, logs, checks y despliegue.
