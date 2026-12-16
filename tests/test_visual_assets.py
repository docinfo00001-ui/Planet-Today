from pathlib import Path
import pytest

from planet_today.visual_assets import create_story_fact_card, create_story_title_card


def test_fact_scene_card_requires_approved_story_and_traceable_sources(tmp_path):
    with pytest.raises(ValueError, match="editor-approved"):
        create_story_fact_card(
            headline="A verified headline", fact_text="A source-backed fact.",
            fact_id="fact-1", language="en", story_id="story-1",
            source_ids=["source-1"], attribution="Original Planet Today graphic",
            output_path=tmp_path / "fact.svg",
        )


def test_fact_scene_card_renders_bilingual_safe_svg_with_source_provenance(tmp_path):
    path = tmp_path / "fact.svg"
    result = create_story_fact_card(
        headline="A verified headline",
        fact_text="The public body reported <an important> development.",
        fact_id="fact-1", language="en", story_id="story-1",
        source_ids=["source-1", "source-2"],
        attribution="Original Planet Today graphic",
        output_path=path, approved=True,
    )

    svg = path.read_text(encoding="utf-8")
    assert Path(result["path"]).is_file()
    assert result["format"] == "svg"
    assert result["scene_type"] == "fact_card"
    assert result["source_ids"] == ["source-1", "source-2"]
    assert "&lt;an important&gt;" in svg
    assert "<an important>" not in svg
    assert "source-1, source-2" in svg


def test_fact_scene_card_records_exact_asset_sha256(tmp_path):
    import hashlib

    path = tmp_path / "fact.svg"
    result = create_story_fact_card(
        headline="A verified headline", fact_text="A source-backed fact.",
        fact_id="fact-1", language="en", story_id="story-1",
        source_ids=["source-1"], attribution="Original Planet Today graphic",
        output_path=path, approved=True,
    )

    expected = hashlib.sha256(path.read_bytes()).hexdigest()
    assert result["asset_sha256"] == expected


def test_title_card_records_integrity_hash_and_source_provenance(tmp_path):
    import hashlib

    path = tmp_path / "title.svg"
    result = create_story_title_card(
        headline="An approved bilingual newsroom headline",
        language="en", story_id="story-1", source_ids=["source-1"],
        attribution="Original Planet Today graphic", output_path=path, approved=True,
    )

    assert result["asset_sha256"] == hashlib.sha256(path.read_bytes()).hexdigest()
    assert result["source_ids"] == ["source-1"]
    assert result["dimensions"] == [1280, 720]



def test_fact_scene_rejects_text_that_would_overlap_provenance_footer(tmp_path):
    # Six wrapped lines leave insufficient clearance above the provenance footer.
    long_fact = " ".join(["fact"] * 60)
    with pytest.raises(ValueError, match="too long"):
        create_story_fact_card(
            headline="A verified headline", fact_text=long_fact,
            fact_id="fact-1", language="en", story_id="story-1",
            source_ids=["source-1"], attribution="Original Planet Today graphic",
            output_path=tmp_path / "overflow.svg", approved=True,
        )

def test_title_card_rejects_headline_that_would_be_silently_truncated(tmp_path):
    long_headline = " ".join(["headline"] * 20)
    with pytest.raises(ValueError, match="too long"):
        create_story_title_card(
            headline=long_headline, language="en", story_id="story-1",
            source_ids=["source-1"], attribution="Original Planet Today graphic",
            output_path=tmp_path / "long-title.svg", approved=True,
        )



def test_generated_visual_manifest_records_conservative_rights_status(tmp_path):
    title = create_story_title_card(
        headline="Reviewed title", language="en", story_id="story-1",
        source_ids=["source-1"], attribution="Original Planet Today graphic",
        output_path=tmp_path / "title.svg", approved=True,
    )
    fact = create_story_fact_card(
        headline="Reviewed title", fact_text="A supported fact.",
        fact_id="fact-1", language="en", story_id="story-1",
        source_ids=["source-1"], attribution="Original Planet Today graphic",
        output_path=tmp_path / "fact.svg", approved=True,
    )

    for asset in (title, fact):
        assert asset["asset_origin"] == "original_generated_svg"
        assert asset["third_party_assets"] == []
        assert asset["rights_review_status"] == "OWNER_REVIEW_REQUIRED"
        assert asset["publication_eligible"] is False
