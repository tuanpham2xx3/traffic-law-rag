import base64

import pytest

from traffic_rag.backup.crypto import decode_backup_key
from traffic_rag.backup.manifest import BackupManifestError, load_backup_manifest
from traffic_rag.backup.runner import (
    copy_backup_to_r2_like_dir,
    create_backup_from_dump_dir,
    download_backup_from_s3,
    restore_backup_to_dir,
    upload_backup_to_s3,
    write_restore_evidence,
    write_success_health,
)


def _key() -> bytes:
    return decode_backup_key(base64.b64encode(bytes(range(32))).decode("ascii"))


def _dump_dir(tmp_path):
    dump_dir = tmp_path / "dump"
    dump_dir.mkdir()
    (dump_dir / "roles.sql").write_text("-- roles\n", encoding="utf-8")
    (dump_dir / "schema.sql").write_text("create table public.be13(id integer primary key);\n", encoding="utf-8")
    (dump_dir / "data.sql").write_text("insert into public.be13 values (1);\n", encoding="utf-8")
    return dump_dir


class _FakeS3Client:
    def __init__(self) -> None:
        self.objects: dict[tuple[str, str], bytes] = {}

    def upload_file(self, filename: str, bucket: str, key: str) -> None:
        with open(filename, "rb") as handle:
            self.objects[(bucket, key)] = handle.read()

    def download_file(self, bucket: str, key: str, filename: str) -> None:
        data = self.objects[(bucket, key)]
        with open(filename, "wb") as handle:
            handle.write(data)


def test_be13_backup_encrypts_manifest_and_restores_dump_files(tmp_path) -> None:
    backup_dir = tmp_path / "backup"
    manifest = create_backup_from_dump_dir(
        dump_dir=_dump_dir(tmp_path),
        output_dir=backup_dir,
        backup_id="20260630T120000Z-release-40573a8",
        release_id="40573a8",
        r2_prefix="supabase-backups/latest",
        key=_key(),
        migration_versions=("001", "006"),
    )

    assert (backup_dir / "manifest.json").is_file()
    assert load_backup_manifest(backup_dir / "manifest.json").backup_id == manifest.backup_id
    assert b"create table" not in (backup_dir / "schema.sql.gz.enc").read_bytes()

    restore_dir = tmp_path / "restore"
    restored = restore_backup_to_dir(backup_dir=backup_dir, restore_dir=restore_dir, key=_key())

    assert restored.backup_id == manifest.backup_id
    assert (restore_dir / "roles.sql").read_text(encoding="utf-8") == "-- roles\n"
    assert "create table public.be13" in (restore_dir / "schema.sql").read_text(encoding="utf-8")
    assert "insert into public.be13" in (restore_dir / "data.sql").read_text(encoding="utf-8")


def test_be13_restore_rejects_tampered_or_wrong_key_backup(tmp_path) -> None:
    backup_dir = tmp_path / "backup"
    create_backup_from_dump_dir(
        dump_dir=_dump_dir(tmp_path),
        output_dir=backup_dir,
        backup_id="20260630T120000Z-release-40573a8",
        release_id="40573a8",
        r2_prefix="supabase-backups/latest",
        key=_key(),
    )

    with pytest.raises(Exception):
        restore_backup_to_dir(backup_dir=backup_dir, restore_dir=tmp_path / "wrong", key=b"1" * 32)

    artifact = backup_dir / "data.sql.gz.enc"
    artifact.write_bytes(artifact.read_bytes() + b"tamper")
    with pytest.raises(BackupManifestError, match="size mismatch"):
        restore_backup_to_dir(backup_dir=backup_dir, restore_dir=tmp_path / "tampered", key=_key())


def test_be13_local_r2_copy_health_and_restore_evidence_are_safe(tmp_path) -> None:
    backup_dir = tmp_path / "backup"
    manifest = create_backup_from_dump_dir(
        dump_dir=_dump_dir(tmp_path),
        output_dir=backup_dir,
        backup_id="20260630T120000Z-release-40573a8",
        release_id="40573a8",
        r2_prefix="supabase-backups/latest",
        key=_key(),
    )
    target = copy_backup_to_r2_like_dir(backup_dir=backup_dir, r2_root=tmp_path / "r2", manifest=manifest)
    restore_dir = tmp_path / "restore"
    restore_backup_to_dir(backup_dir=backup_dir, restore_dir=restore_dir, key=_key())
    write_restore_evidence(tmp_path / "evidence.json", manifest=manifest, restore_dir=restore_dir)
    write_success_health(path=tmp_path / "health.json", manifest=manifest, restore_drill_at=manifest.created_at)

    rendered = (tmp_path / "evidence.json").read_text(encoding="utf-8") + (tmp_path / "health.json").read_text(encoding="utf-8")
    assert (target / "manifest.json").is_file()
    assert "postgres://" not in rendered
    assert "secret" not in rendered.casefold()
    assert "content" not in rendered.casefold()


def test_be13_s3_upload_and_fetch_round_trip_uses_versioned_prefix(tmp_path) -> None:
    backup_dir = tmp_path / "backup"
    manifest = create_backup_from_dump_dir(
        dump_dir=_dump_dir(tmp_path),
        output_dir=backup_dir,
        backup_id="20260630T120000Z-release-40573a8",
        release_id="40573a8",
        r2_prefix="supabase-backups/2026/06/30/20260630T120000Z-release-40573a8",
        key=_key(),
    )
    client = _FakeS3Client()

    uploaded = upload_backup_to_s3(
        backup_dir=backup_dir,
        manifest=manifest,
        bucket="traffic-rag-private",
        endpoint_url="https://example.r2.cloudflarestorage.com",
        aws_access_key_id="access",
        aws_secret_access_key="secret",
        client=client,
    )

    assert "supabase-backups/latest/manifest.json" in uploaded
    fetched_dir = tmp_path / "fetched"
    fetched = download_backup_from_s3(
        output_dir=fetched_dir,
        bucket="traffic-rag-private",
        endpoint_url="https://example.r2.cloudflarestorage.com",
        aws_access_key_id="access",
        aws_secret_access_key="secret",
        prefix="supabase-backups/latest",
        client=client,
    )

    assert fetched.backup_id == manifest.backup_id
    restore_dir = tmp_path / "restore-from-r2"
    restore_backup_to_dir(backup_dir=fetched_dir, restore_dir=restore_dir, key=_key())
    assert "insert into public.be13" in (restore_dir / "data.sql").read_text(encoding="utf-8")
