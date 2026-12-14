"""Create traceable, renderer-compatible SVG title cards for approved stories."""
from __future__ import annotations

import html
import json
import textwrap
from pathlib import Path


def create_story_title_card(*, headline: str, language: str, story_id: str,
                            source_ids: list[str], attribution: str,
                            output_path: str | Path, approved: bool = False) -> dict:
    """Write a Unicode SVG using native SVG text (not foreignObject HTML)."""
    if not approved:
        raise ValueError("Visual generation requires an editor-approved story")
    if language not in {"en", "bn"}:
        raise ValueError("language must be en or bn")
    if not headline.strip() or not story_id.strip():
        raise ValueError("headline and story_id are required")
    if not source_ids or any(not item.strip() for item in source_ids):
        raise ValueError("at least one traceable source ID is required")
    if not attribution.strip():
        raise ValueError("asset attribution is required; use 'Original Planet Today graphic' for generated layout")

    safe_story = html.escape(story_id)
    safe_sources = html.escape(", ".join(source_ids))
    safe_attribution = html.escape(attribution.strip())
    lines = textwrap.wrap(headline.strip(), width=27, break_long_words=True,
                          break_on_hyphens=False)[:4]
    tspans = "".join(
        f'<tspan x="120" dy="{0 if index == 0 else 76}">{html.escape(line)}</tspan>'
        for index, line in enumerate(lines)
    )
    font_family = "Noto Sans Bengali, Noto Sans, sans-serif" if language == "bn" else "Noto Sans, sans-serif"
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="1280" height="720" viewBox="0 0 1280 720" role="img" aria-labelledby="title desc">
<title id="title">{html.escape(headline.strip())}</title>
<desc id="desc">Planet Today {language} title card for story {safe_story}; sources: {safe_sources}</desc>
<rect width="1280" height="720" fill="#101827"/>
<rect x="72" y="72" width="12" height="576" fill="#36a3ff"/>
<text x="120" y="150" fill="#9fcfff" font-family="{font_family}" font-size="30">PLANET TODAY</text>
<text x="120" y="250" fill="#ffffff" font-family="{font_family}" font-size="58" font-weight="700">{tspans}</text>
<text x="120" y="610" fill="#c6d2e1" font-family="{font_family}" font-size="20">Story: {safe_story} · Sources: {safe_sources}</text>
<text x="120" y="650" fill="#91a0b5" font-family="{font_family}" font-size="16">{safe_attribution}</text>
</svg>'''
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(svg, encoding="utf-8")
    return {"path": str(path), "format": "svg", "language": language,
            "story_id": story_id, "source_ids": list(source_ids),
            "attribution": attribution, "approved": True, "dimensions": [1280, 720]}


def write_visual_manifest(assets: list[dict], output_path: str | Path) -> None:
    """Persist asset provenance as a JSON manifest."""
    Path(output_path).write_text(json.dumps(assets, ensure_ascii=False, indent=2), encoding="utf-8")
