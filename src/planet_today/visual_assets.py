"""Create traceable, renderer-compatible SVG title cards for approved stories."""
from __future__ import annotations
import html
import json
import textwrap
from pathlib import Path


def create_story_title_card(*, headline: str, language: str, story_id: str,
                            source_ids: list[str], attribution: str,
                            output_path: str | Path, approved: bool = False) -> dict:
    if not approved:
        raise ValueError("Visual generation requires an editor-approved story")
    if language not in {"en", "bn"}:
        raise ValueError("language must be en or bn")
    if not headline.strip() or not story_id.strip():
        raise ValueError("headline and story_id are required")
    if not source_ids or any(not item.strip() for item in source_ids):
        raise ValueError("at least one traceable source ID is required")
    if not attribution.strip():
        raise ValueError("asset attribution is required")
    lines = textwrap.wrap(headline.strip(), width=27, break_long_words=True,
                          break_on_hyphens=False)[:4]
    tspans = "".join(
        f'<tspan x="120" dy="{0 if i == 0 else 76}">{html.escape(line)}</tspan>'
        for i, line in enumerate(lines)
    )
    font = "Noto Sans Bengali, Noto Sans, sans-serif" if language == "bn" else "Noto Sans, sans-serif"
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="1280" height="720" viewBox="0 0 1280 720" role="img" aria-labelledby="title desc">
<title id="title">{html.escape(headline.strip())}</title>
<desc id="desc">Planet Today {language}; story {html.escape(story_id)}; sources {html.escape(", ".join(source_ids))}</desc>
<rect width="1280" height="720" fill="#101827"/><rect x="72" y="72" width="12" height="576" fill="#36a3ff"/>
<text x="120" y="150" fill="#9fcfff" font-family="{font}" font-size="30">PLANET TODAY</text>
<text x="120" y="250" fill="#ffffff" font-family="{font}" font-size="58" font-weight="700">{tspans}</text>
<text x="120" y="610" fill="#c6d2e1" font-family="{font}" font-size="20">Story: {html.escape(story_id)} · Sources: {html.escape(", ".join(source_ids))}</text>
<text x="120" y="650" fill="#91a0b5" font-family="{font}" font-size="16">{html.escape(attribution.strip())}</text></svg>'''
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(svg, encoding="utf-8")
    return {"path": str(path), "format": "svg", "language": language,
            "story_id": story_id, "source_ids": list(source_ids),
            "attribution": attribution, "approved": True, "dimensions": [1280, 720]}


def write_visual_manifest(assets: list[dict], output_path: str | Path) -> None:
    Path(output_path).write_text(json.dumps(assets, ensure_ascii=False, indent=2), encoding="utf-8")
