import json
from pathlib import Path

import pytest

from tools.eval.final_research_snapshot import allowed, copy_plan, make_plan, verify


def fixture_plan(tmp_path):
    root = tmp_path / "source"
    relative = "reports/final-acceptance/E2/research.json"
    source = root / relative
    source.parent.mkdir(parents=True)
    source.write_text(json.dumps({"source": "/original/remote/path", "sha256": "keep-original"}), encoding="utf-8")
    return root, source, make_plan(root, [relative])


def test_plan_read_only_and_byte_preserving_copy(tmp_path):
    root, source, plan = fixture_plan(tmp_path)
    destination = tmp_path / "new"
    assert not destination.exists()
    before = source.read_bytes()
    manifest = copy_plan(plan, destination)
    assert source.read_bytes() == before
    assert (destination / manifest["files"][0]["copied_path"]).read_bytes() == before
    assert manifest["files"][0]["original_absolute_path"] == str(source)
    assert verify(destination) == {"verified": True, "file_count": 1, "accepted_release": False}
    assert "NOT a standalone deployable" in (destination / "README.md").read_text()


def test_existing_destination_never_overwritten(tmp_path):
    _, _, plan = fixture_plan(tmp_path)
    destination = tmp_path / "existing"
    destination.mkdir()
    marker = destination / "user.txt"
    marker.write_text("untouched")
    with pytest.raises(FileExistsError):
        copy_plan(plan, destination)
    assert marker.read_text() == "untouched"


def test_drift_rejected_before_destination_created(tmp_path):
    _, source, plan = fixture_plan(tmp_path)
    source.write_text("changed")
    destination = tmp_path / "new"
    with pytest.raises(ValueError, match="changed"):
        copy_plan(plan, destination)
    assert not destination.exists()


@pytest.mark.parametrize("path", [".env", "phapluat.pem", "reports/final-acceptance/E2/secret.pem",
    "reports/final-acceptance/E2/browser/cookies.json", "reports/final-acceptance/E2/traces/x.json",
    "reports/old-campaign/report.json", "../escape.json", "C:/secret.json", "tools/deploy/auth.py",
    "reports/final-acceptance/E3/unknown.json", "reports/final-acceptance/E2/x.har"])
def test_denied_paths(path):
    assert not allowed(path)


def test_secret_marker_rejected_without_content_in_error(tmp_path):
    root, source, _ = fixture_plan(tmp_path)
    source.write_text(json.dumps({"access_" + "token": "private-" + "credential-0123456789"}))
    with pytest.raises(ValueError, match="credential") as error:
        make_plan(root, [source.relative_to(root).as_posix()])
    assert "0123456789" not in str(error.value)


def test_tampered_plan_path_rejected(tmp_path):
    _, _, plan = fixture_plan(tmp_path)
    plan["files"][0]["copied_path"] = "../escape.json"
    with pytest.raises(ValueError, match="unsafe"):
        copy_plan(plan, tmp_path / "new")


def test_duplicate_plan_rows_rejected(tmp_path):
    _, _, plan = fixture_plan(tmp_path)
    plan["files"].append(dict(plan["files"][0]))
    with pytest.raises(ValueError, match="Duplicate"):
        copy_plan(plan, tmp_path / "new")


def test_missing_source_rejected(tmp_path):
    with pytest.raises(ValueError, match="Missing"):
        make_plan(tmp_path, ["reports/final-acceptance/E2/missing.json"])


def test_wrong_corpus_rejected(tmp_path):
    from tools.eval.final_research_snapshot import CORPUS
    path = tmp_path / CORPUS
    path.parent.mkdir(parents=True)
    path.write_text("{}\n")
    with pytest.raises(ValueError, match="5612"):
        make_plan(tmp_path, [CORPUS])


@pytest.mark.parametrize("mutation", ["copy", "readme", "extra"])
def test_verify_detects_modifications(tmp_path, mutation):
    _, _, plan = fixture_plan(tmp_path)
    destination = tmp_path / "new"
    manifest = copy_plan(plan, destination)
    path = destination / (manifest["files"][0]["copied_path"] if mutation == "copy" else "README.md" if mutation == "readme" else "extra.json")
    path.write_text("changed")
    with pytest.raises(ValueError):
        verify(destination)


def test_cli_copy_requires_explicit_execute(monkeypatch):
    from tools.eval.final_research_snapshot import main
    monkeypatch.setattr("sys.argv", ["snapshot", "copy"])
    with pytest.raises(SystemExit) as error:
        main()
    assert error.value.code == 2


def test_default_plan_skips_unsupported_and_denied_campaign_artifacts(tmp_path,monkeypatch):
    import tools.eval.final_research_snapshot as mod
    monkeypatch.setattr(mod,'EXTRAS',())
    monkeypatch.setattr(mod,'OPTIONAL_EXTRAS',('tools/eval/helper.py','tools/eval/missing.py'))
    for relative,data in {
        'reports/final-acceptance/E2/report.json':'{}',
        'reports/final-acceptance/E2/image.png':'binary',
        'reports/final-acceptance/E2/archive.zip':'binary',
        'reports/final-acceptance/E2/.env':'secret',
        'reports/final-acceptance/E2/browser/cookies.json':'secret',
        'reports/final-acceptance/E2/run.log':'private log',
        'tools/eval/helper.py':'# helper\n',
    }.items():
        path=tmp_path/relative;path.parent.mkdir(parents=True,exist_ok=True);path.write_text(data)
    plan=mod.make_plan(tmp_path)
    assert {r['original_path'] for r in plan['files']}=={'reports/final-acceptance/E2/report.json','tools/eval/helper.py'}
    assert plan['selection_counts']=={'selected_files':2,'selected_bytes':sum(r['bytes'] for r in plan['files']),'excluded_campaign_artifacts':5}


def test_default_plan_does_not_silently_skip_secrets_in_allowed_report(tmp_path,monkeypatch):
    import tools.eval.final_research_snapshot as mod
    monkeypatch.setattr(mod,'EXTRAS',());monkeypatch.setattr(mod,'OPTIONAL_EXTRAS',())
    path=tmp_path/'reports/final-acceptance/E2/report.json'
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps({'access_'+'token':'secret-value-01234567890'}))
    with pytest.raises(ValueError,match='credential'):mod.make_plan(tmp_path)
