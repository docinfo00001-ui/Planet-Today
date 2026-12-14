import pytest
from planet_today.visual_assets import create_story_title_card


def test_creates_bangla_unicode_svg_with_story_and_source_provenance(tmp_path):
    result = create_story_title_card(headline="সংসদে জলবায়ু বিল পাস", language="bn",
        story_id="story-1", source_ids=["src-1"], attribution="Original Planet Today graphic",
        output_path=tmp_path / "bn.svg", approved=True)
    text = (tmp_path / "bn.svg").read_text(encoding="utf-8")
    assert "সংসদে জলবায়ু বিল পাস" in text
    assert "story-1" in text and "src-1" in text
    assert "<foreignObject" not in text
    assert "<tspan" in text
    assert result["format"] == "svg" and result["approved"] is True


def test_refuses_unapproved_story(tmp_path):
    with pytest.raises(ValueError, match="approved"):
        create_story_title_card(headline="Test", language="en", story_id="s1",
            source_ids=["src"], attribution="Original graphic", output_path=tmp_path / "x.svg")


def test_refuses_missing_source_or_attribution(tmp_path):
    with pytest.raises(ValueError, match="source"):
        create_story_title_card(headline="Test", language="en", story_id="s1",
            source_ids=[], attribution="Original graphic", output_path=tmp_path / "x.svg", approved=True)
    with pytest.raises(ValueError, match="attribution"):
        create_story_title_card(headline="Test", language="en", story_id="s1",
            source_ids=["src"], attribution="", output_path=tmp_path / "x.svg", approved=True)
