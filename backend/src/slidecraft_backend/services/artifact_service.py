from pathlib import Path
from uuid import UUID, uuid4

from sqlalchemy import select

from slidecraft_backend.domain.errors import ApplicationError
from slidecraft_backend.domain.schemas import FileArtifactData
from slidecraft_backend.persistence.database import Database, utc_now
from slidecraft_backend.persistence.orm import (
    FileArtifactRecord,
    PresentationRecord,
)

PPTX_MEDIA_TYPE = "application/vnd.openxmlformats-officedocument.presentationml.presentation"
_WINDOWS_RESERVED_NAMES = {
    "AUX",
    "CON",
    "NUL",
    "PRN",
    *{f"COM{index}" for index in range(1, 10)},
    *{f"LPT{index}" for index in range(1, 10)},
}


class ArtifactNotFoundError(ApplicationError):
    code = "ARTIFACT_NOT_FOUND"
    http_status = 404

    def __init__(self, artifact_id: UUID) -> None:
        self.artifact_id = artifact_id
        super().__init__(f"文件产物 {artifact_id} 不存在或不可访问。")


class ArtifactService:
    def __init__(self, database: Database, storage_dir: str | Path) -> None:
        self.database = database
        self.storage_dir = Path(storage_dir).expanduser().resolve()

    def store_pptx(
        self,
        *,
        presentation_id: UUID,
        title: str,
        data: bytes,
    ) -> FileArtifactData:
        if not data:
            raise ValueError("Cannot store an empty PPTX artifact.")

        artifact_id = uuid4()
        target = (self.storage_dir / f"{artifact_id}.pptx").resolve()
        if not target.is_relative_to(self.storage_dir):
            raise ValueError("Artifact path escaped the storage directory.")

        self.storage_dir.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as output:
            output.write(data)

        now = utc_now()
        record = FileArtifactRecord(
            id=str(artifact_id),
            presentation_id=str(presentation_id),
            file_path=str(target),
            original_filename=safe_presentation_filename(title),
            created_at=now,
            file_size=len(data),
        )
        try:
            with self.database.transaction() as session:
                session.add(record)
                session.flush()
                return self._to_data(record)
        except Exception:
            target.unlink(missing_ok=True)
            raise

    def get_artifact(self, artifact_id: UUID) -> FileArtifactData:
        with self.database.session() as session:
            record = session.get(FileArtifactRecord, str(artifact_id))
            if record is None:
                raise ArtifactNotFoundError(artifact_id)
            return self._to_data(record)

    def get_latest_for_task(self, task_id: UUID) -> FileArtifactData | None:
        with self.database.session() as session:
            record = session.scalar(
                select(FileArtifactRecord)
                .join(PresentationRecord)
                .where(PresentationRecord.task_id == str(task_id))
                .order_by(FileArtifactRecord.created_at.desc())
                .limit(1)
            )
            return self._to_data(record) if record is not None else None

    def resolve_download(
        self,
        artifact_id: UUID,
    ) -> tuple[Path, FileArtifactData]:
        artifact = self.get_artifact(artifact_id)
        candidate = Path(artifact.file_path).expanduser().resolve()
        if not candidate.is_relative_to(self.storage_dir) or not candidate.is_file():
            raise ArtifactNotFoundError(artifact_id)
        return candidate, artifact

    @staticmethod
    def _to_data(record: FileArtifactRecord) -> FileArtifactData:
        return FileArtifactData(
            id=UUID(record.id),
            presentation_id=UUID(record.presentation_id),
            file_path=record.file_path,
            original_filename=record.original_filename,
            created_at=record.created_at,
            file_size=record.file_size,
        )


def safe_presentation_filename(title: str) -> str:
    cleaned = "".join(char if char.isalnum() or char in {" ", "-", "_"} else "_" for char in title)
    cleaned = " ".join(cleaned.split()).strip(" ._-")
    if not cleaned:
        cleaned = "presentation"
    cleaned = cleaned[:120].rstrip(" ._-") or "presentation"
    if cleaned.upper() in _WINDOWS_RESERVED_NAMES:
        cleaned = f"presentation-{cleaned}"
    return f"{cleaned}.pptx"
