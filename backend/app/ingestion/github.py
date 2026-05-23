"""
app/ingestion/github.py
=======================
Handles shallow cloning of GitHub repositories for ingestion.
Implements the 500 MB guard and extracts the HEAD SHA fingerprint.
"""

import os
import subprocess
import shutil
from typing import Optional
from app.interfaces import IngestionResult, SourceType, Repository_Tier
from app.ingestion.tier import classify_tier

class GithubIngestionError(Exception):
    """Raised when GitHub ingestion fails."""
    pass

def ingest_github_repo(repo_url: str, temp_dir: str) -> IngestionResult:
    """
    Clones a GitHub repository shallowly and returns an IngestionResult.
    Enforces a 500 MB size limit after cloning.
    """
    # 1. Shallow clone the repo
    try:
        subprocess.run(
            ["git", "clone", "--depth", "1", repo_url, temp_dir],
            check=True,
            capture_output=True,
            text=True
        )
    except subprocess.CalledProcessError as e:
        raise GithubIngestionError(f"Failed to clone repository: {e.stderr}")

    # 2. Get HEAD SHA for fingerprint
    try:
        result = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=temp_dir,
            check=True,
            capture_output=True,
            text=True
        )
        fingerprint = result.stdout.strip()
    except subprocess.CalledProcessError:
        fingerprint = "unknown"

    # Remove the .git directory to save space and avoid parsing git objects
    git_dir = os.path.join(temp_dir, ".git")
    if os.path.exists(git_dir):
        shutil.rmtree(git_dir)

    # 3. Calculate total size, LOC, and file count
    total_size = 0
    file_count = 0
    total_loc = 0

    for root, _, files in os.walk(temp_dir):
        for file in files:
            file_path = os.path.join(root, file)
            # Skip symlinks to avoid infinite loops or escaping temp dir
            if os.path.islink(file_path):
                continue
            
            try:
                size = os.path.getsize(file_path)
                total_size += size
                file_count += 1
                
                # Check 500 MB limit
                if total_size > 500 * 1024 * 1024:
                    raise GithubIngestionError("Repository exceeds 500 MB limit")

                # Basic LOC count (excluding binary files)
                try:
                    with open(file_path, 'r', encoding='utf-8') as f:
                        lines = sum(1 for _ in f)
                        total_loc += lines
                except UnicodeDecodeError:
                    pass # Skip binary files for LOC counting
                    
            except OSError:
                pass # Skip files that can't be accessed

    tier = classify_tier(total_loc)

    return IngestionResult(
        source_type=SourceType.GITHUB,
        temp_dir=temp_dir,
        fingerprint=fingerprint,
        total_size_bytes=total_size,
        file_count=file_count,
        repo_tier=tier,
        total_loc=total_loc,
        repo_url=repo_url
    )
