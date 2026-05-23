"""
app/ingestion/file_upload.py
============================
Handles ingestion of a single file upload.
Enforces 5 MB limit and extension whitelist.
"""

import os
import hashlib
from typing import BinaryIO
from app.interfaces import IngestionResult, SourceType
from app.ingestion.tier import classify_tier

class FileIngestionError(Exception):
    pass

ALLOWED_EXTENSIONS = {
    '.py', '.js', '.ts', '.tsx', '.jsx', '.java', '.c', '.cpp', '.h', '.hpp',
    '.cs', '.go', '.rs', '.rb', '.php', '.swift', '.kt', '.sh', '.md', '.txt'
}

def ingest_single_file(file_stream: BinaryIO, original_filename: str, temp_dir: str) -> IngestionResult:
    """
    Saves a single file into temp_dir.
    Enforces 5 MB size limit and extension whitelist.
    """
    ext = os.path.splitext(original_filename)[1].lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise FileIngestionError(f"File extension {ext} not allowed")

    file_content = file_stream.read()
    
    if len(file_content) > 5 * 1024 * 1024:
        raise FileIngestionError("File exceeds 5 MB limit")

    fingerprint = hashlib.sha256(file_content).hexdigest()
    
    file_path = os.path.join(temp_dir, os.path.basename(original_filename))
    with open(file_path, 'wb') as f:
        f.write(file_content)

    total_size = len(file_content)
    file_count = 1
    total_loc = 0

    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            total_loc = sum(1 for _ in f)
    except UnicodeDecodeError:
        pass

    tier = classify_tier(total_loc)

    return IngestionResult(
        source_type=SourceType.FILE,
        temp_dir=temp_dir,
        fingerprint=fingerprint,
        total_size_bytes=total_size,
        file_count=file_count,
        repo_tier=tier,
        total_loc=total_loc,
        original_filename=original_filename
    )
