import hashlib
import json
import os
import shutil
import sqlite3
import subprocess
import tarfile
import tempfile
from pathlib import Path, PurePosixPath

import httpx


rag = Path("/rag")
db_folder = Path("/data/app_db")
qdrant = "http://qdrant:6333"
expected_files = {"backup.json", "qdrant.snapshot", "rag-data.tar.gz", "rag_app.db"}
backup_archive = Path("/backup/backup.tar.gz")
ready = rag / ".windows-initialized"


def restore(backup):
    manifest = {}
    for line in (backup / "SHA256SUMS").read_text().splitlines():
        digest, name = line.split("  ", 1)
        if name not in expected_files or name in manifest:
            raise SystemExit(f"Mục checksum không hợp lệ: {name}")
        manifest[name] = digest
    if manifest.keys() != expected_files:
        raise SystemExit("Thiếu tệp trong danh sách checksum.")
    for name, digest in manifest.items():
        with (backup / name).open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != digest:
                raise SystemExit(f"Sai checksum: {name}")

    metadata = json.loads((backup / "backup.json").read_text())
    collection = os.environ["QDRANT_COLLECTION"]
    if metadata["collection"] != collection:
        raise SystemExit("QDRANT_COLLECTION khác tên collection trong bản sao.")
    if any(rag.iterdir()) or any(db_folder.iterdir()):
        raise SystemExit("Volume RAG hoặc SQLite đã có dữ liệu. Hãy dùng dự án Compose mới.")
    with sqlite3.connect(f"file:{backup / 'rag_app.db'}?mode=ro&immutable=1", uri=True) as conn:
        if conn.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise SystemExit("SQLite không vượt qua kiểm tra toàn vẹn.")

    with tarfile.open(backup / "rag-data.tar.gz") as archive:
        members = {}
        for member in archive:
            path = PurePosixPath(member.name)
            if not path.parts and member.isdir():
                continue
            if not member.isfile() or len(path.parts) != 1 or path.name not in {
                ".embed_checkpoint.json", "chunks.jsonl", "chunks_summary.json", "parents.jsonl",
            } or path.name in members:
                raise SystemExit(f"Mục RAG không hợp lệ: {member.name}")
            members[path.name] = member
        if not {"chunks.jsonl", "parents.jsonl"} <= members.keys():
            raise SystemExit("Thiếu chunks.jsonl hoặc parents.jsonl.")

        with httpx.Client(base_url=qdrant, timeout=180) as client:
            if client.get("/").raise_for_status().json()["version"] != metadata["qdrant_version"]:
                raise SystemExit("Phiên bản Qdrant khác phiên bản tạo snapshot.")
            collection_url = f"/collections/{collection}"
            existing = client.get(collection_url)
            if existing.status_code == 200:
                raise SystemExit("Collection đã tồn tại. Hãy dùng dự án Compose mới.")
            if existing.status_code != 404:
                existing.raise_for_status()
            with (backup / "qdrant.snapshot").open("rb") as snapshot:
                client.post(
                    collection_url + "/snapshots/upload",
                    params={"priority": "snapshot", "wait": "true"},
                    files={"snapshot": ("qdrant.snapshot", snapshot, "application/octet-stream")},
                ).raise_for_status()
            count = client.post(collection_url + "/points/count", json={"exact": True})
            restored = count.raise_for_status().json()["result"]["count"]
            if restored != metadata["points_count"]:
                raise SystemExit(f"Số điểm Qdrant không khớp: {restored}.")

        for name, member in members.items():
            with archive.extractfile(member) as source, (rag / name).open("xb") as target:
                shutil.copyfileobj(source, target)

    fd = os.open(db_folder / "rag_app.db", os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    with (backup / "rag_app.db").open("rb") as source, os.fdopen(fd, "wb") as target:
        shutil.copyfileobj(source, target)
    print(f"Khôi phục {restored:,} điểm Qdrant, dữ liệu truy xuất và SQLite.")


def restore_archive():
    archive_members = {
        f"tlu-rag-windows-cd79703/private/{name}": name
        for name in expected_files | {"SHA256SUMS"}
    }
    with tempfile.TemporaryDirectory() as directory, tarfile.open(backup_archive) as archive:
        backup = Path(directory)
        for path, name in archive_members.items():
            member = archive.getmember(path)
            if not member.isfile():
                raise SystemExit(f"Mục sao lưu không phải tệp thường: {name}")
            with archive.extractfile(member) as source, (backup / name).open("xb") as target:
                shutil.copyfileobj(source, target)
        restore(backup)


def main():
    backup_id = None
    if backup_archive.is_file():
        with backup_archive.open("rb") as stream:
            backup_id = hashlib.file_digest(stream, "sha256").hexdigest()
    if ready.is_file():
        if backup_id and ready.read_text().strip() != backup_id:
            raise SystemExit("Dữ liệu đã được khởi tạo. Dùng dự án Compose mới để khôi phục bản sao khác.")
        return
    if backup_id:
        restore_archive()
    else:
        subprocess.run(["/app/scripts/docker_ingest.sh"], check=True)
    ready.write_text(backup_id or "git-corpus")


if __name__ == "__main__":
    main()
