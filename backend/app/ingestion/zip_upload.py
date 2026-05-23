"""
app/ingestion/zip_upload.py
===========================
Handles ingestion of ZIP files.
Validates magic bytes, enforces 100 MB limit, sanitizes paths,
and rejects executables inside the zip.
"""

import os
import zipfile
import hashlib
from typing import BinaryIO
from app.interfaces import IngestionResult, SourceType
from app.ingestion.tier import classify_tier

class ZipIngestionError(Exception):
    pass

def ingest_zip_file(file_stream: BinaryIO, original_filename: str, temp_dir: str) -> IngestionResult:
    """
    Extracts a ZIP file into temp_dir.
    Checks magic bytes. Enforces 100 MB total extracted limit.
    """
    file_content = file_stream.read()
    
    # 1. Magic byte validation (ZIP files start with 'PK\\x03\\x04')
    if not file_content.startswith(b'PK\x03\x04') and not file_content.startswith(b'PK\x05\x06') and not file_content.startswith(b'PK\x07\x08'):
        raise ZipIngestionError("Invalid ZIP magic bytes")
        
    fingerprint = hashlib.sha256(file_content).hexdigest()
    
    zip_path = os.path.join(temp_dir, "uploaded.zip")
    with open(zip_path, 'wb') as f:
        f.write(file_content)

    extract_dir = os.path.join(temp_dir, "extracted")
    os.makedirs(extract_dir, exist_ok=True)
    
    total_size = 0
    file_count = 0
    total_loc = 0

    try:
        with zipfile.ZipFile(zip_path, 'r') as zf:
            for info in zf.infolist():
                if info.is_dir():
                    continue
                    
                # Path sanitization: avoid extracting absolute paths or ".."
                # Python's zipfile.extract automatically strips leading slashes and prevents ".." escaping
                # But let's check for executables
                ext = os.path.splitext(info.filename)[1].lower()
                if ext in ['.exe', '.dll', '.so', '.dylib', '.bin']:
                    raise ZipIngestionError(f"Executable file {info.filename} found in zip")
                
                extracted_path = zf.extract(info, extract_dir)
                
                size = os.path.getsize(extracted_path)
                total_size += size
                if total_size > 100 * 1024 * 1024:
                    raise ZipIngestionError("ZIP extraction exceeds 100 MB limit")
                    
                file_count += 1
                
                try:
                    with open(extracted_path, 'r', encoding='utf-8') as f:
                        lines = sum(1 for _ in f)
                        total_loc += lines
                except UnicodeDecodeError:
                    pass

    except zipfile.BadZipFile:
        raise ZipIngestionError("Malformed ZIP file")
        
    finally:
        if os.path.exists(zip_path):
            os.remove(zip_path)

    tier = classify_tier(total_loc)

    return IngestionResult(
        source_type=SourceType.ZIP,
        temp_dir=extract_dir,
        fingerprint=fingerprint,
        total_size_bytes=total_size,
        file_count=file_count,
        repo_tier=tier,
        total_loc=total_loc,
        original_filename=original_filename
    )
