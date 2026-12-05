"""Prepare method-blind, ungraded human annotation forms from development runs."""

from __future__ import annotations
from datetime import datetime, timezone
import csv
import json
from pathlib import Path
import random

OUT = Path(__file__).resolve().parent


def save(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n")


def main():
    runs = json.loads((OUT / "dev-runs.json").read_text())
    data = json.loads((OUT / "queries.json").read_text())
    queries = [q for q in data["queries"] if q["split"] == "dev"]
    assert len(queries) == 40 and set(runs["records"]) == {q["id"] for q in queries}
    assert not any(r["split"] != "dev" for r in runs["records"].values())
    corpus = json.loads((OUT / "corpus.json").read_text())
    by = {c["id"]: c for c in corpus}
    anchors = json.loads((OUT / "source-candidates.json").read_text())["candidates"]
    target = OUT / "annotation-dev"
    target.mkdir(exist_ok=True)
    if (target / "annotator-A.csv").exists() or (target / "annotator-B.csv").exists():
        raise ValueError(
            "Annotation forms already exist; refusing to overwrite possible human work"
        )
    textdir = target / "chunks"
    textdir.mkdir(exist_ok=True)
    questiondir = target / "questions"
    questiondir.mkdir(exist_ok=True)
    provenance = []
    forms = []
    pool = []
    fields = [
        "query_id",
        "question_es",
        "chunk_id",
        "source_api",
        "source_version",
        "source_title",
        "source_url",
        "chunk_file",
        "grade",
        "annotator",
        "reviewed_at",
        "comment",
    ]
    for q in queries:
        record = runs["records"][q["id"]]
        ids = {}

        def add(source, ranking, k):
            for rank, row in enumerate(ranking[:k], 1):
                ids.setdefault(row["id"], []).append(source)
                provenance.append(
                    {
                        "query_id": q["id"],
                        "chunk_id": row["id"],
                        "run": source,
                        "rank": rank,
                        "score": row.get("score"),
                    }
                )

        for method in ["bm25", "semantic", "hybrid"]:
            add(method, record[method], 20)
        if record["rerank"]["applied"]:
            add("rerank", record["rerank"]["ranking"], 10)
        add("bm25_original_es", record["bm25_original_es"], 20)
        # Calibration variants broaden the pool before labels, avoiding judging only the baseline winner.
        for variant in record["grid"]:
            add(f"grid-bm25-{variant['k1']}-{variant['b']}", variant["bm25"], 10)
            add(
                f"grid-hybrid-{variant['k1']}-{variant['b']}-{variant['rrf_k']}",
                variant["hybrid"],
                10,
            )
        for a in anchors:
            if a["query_id"] == q["id"]:
                ids.setdefault(a["chunk_id"], []).append("source_candidate")
        question_rows = []
        md = [
            "# " + q["query_es"],
            "",
            "Asigná 0 (irrelevante), 1 (parcial) o 2 (directo) en la planilla. Los chunks están ordenados por ID; no se muestra el método de recuperación. Una fila vacía significa no juzgada.",
            "",
        ]
        for cid in sorted(ids):
            c = by[cid]
            dest = textdir / (cid + ".yaml")
            if not dest.exists():
                dest.write_text(c["content"])
            row = {
                "query_id": q["id"],
                "question_es": q["query_es"],
                "chunk_id": cid,
                "source_api": c["api"],
                "source_version": c["version"],
                "source_title": c["title"],
                "source_url": c["source_url"],
                "chunk_file": "chunks/" + cid + ".yaml",
                "grade": "",
                "annotator": "",
                "reviewed_at": "",
                "comment": "",
            }
            forms.append(row)
            question_rows.append(
                {
                    "chunk_id": cid,
                    "api": c["api"],
                    "version": c["version"],
                    "title": c["title"],
                    "source_url": c["source_url"],
                    "content": c["content"],
                }
            )
            md += [
                "## " + cid,
                "",
                c["title"],
                "",
                c["source_url"],
                "",
                "```yaml",
                c["content"].rstrip(),
                "```",
                "",
            ]
        (questiondir / (q["id"] + ".md")).write_text("\n".join(md))
        pool.append(
            {
                "query_id": q["id"],
                "question_es": q["query_es"],
                "candidates": question_rows,
            }
        )
    # Fixed, stratified 20% of dev, two negative needs plus six positive needs.
    rng = random.Random(20261204)
    selected = []
    for i, api in enumerate(sorted({q["api"] for q in queries})):
        choices = [
            q
            for q in queries
            if q["api"] == api and q["answerability_proposal"] == (i >= 2)
        ]
        selected.append(rng.choice(sorted(choices, key=lambda q: q["id"]))["id"])
    assert len(set(selected)) == 8
    for slot, subset in [
        ("A", forms),
        ("B", [r for r in forms if r["query_id"] in selected]),
    ]:
        with (target / f"annotator-{slot}.csv").open(
            "w", encoding="utf-8-sig", newline=""
        ) as f:
            writer = csv.DictWriter(f, fieldnames=fields)
            writer.writeheader()
            writer.writerows(subset)
    save(
        target / "pool-blind.json",
        {
            "snapshot": data["snapshot"],
            "split": "dev",
            "status": "ungraded_human_annotation_pending",
            "pool": pool,
        },
    )
    # Keep unblinding data outside the annotator directory.
    save(
        OUT / "pool-provenance.private.json",
        {"snapshot": data["snapshot"], "records": provenance},
    )
    save(
        OUT / "double-annotation-dev-sample.json",
        {
            "seed": 20261204,
            "sampling": "one need per API; two proposed negative and six positive; selected before relevance labels",
            "query_ids": selected,
            "fraction_of_dev": 0.2,
            "test_sample_pending": True,
        },
    )
    summary = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "dev_questions": 40,
        "test_questions_executed": 0,
        "unique_query_chunk_pairs": len(forms),
        "unique_chunks": len({r["chunk_id"] for r in forms}),
        "annotator_B_questions": 8,
        "annotator_B_pairs": sum(r["query_id"] in selected for r in forms),
        "grades_filled": 0,
        "annotator_names_filled": 0,
        "pool_depths": {
            "bm25": 20,
            "semantic": 20,
            "hybrid": 20,
            "successful_reranker": 10,
            "bm25_original_es": 20,
            "calibration_variants": 10,
        },
        "warning": "Reranker output depth is 10, not 20; failures are excluded as reranker runs, not replaced by fabricated rankings. Expanded pooling is still incomplete judgments, not exhaustive relevance.",
    }
    save(OUT / "dev-pool-summary.json", summary)
    (target / "LEEME.md").write_text("""# Anotación de desarrollo

Esta carpeta contiene el pool ciego de las 40 preguntas dev. No es la revisión del banco que ya realizó Juan Pablo ni la evaluación test.

1. El anotador A completa `annotator-A.csv`. El anotador B recibe una copia de esta carpeta con solo `annotator-B.csv`, `chunks/`, `questions/` y este instructivo; no debe recibir la planilla A ni las carpetas superiores.
2. En `questions/` hay una página Markdown por pregunta con sus chunks completos. También pueden abrirse los YAML indicados por chunk_file. No mirar respuestas propuestas, rankings, puntajes, provenance, notas del asistente ni etiquetas previas.
3. Para cada par pregunta–chunk, completar grade: 0 si no aporta evidencia, 1 si aporta evidencia parcial, 2 si responde directamente a al menos un componente solicitado. API/versión incompatibles con la pregunta son 0 aunque el contenido sea parecido. Metadatos repetidos sin evidencia sustantiva no bastan. Los chunks de un caso de varios componentes pueden ser directos para componentes distintos.
4. Completar annotator (nombre o identificador estable), reviewed_at (fecha/hora ISO) y un comentario cuando haya dudas. Vacío es pendiente, nunca 0. Podés añadir un chunk relevante fuera del pool indicando su ID y fuente, mediante una propuesta separada para que se incorpore a ambos formularios.
5. Cuando ningún chunk parezca responder, no inventar positivos. Registrar la observación en comment; confirmar ausencia requiere revisar el corpus y sus fuentes. No convertir automáticamente ese caso en cero de recall.
6. Ambos trabajan sin ver al otro. Guardar originales y calcular acuerdo/kappa antes de discutir. Después adjudicar desacuerdos conservando ambas etiquetas. No atribuir etiquetas del asistente a una persona.

El segundo formulario cubre 8/40 necesidades dev, con todos sus candidatos. El 20% del test se seleccionará cuando se cierre su conjunto. No compartir el resto del estudio con los anotadores antes de terminar.
""")
    # Enforce blindness and absence of labels in exported forms.
    forbidden = {
        "score",
        "rank",
        "method",
        "expected_answer",
        "answerability_proposal",
        "family_id",
        "assistant_review_note",
    }
    assert forbidden.isdisjoint(fields)
    assert all(
        row["grade"] == row["annotator"] == row["reviewed_at"] == "" for row in forms
    )
    assert len({(r["query_id"], r["chunk_id"]) for r in forms}) == len(forms)
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == "__main__":
    main()
