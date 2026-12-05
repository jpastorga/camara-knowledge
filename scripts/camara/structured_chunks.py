"""Bounded YAML evidence split at object fields, with source paths on every part."""

from __future__ import annotations

import yaml


CONSTRAINTS = {
    "type",
    "required",
    "nullable",
    "format",
    "additionalProperties",
    "minimum",
    "maximum",
    "exclusiveMinimum",
    "exclusiveMaximum",
    "minLength",
    "maxLength",
    "pattern",
    "minItems",
    "maxItems",
    "uniqueItems",
}


def structured_chunks(title, context, kind, section_path, value, max_chars=6000):
    output = []

    def render(data, path, constraints, **extra):
        document = {**context, "kind": kind, "section_path": path}
        if constraints:
            document["parent_constraints"] = constraints
        document.update(extra)
        document["data"] = data
        return yaml.safe_dump(document, allow_unicode=True, sort_keys=False)

    def append(data, path, constraints, **extra):
        content = render(data, path, constraints, **extra)
        if len(content) > max_chars:
            raise ValueError("Structured evidence exceeds its character budget")
        suffix = "" if path == section_path else " · " + path
        if "text_part" in extra:
            suffix += f" · part {extra['text_part']}"
        output.append(
            {
                "title": (title + suffix)[:500],
                "content": content,
                "kind": kind,
                "section_path": path,
            }
        )

    def split_text(text, path, constraints):
        remaining = text
        index = 1
        while remaining:
            low, high = 0, len(remaining)
            while low < high:
                middle = (low + high + 1) // 2
                if (
                    len(render(remaining[:middle], path, constraints, text_part=index))
                    <= max_chars
                ):
                    low = middle
                else:
                    high = middle - 1
            if not low:
                raise ValueError("Chunk context leaves no room for evidence")
            end = low
            if end < len(remaining):
                for separator in ("\n\n", "\n", ". ", " "):
                    boundary = remaining.rfind(separator, low // 2, low)
                    if boundary >= 0:
                        candidate = boundary + len(separator)
                        if candidate <= low:
                            end = candidate
                            break
            append(remaining[:end], path, constraints, text_part=index)
            remaining = remaining[end:]
            index += 1

    def split(data, path, constraints):
        if len(render(data, path, constraints)) <= max_chars:
            append(data, path, constraints)
            return
        if isinstance(data, dict):
            inherited = {
                key: value for key, value in data.items() if key in CONSTRAINTS
            }
            # The full constraint remains evidence even when too large to repeat.
            if not inherited or len(yaml.safe_dump(inherited)) > 1200:
                inherited = constraints
            group = {}
            for key, child in data.items():
                candidate = {**group, key: child}
                if len(render(candidate, path, constraints)) <= max_chars:
                    group = candidate
                    continue
                if group:
                    append(group, path, constraints)
                    group = {}
                if len(render({key: child}, path, constraints)) <= max_chars:
                    group = {key: child}
                else:
                    pointer = str(key).replace("~", "~0").replace("/", "~1")
                    split(child, path + "/" + pointer, inherited)
            if group:
                append(group, path, constraints)
        elif isinstance(data, list):
            for index, child in enumerate(data):
                split(child, path + "/" + str(index), constraints)
        elif isinstance(data, str):
            split_text(data, path, constraints)
        else:
            raise ValueError("Chunk context leaves no room for scalar evidence")

    split(value, section_path, {})
    return output
