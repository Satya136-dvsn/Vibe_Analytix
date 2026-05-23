"""
app/ingestion/processor.py
==========================
Unified interface for ingesting code from various sources.
Coordinates validation, processing, and generating the final IngestionResult.
"""

import os
import tempfile
from typing import Optional, BinaryIO
from typing import Optional, BinaryIO

from app.interfaces import IngestionResult, SourceType
from app.ingestion.github import ingest_github_repo
from app.ingestion.zip_upload import ingest_zip_file
from app.ingestion.file_upload import ingest_single_file

class IngestionProcessor:
    """
    Main processor for handling ingestion requests.
    """
    
    def __init__(self, base_temp_dir: Optional[str] = None):
        self.base_temp_dir = base_temp_dir or tempfile.gettempdir()
        
    def process_github_url(self, repo_url: str) -> IngestionResult:
        """Process a GitHub repository URL."""
        temp_dir = tempfile.mkdtemp(dir=self.base_temp_dir, prefix="vibe_gh_")
        try:
            return ingest_github_repo(repo_url, temp_dir)
        except Exception as e:
            import shutil
            if os.path.exists(temp_dir):
                shutil.rmtree(temp_dir)
            raise e
            
    def process_zip_upload(self, file_path: str, filename: str) -> IngestionResult:
        """Process an uploaded ZIP file from a local path."""
        temp_dir = tempfile.mkdtemp(dir=self.base_temp_dir, prefix="vibe_zip_")
        try:
            with open(file_path, "rb") as f:
                return ingest_zip_file(f, filename, temp_dir)
        except Exception as e:
            import shutil
            if os.path.exists(temp_dir):
                shutil.rmtree(temp_dir)
            raise e
            
    def process_file_upload(self, file_path: str, filename: str) -> IngestionResult:
        """Process a single file upload from a local path."""
        temp_dir = tempfile.mkdtemp(dir=self.base_temp_dir, prefix="vibe_file_")
        try:
            with open(file_path, "rb") as f:
                return ingest_single_file(f, filename, temp_dir)
        except Exception as e:
            import shutil
            if os.path.exists(temp_dir):
                shutil.rmtree(temp_dir)
            raise e

