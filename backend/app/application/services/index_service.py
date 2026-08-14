import uuid
import structlog
from sqlalchemy.ext.asyncio import AsyncSession
from app.domain.models import IndexJob, Repository
from app.core.exceptions import NotFoundException
# from app.workers.tasks import run_index_job

logger = structlog.get_logger(__name__)

class IndexService:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def submit_index_job(self, repository_id: uuid.UUID) -> IndexJob:
        logger.bind(repository_id=str(repository_id))
        
        job = IndexJob(
            id=uuid.uuid4(),
            repository_id=repository_id,
            status="PENDING"
        )
        self.session.add(job)
        await self.session.commit()
        await self.session.refresh(job)
        
        # run_index_job.delay(str(job.id))
        logger.info("Index job submitted", job_id=str(job.id))
        return job
