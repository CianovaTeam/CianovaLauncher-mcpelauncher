"""Structural checks for .github/workflows/release.yml.

These do not run the workflow; they guard the invariants that broke before:
every job that reads `env.VERSION` must resolve it, version.json is published
only after release+appimage, and the version is stamped in both build jobs.
"""
import pathlib
import re

import pytest

WORKFLOW = pathlib.Path(__file__).resolve().parents[1] / ".github" / "workflows" / "release.yml"


@pytest.fixture(scope="module")
def jobs():
    """Split the `jobs:` section into {job_name: block_text}."""
    text = WORKFLOW.read_text(encoding="utf-8")
    _, _, jobs_text = text.partition("\njobs:\n")
    assert jobs_text, "no se encontró la sección jobs:"

    result, current = {}, None
    for line in jobs_text.splitlines():
        header = re.match(r"^  ([a-z][\w-]*):\s*$", line)
        if header:
            current = header.group(1)
            result[current] = []
        elif current is not None:
            result[current].append(line)
    return {name: "\n".join(lines) for name, lines in result.items()}


def test_expected_jobs_exist(jobs):
    assert {"release", "appimage", "publish"} <= set(jobs)


@pytest.mark.parametrize("job", ["release", "appimage", "publish"])
def test_every_job_resolves_the_version(jobs, job):
    """`env.VERSION` is written by GITHUB_ENV; each job needs its own step."""
    assert "name: Resolve version" in jobs[job]


@pytest.mark.parametrize("job", ["release", "appimage"])
def test_build_jobs_stamp_the_version(jobs, job):
    assert "name: Stamp version into build" in jobs[job]


def test_publish_waits_for_release_and_appimage(jobs):
    needs = re.search(r"needs:\s*\[([^\]]+)\]", jobs["publish"])
    assert needs, "publish debe declarar needs:"
    assert {n.strip() for n in needs.group(1).split(",")} == {"release", "appimage"}


def test_version_json_is_published_by_the_last_job(jobs):
    assert "Update version.json" in jobs["publish"]
    for job in ("release", "appimage"):
        assert "Update version.json" not in jobs[job]


def test_changelog_extraction_uses_full_version(jobs):
    step = jobs["release"]
    assert "VERSION_NUM=\"${VERSION#v}\"" in step
    # El bug original recortaba el patch (4.0.0 -> 4.0).
    assert "${CHANGELOG_SECTION%.*}" not in step


def test_tag_push_triggers_the_workflow():
    text = WORKFLOW.read_text(encoding="utf-8")
    assert re.search(r"^  push:\n    tags:\n      - 'v\*'", text, re.MULTILINE)


def test_validate_job_gates_release(jobs):
    """El gate barato (tests + changelog) corre antes de cualquier build."""
    assert "validate" in jobs
    assert re.search(r"^    needs:\s*validate\s*$", jobs["release"], re.MULTILINE)
    assert "pytest (offscreen)" in jobs["validate"]


def test_validate_checks_the_changelog_section(jobs):
    assert "Docs/Changelog.md" in jobs["validate"]
    assert "## [$VERSION_NUM]" in jobs["validate"]


def test_release_workflow_serializes_runs():
    """Dos tags no deben pisarse version.json ni flatpak-app."""
    text = WORKFLOW.read_text(encoding="utf-8")
    assert re.search(
        r"^concurrency:\n  group: release\n  cancel-in-progress: false", text, re.MULTILINE
    )


def test_publish_uses_the_release_environment(jobs):
    """La puerta de aprobación humana se configura sobre el environment `release`."""
    assert re.search(r"^\s+environment:\s*release\s*$", jobs["publish"], re.MULTILINE)


def test_flatpak_repo_deploy_targets_flatpak_app_without_accumulating(jobs):
    """repo_dist se publica en flatpak-app y no arrastra builds antiguos."""
    deploy = jobs["release"]
    assert "external_repository: CianovaTeam/flatpak-app" in deploy
    assert "publish_branch: main" in deploy
    assert "publish_dir: ./repo_dist" in deploy
    assert "destination_dir: ./repo_dist" in deploy
    assert "personal_token: ${{ secrets.FLATPAK_APP_TOKEN }}" in deploy
    assert re.search(r"^\s+keep_files:\s*false\s*$", deploy, re.MULTILINE)


def test_appimage_embeds_update_information_for_gearlever_and_appimageupdate(jobs):
    """El AppImage debe poder autoactualizarse (GearLever/AppImageUpdate)."""
    appimage = jobs["appimage"]
    assert "zsync" in appimage  # provee zsyncmake para generar el delta
    assert "--updateinformation" in appimage
    assert (
        "gh-releases-zsync|CianovaTeam|CianovaLauncher-mcpelauncher|latest|"
        "CianovaLauncher-*-x86_64.AppImage.zsync"
    ) in appimage


def test_appimage_uploads_zsync_asset_alongside_appimage(jobs):
    appimage = jobs["appimage"]
    # Release + artefacto de dry-run deben incluir ambos ficheros.
    assert appimage.count("CianovaLauncher-${{ env.VERSION }}-x86_64.AppImage.zsync") >= 2
    assert "test -f \"CianovaLauncher-${VERSION}-x86_64.AppImage.zsync\"" in appimage
    assert "files: |" in appimage
