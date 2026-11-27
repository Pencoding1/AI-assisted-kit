"""Phase 0 unit tests for doctor.py environment checks and NTFS junction."""

from __future__ import annotations

from pathlib import Path

from core.scripts import doctor


def _create_mock_vieneu_snapshot(vieneu_dir: Path) -> None:
    for rel in doctor.REQUIRED_VIENEU_FILES:
        p = vieneu_dir / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(b"ok")


def test_doctor_phase0_passes_with_mock_store_and_junction(tmp_path: Path, monkeypatch) -> None:
    repo_root = tmp_path / "repo"
    media_root = tmp_path / "media"
    repo_root.mkdir()
    media_root.mkdir()

    vieneu_dir = media_root / "models" / "vienue-v3-turbo-enhanced"
    whisper_dir = media_root / "models" / "whisper"
    whisper_dir.mkdir(parents=True)
    _create_mock_vieneu_snapshot(vieneu_dir)

    monkeypatch.setenv("MEDIA_STORE_ROOT", str(media_root))
    monkeypatch.setenv("VIENEU_MODEL_DIR", str(vieneu_dir))
    monkeypatch.setenv("WHISPER_MODEL_DIR", str(whisper_dir))

    # Simulate Phase 0 when xelatex is absent: should WARN, not FAIL
    monkeypatch.setattr(
        doctor,
        "check_xelatex_vietnamese",
        lambda phase: doctor.CheckResult(
            "xelatex_dvisvgm",
            "FAIL" if phase >= 1 else "WARN",
            "mock missing xelatex",
        ),
    )

    recorded_cmds: list[list[str]] = []

    def fake_run_cmd(cmd: list[str], cwd: Path | None = None) -> tuple[int, str, str]:
        recorded_cmds.append(cmd)
        if len(cmd) >= 5 and cmd[2] == "mklink" and cmd[3] == "/J":
            Path(cmd[4]).mkdir(parents=True, exist_ok=True)
            return 0, "Junction created", ""
        return 0, "ok", ""

    monkeypatch.setattr(doctor, "_run_cmd", fake_run_cmd)

    rc_phase0, results0 = doctor.run_doctor(phase=0, repo_root=repo_root, media_root=media_root)
    assert rc_phase0 == 0
    junction = repo_root / "core" / "remotion" / "public" / "media"
    assert ["cmd", "/c", "mklink", "/J", str(junction), str(media_root)] in recorded_cmds
    assert any(r.name == "ntfs_junction" and r.status == "OK" for r in results0)

    rc_phase1, _ = doctor.run_doctor(phase=1, repo_root=repo_root, media_root=media_root)
    assert rc_phase1 == 1


def test_ensure_media_junction_fails_on_wrong_target(tmp_path: Path) -> None:
    repo_root = tmp_path / "repo"
    media_root = tmp_path / "media"
    wrong_dir = repo_root / "core" / "remotion" / "public" / "media"
    media_root.mkdir()
    wrong_dir.mkdir(parents=True)

    res = doctor.ensure_media_junction(repo_root=repo_root, media_root=media_root)
    assert res.status == "FAIL"
    assert "khác với" in res.detail
