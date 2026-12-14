"""Create traceable, editable SVG title cards for approved news stories."""
from __future__ import annotations

import html
import json
from pathlib import Path


def create_story_title_card(*, headline: str, language: str, story_id: str,
                            source_ids: list[str], attribution: str,
                            output_path: str | Path, approved: bool = False) -> dict:
    """Write a simple Unicode-safe SVG title card; never fetch or invent imagery."""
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
    safe_headline = html.escape(headline.strip())
    safe_story = html.escape(story_id)
    safe_sources = html.escape(", ".join(source_ids))
    safe_attribution = html.escape(attribution.strip())
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="1280" height="720" viewBox="0 0 1280 720" role="img" aria-labelledby="title desc">
<title id="title">{safe_headline}</title>
<desc id="desc">Planet Today {language} title card for story {safe_story}; sources: {safe_sources}</desc>
<rect width="1280" height="720" fill="#101827"/>
<rect x="72" y="72" width="12" height="576" fill="#36a3ff"/>
<text x="120" y="150" fill="#9fcfff" font-family="Noto Sans Bengali, Noto Sans, sans-serif" font-size="30">PLANET TODAY</text>
<foreignObject x="120" y="210" width="1060" height="330">
<div xmlns="http://www.w3.org/1999/xhtml" style="color:#ffffff;font-family:'Noto Sans Bengali','Noto Sans',sans-serif;font-size:58px;font-weight:700;line-height:1.25;overflow-wrap:anywhere">{safe_headline}</div>
</foreignObject>
<text x="120" y="610" fill="#c6d2e1" font-family="Noto Sans, sans-serif" font-size="20">Story: {safe_story} · Sources: {safe_sources}</text>
<text x="120" y="650" fill="#91a0b5" font-family="Noto Sans, sans-serif" font-size="16">{safe_attribution}</text>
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
