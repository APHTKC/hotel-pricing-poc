from pathlib import Path

import pytest
import yaml


WORKFLOW = Path(".github/workflows/daily-capella.yml")
PUBLISH_WORKFLOW = Path(".github/workflows/publish-dashboard.yml")


def test_daily_workflow_avoids_top_of_hour_schedule() -> None:
    workflow = WORKFLOW.read_text(encoding="utf-8")

    assert 'cron: "17 22 * * *"' in workflow
    assert 'cron: "0 22 * * *"' not in workflow
    assert 'cron: "43 7 * * *"' in workflow
    assert "github.event.schedule == '43 7 * * *'" in workflow
    assert "steps.official_rates.outputs.has_new_rates == 'true'" in workflow
    assert "if: needs.collect.outputs.publish_ready == 'true'" in workflow


def test_only_official_collection_receives_priority_mode() -> None:
    collect = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))["jobs"]["collect"]
    assert "PRIORITY_ONLY" not in collect["env"]
    scoped_steps = {
        step.get("id"): step["env"]["PRIORITY_ONLY"]
        for step in collect["steps"]
        if "PRIORITY_ONLY" in step.get("env", {})
    }
    assert scoped_steps == {"official_rates": "${{ env.RECOVERY_ONLY }}"}


def test_daily_workflow_allows_release_validation_to_finish() -> None:
    workflow = WORKFLOW.read_text(encoding="utf-8")

    assert "timeout-minutes: 60" in workflow
    assert "timeout-minutes: 30" not in workflow
    assert "enough room to save" in workflow


def test_daily_workflow_pins_playwright_supported_runner() -> None:
    workflow = WORKFLOW.read_text(encoding="utf-8")

    assert "runs-on: ubuntu-24.04" in workflow
    assert "runs-on: ubuntu-latest" not in workflow
    assert "Playwright release cannot install Chromium" in workflow


def test_daily_workflow_rebases_before_generating_dashboard_shards() -> None:
    workflow = WORKFLOW.read_text(encoding="utf-8")

    checkpoint = workflow.index("- name: Checkpoint collected source data")
    pull = workflow.index("git pull --rebase origin main", checkpoint)
    build = workflow.index("- name: Build static dashboard data")
    save = workflow.index("- name: Save new rate history")
    push = workflow.index("git push", save)

    assert checkpoint < pull < build < save < push


def test_daily_workflow_checkpoints_only_authoritative_collector_outputs() -> None:
    workflow = WORKFLOW.read_text(encoding="utf-8")
    checkpoint = workflow.split("- name: Checkpoint collected source data", 1)[1].split(
        "- name: Build static dashboard data", 1
    )[0]

    assert "git add data/rates " in checkpoint
    assert "data/adapter_health.json" in checkpoint
    assert "public/data/fx.json" in checkpoint
    assert "git add public/data" not in checkpoint


def test_daily_workflow_tests_before_each_commit_and_before_pages_upload() -> None:
    workflow = WORKFLOW.read_text(encoding="utf-8")

    source_test = workflow.index("- name: Validate collected source data")
    checkpoint = workflow.index("- name: Checkpoint collected source data")
    release_test = workflow.index("- name: Validate release artifacts")
    save = workflow.index("- name: Save new rate history")
    upload = workflow.index("- name: Upload dashboard")

    assert source_test < checkpoint
    assert release_test < save < upload
    assert workflow.count("run: python -m pytest -q") == 2


def test_daily_workflow_builds_and_commits_verified_parquet_mirror() -> None:
    workflow = WORKFLOW.read_text(encoding="utf-8")

    deduplicate = workflow.index("python -m scripts.deduplicate_rate_history")
    warehouse = workflow.index("python -m scripts.build_rate_warehouse")
    static = workflow.index("python -m scripts.build_static_data")
    release_test = workflow.index("- name: Validate release artifacts")
    save = workflow.index("- name: Save new rate history")

    assert deduplicate < warehouse < static < release_test < save
    assert "git add data/rates data/warehouse data/adapter_health.json public/data" in workflow


def test_daily_workflow_finalizes_catalog_before_content_hash_manifest() -> None:
    workflow = WORKFLOW.read_text(encoding="utf-8")

    catalog = workflow.index("python -m scripts.build_hotel_catalog")
    static = workflow.index("python -m scripts.build_static_data")
    release_test = workflow.index("- name: Validate release artifacts")

    assert catalog < static < release_test


def test_dashboard_publish_is_blocked_by_full_test_suite() -> None:
    workflow = PUBLISH_WORKFLOW.read_text(encoding="utf-8")

    install = workflow.index("- name: Install project")
    test = workflow.index("- name: Validate dashboard release")
    metadata = workflow.index("- name: Generate deployment metadata")
    upload = workflow.index("uses: actions/upload-pages-artifact@v5")

    assert install < test < metadata < upload
    assert "run: python -m pytest -q" in workflow
    assert '      - "public/**"' in workflow
    assert '.github/workflows/publish-dashboard.yml' not in workflow
    assert "  publish:\n    needs: build" in workflow


def test_pages_workflows_verify_the_public_build_after_deployment() -> None:
    for path in (WORKFLOW, PUBLISH_WORKFLOW):
        workflow = path.read_text(encoding="utf-8")
        deploy = workflow.index("uses: actions/deploy-pages@v5")
        verify = workflow.index("python -m scripts.verify_pages_deployment")

        assert deploy < verify
        assert '--url "${{ steps.deployment.outputs.page_url }}"' in workflow
        assert '--expected-run "$GITHUB_RUN_ID"' in workflow
        if path == WORKFLOW:
            assert '--expected-build "${GITHUB_SHA::7}"' in workflow
        else:
            assert '--expected-build "${RELEASE_SHA::7}"' in workflow


def test_dashboard_publish_uses_current_main_for_delayed_push_events() -> None:
    workflow = PUBLISH_WORKFLOW.read_text(encoding="utf-8")
    build, publish = workflow.split("\n  publish:", 1)

    assert "ref: refs/heads/main" in build
    assert 'release_sha=$(git rev-parse HEAD)' in build
    assert 'GITHUB_SHA="$release_sha" python -m scripts.build_site_meta' in build
    assert 'echo "release_sha=$release_sha" >> "$GITHUB_OUTPUT"' in build
    assert "release_sha: ${{ steps.metadata.outputs.release_sha }}" in build
    assert "ref: ${{ needs.build.outputs.release_sha }}" in publish
    assert "RELEASE_SHA: ${{ needs.build.outputs.release_sha }}" in publish


def test_pages_artifact_upload_and_deployment_use_separate_jobs() -> None:
    daily = WORKFLOW.read_text(encoding="utf-8")
    publish = PUBLISH_WORKFLOW.read_text(encoding="utf-8")

    assert "  publish:\n    needs: collect" in daily
    assert "  publish:\n    needs: build" in publish
    for workflow in (daily, publish):
        upload = workflow.index("uses: actions/upload-pages-artifact@v5")
        publish_job = workflow.index("\n  publish:", upload)
        deploy = workflow.index("uses: actions/deploy-pages@v5", publish_job)
        assert upload < publish_job < deploy


@pytest.mark.parametrize("path", sorted(WORKFLOW.parent.glob("probe-*.yml")), ids=str)
def test_live_probe_requires_manual_dispatch_and_compatible_runner(path):
    workflow = yaml.load(path.read_text(encoding="utf-8"), Loader=yaml.BaseLoader)
    assert set(workflow["on"]) == {"workflow_dispatch"}
    for job in workflow["jobs"].values():
        assert job["runs-on"] == "ubuntu-24.04"


@pytest.mark.parametrize("cron, observed, expected, seconds", [
    ("17 22 * * *", "2027-01-01T01:17:00Z", "2027-01-01T06:17:00+08:00", 10800),
    ("43 7 * * *", "2026-12-21T15:43:00+08:00", "2026-12-21T15:43:00+08:00", 0),
])
def test_collection_timing_uses_actual_daily_slots(cron, observed, expected, seconds):
    from datetime import datetime
    from scripts.collection_timing import collection_timing

    workflow = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    assert {"cron": cron} in workflow[True]["schedule"]
    steps = workflow["jobs"]["collect"]["steps"]
    step = next(s for s in steps if s.get("run") == "python -m scripts.collection_timing")
    assert step["continue-on-error"] is True
    assert step["if"] == "github.event_name == 'schedule' && github.run_attempt == '1'"
    result = collection_timing(cron, datetime.fromisoformat(observed))
    assert result["latest_slot_taipei"] == expected
    assert result["seconds_since_slot"] == seconds


def test_shangrila_probe_reports_install_stage_and_only_uploads_existing_output():
    path = WORKFLOW.parent / "probe-shangrila-taipei.yml"
    workflow = yaml.load(path.read_text(encoding="utf-8"), Loader=yaml.BaseLoader)
    steps = workflow["jobs"]["probe"]["steps"]
    runs = [step.get("run") for step in steps]
    pip = runs.index("python -m pip install -r requirements.txt")
    chromium = runs.index("python -m playwright install --with-deps chromium")
    probe = runs.index("python -m scripts.run_shangrila_once")
    assert pip < chromium < probe
    output = steps[probe]["env"]["LOCAL_DATA_PATH"]
    upload = next(step for step in steps if step.get("uses", "").startswith("actions/upload-artifact@"))
    assert upload["with"]["path"] == output
    assert f"hashFiles('{output}') != ''" in upload["if"]
    assert "!cancelled()" in upload["if"]
