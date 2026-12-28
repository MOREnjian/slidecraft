from pathlib import Path
from uuid import UUID

from slidecraft_backend.domain.schemas import FileArtifactData
from slidecraft_backend.persistence.database import Database
from slidecraft_backend.rendering.presentation import PresentationRenderer
from slidecraft_backend.services.artifact_service import ArtifactService
from slidecraft_backend.services.presentation_service import PresentationService


class ExportService:
    """Render the current persisted slides into a new PPTX artifact."""

    def __init__(
        self,
        database: Database,
        artifact_storage_dir: str | Path,
        renderer: PresentationRenderer | None = None,
    ) -> None:
        self.presentations = PresentationService(database)
        self.artifacts = ArtifactService(database, artifact_storage_dir)
        self.renderer = renderer or PresentationRenderer()

    def export_presentation(self, presentation_id: UUID) -> FileArtifactData:
        presentation = self.presentations.get_presentation(presentation_id)
        plan = self.presentations.get_plan(presentation_id)
        pptx = self.renderer.render(plan)
        return self.artifacts.store_pptx(
            presentation_id=presentation.id,
            title=presentation.title,
            data=pptx,
        )
