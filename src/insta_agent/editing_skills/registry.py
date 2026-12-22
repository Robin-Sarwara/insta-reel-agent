"""Selective skill registry reading Markdown entries from `skills/editing/*.md`."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

DEFAULT_SKILLS_DIR = Path("skills/editing")


@dataclass(frozen=True)
class SkillSpec:
    skill_id: int
    name: str
    slug: str
    difficulty: str
    implementability: str
    triggers: list[str]
    markdown_body: str
    path: Path


def _parse_frontmatter(text: str) -> tuple[dict[str, object], str]:
    """Minimal dependency-free YAML frontmatter parser supporting scalars and string lists."""
    norm = text.replace("\r\n", "\n")
    if not norm.startswith("---\n"):
        return {}, norm
    end_idx = norm.find("\n---\n", 4)
    if end_idx == -1:
        return {}, norm
    fm_block = norm[4:end_idx]
    body = norm[end_idx + 5 :].strip()

    data: dict[str, object] = {}
    current_list_key: str | None = None
    for raw_line in fm_block.splitlines():
        line = raw_line.rstrip()
        if not line.strip() or line.strip().startswith("#"):
            continue
        if line.lstrip().startswith("- ") and current_list_key is not None:
            item = line.lstrip()[2:].strip().strip('"').strip("'")
            lst = data.setdefault(current_list_key, [])
            if isinstance(lst, list):
                lst.append(item)
            continue
        current_list_key = None
        if ":" not in line:
            continue
        key, val = line.split(":", 1)
        k = key.strip()
        v = val.strip()
        if not v:
            data[k] = []
            current_list_key = k
        elif v.startswith("[") and v.endswith("]"):
            items = [x.strip().strip('"').strip("'") for x in v[1:-1].split(",") if x.strip()]
            data[k] = items
        else:
            v_clean = v.strip('"').strip("'")
            if re.fullmatch(r"\d+", v_clean):
                data[k] = int(v_clean)
            else:
                data[k] = v_clean
    return data, body


def _tokenize(text: str) -> set[str]:
    return {tok for tok in re.findall(r"[a-z0-9]+", (text or "").lower()) if len(tok) >= 2}


class SkillRegistry:
    """Indexes editing skill Markdown specs and retrieves ONLY relevant entries per request."""

    def __init__(self, skills_dir: Path | str = DEFAULT_SKILLS_DIR) -> None:
        self.skills_dir = Path(skills_dir)
        self._skills: dict[str, SkillSpec] = {}
        self._load()

    def _load(self) -> None:
        if not self.skills_dir.exists():
            return
        for md_path in sorted(self.skills_dir.glob("*.md")):
            raw = md_path.read_text(encoding="utf-8")
            meta, body = _parse_frontmatter(raw)
            slug = str(meta.get("slug") or md_path.stem).strip()
            triggers_raw = meta.get("triggers") or []
            triggers = [str(t).strip().lower() for t in triggers_raw] if isinstance(triggers_raw, list) else []
            skill_id = int(meta["id"]) if isinstance(meta.get("id"), int) else 0
            spec = SkillSpec(
                skill_id=skill_id,
                name=str(meta.get("name") or slug),
                slug=slug,
                difficulty=str(meta.get("difficulty") or "Beginner"),
                implementability=str(meta.get("implementability") or "High"),
                triggers=triggers,
                markdown_body=body,
                path=md_path,
            )
            self._skills[slug] = spec

    @property
    def slugs(self) -> list[str]:
        return [s.slug for s in self.all_skills()]

    def all_skills(self) -> list[SkillSpec]:
        return sorted(self._skills.values(), key=lambda s: (s.skill_id, s.slug))

    def get(self, slug: str) -> SkillSpec | None:
        return self._skills.get((slug or "").strip())

    def retrieve(
        self,
        query: str,
        *,
        requested_slugs: Sequence[str] = (),
        max_skills: int = 4,
    ) -> list[SkillSpec]:
        """Return ONLY the relevant skill entries (never dumps the full catalog into a prompt)."""
        if not self._skills:
            return []

        cap = max(1, int(max_skills))
        if requested_slugs:
            exact: list[SkillSpec] = []
            seen: set[str] = set()
            for slug in requested_slugs:
                spec = self._skills.get(slug.strip())
                if spec is not None and spec.slug not in seen:
                    seen.add(spec.slug)
                    exact.append(spec)
            if exact:
                return exact

        q_low = (query or "").lower()
        q_tokens = _tokenize(q_low)
        scored: list[tuple[float, int, SkillSpec]] = []
        for spec in self.all_skills():
            score = 0.0
            for trig in spec.triggers:
                t_low = trig.lower()
                if t_low in q_low:
                    score += 3.0 + (1.5 if " " in t_low else 0.0)
                else:
                    t_toks = _tokenize(t_low)
                    overlap = len(q_tokens & t_toks)
                    if overlap:
                        score += 1.2 * overlap
            slug_toks = _tokenize(spec.slug.replace("-", " "))
            name_toks = _tokenize(spec.name)
            score += 1.5 * len(q_tokens & slug_toks)
            score += 0.8 * len(q_tokens & name_toks)
            if score > 0:
                scored.append((score, -spec.skill_id, spec))

        if scored:
            scored.sort(key=lambda x: (-x[0], -x[1]))
            return [entry[2] for entry in scored[:cap]]

        fallback = self._skills.get("final-polish-qc-pass") or self.all_skills()[0]
        return [fallback]
