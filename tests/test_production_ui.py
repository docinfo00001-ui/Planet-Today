from planet_today.production_ui import collect_review_artifacts, should_offer_retry


def test_review_required_package_is_not_offered_for_retry():
    outcome = {"status": "REVIEW_REQUIRED"}
    assert should_offer_retry("draft-1", "draft-1", outcome) is False


def test_blocked_package_is_offered_for_retry():
    outcome = {"status": "BLOCKED_AUDIO"}
    assert should_offer_retry("draft-1", "draft-1", outcome) is True


def test_newly_selected_draft_is_offered_for_first_run():
    assert should_offer_retry("draft-2", "draft-1", {"status": "REVIEW_REQUIRED"}) is True


def test_collect_review_artifacts_includes_mp4_captions_audio_and_manifest(tmp_path):
    paths = {}
    for name in ("en.mp4", "en.srt", "en.wav", "bn.mp4", "bn.srt", "bn.wav", "review.json"):
        path = tmp_path / name
        path.write_bytes(b"test")
        paths[name] = str(path)

    outcome = {
        "review_manifest_path": paths["review.json"],
        "videos": {
            "en": {"path": paths["en.mp4"]},
            "bn": {"path": paths["bn.mp4"]},
        },
        "captions": {
            "en": {"path": paths["en.srt"]},
            "bn": {"path": paths["bn.srt"]},
        },
        "preview": {"assets": {"audio": {
            "en": {"path": paths["en.wav"]},
            "bn": {"path": paths["bn.wav"]},
        }}},
    }

    artifacts = collect_review_artifacts(outcome)

    assert {item["path"] for item in artifacts} == set(paths.values())
    assert len(artifacts) == 7
