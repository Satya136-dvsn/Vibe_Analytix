import os
import shutil
from typing import Optional

from celery import Task
from app.celery_app import celery_app
from app.api.store import store
from app.diagrams import generate_diagrams
from app.explanations import generate_explanations
from app.ingestion.processor import IngestionProcessor
from app.interfaces import JobState, SourceType
from app.knowledge import build_knowledge
from app.llm.backend import LLMBackend
from app.parser.ast_parser import parse_repository
from app.analysis.engine import run_analysis
from app.logger import get_logger

logger = get_logger(__name__)

def _safe_rmtree(path: str) -> None:
    try:
        if path and os.path.exists(path):
            shutil.rmtree(path, ignore_errors=True)
    except Exception:
        # Cleanup must never crash the job runner in MVP.
        pass

@celery_app.task(name="app.pipeline.tasks.run_pipeline", bind=True)
def run_pipeline(self: Task, job_id: str, repo_url: Optional[str] = None, file_path: Optional[str] = None, source_type: Optional[str] = None, filename: Optional[str] = None) -> None:
    """
    Background runner for VibeAnalytix pipeline jobs.
    Runs via Celery.
    """
    log = logger.bind(job_id=job_id, task_id=self.request.id)
    log.info("Job pipeline started", repo_url=repo_url, source_type=source_type)
    
    store.update_job_state(job_id, state=JobState.INGESTING)
    proc = IngestionProcessor()
    ingestion = None
    
    try:
        # 1. INGESTION
        if repo_url:
            ingestion = proc.process_github_url(repo_url)
        elif file_path and source_type and filename:
            if source_type == SourceType.ZIP.value:
                ingestion = proc.process_zip_upload(file_path, filename)
            else:
                ingestion = proc.process_file_upload(file_path, filename)
        else:
            raise ValueError("Invalid pipeline arguments: must provide repo_url or file_path with source_type")

        # 2. PARSING
        store.update_job_state(job_id, state=JobState.PARSING)
        log.info("Parsing repository")
        parsed = parse_repository(ingestion.temp_dir)
        
        # 3. ANALYSIS
        store.update_job_state(job_id, state=JobState.ANALYSING)
        log.info("Running semantic analysis")
        analysis = run_analysis(parsed)
        
        # 4. KNOWLEDGE GRAPH
        store.update_job_state(job_id, state=JobState.BUILDING_KNOWLEDGE)
        log.info("Building knowledge graph")
        knowledge = build_knowledge(analysis)
        
        # 5. DIAGRAMS
        store.update_job_state(job_id, state=JobState.GENERATING_DIAGRAMS)
        log.info("Generating Mermaid diagrams")
        diagrams = generate_diagrams(knowledge, analysis)
        
        # 6. EXPLANATIONS
        store.update_job_state(job_id, state=JobState.EXPLAINING)
        log.info("Generating LLM explanations")
        explanation = generate_explanations(knowledge, analysis, diagrams, llm_backend=LLMBackend())

        # 7. COMPLETION
        store.set_job_results(job_id, diagrams=diagrams, explanation=explanation)
        store.update_job_state(job_id, state=JobState.COMPLETED)
        log.info("Job pipeline completed successfully")
        
    except Exception as e:
        log.exception("Job pipeline failed", error=str(e))
        store.update_job_state(job_id, state=JobState.FAILED, error_message=f"{type(e).__name__}: {e}")
    finally:
        # Cleanup extracted temp directories (privacy invariant)
        try:
            if ingestion and hasattr(ingestion, 'temp_dir') and ingestion.temp_dir:
                temp_dir = ingestion.temp_dir
                parent = os.path.dirname(temp_dir)
                _safe_rmtree(parent if os.path.basename(temp_dir) == "extracted" else temp_dir)
        except Exception:
            pass
        
        # Cleanup uploaded source file if it was a file upload
        try:
            if file_path and os.path.exists(file_path):
                os.remove(file_path)
        except Exception:
            pass
