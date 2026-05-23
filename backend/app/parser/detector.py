"""
app/parser/detector.py
======================
Heuristics-based language detector.
Detects programming language from file extension, content, or both.
"""

import os
from typing import Optional

EXTENSION_MAP = {
    '.py': 'python',
    '.js': 'javascript',
    '.jsx': 'javascript', # Typically processed with same JS parser or Babel in some setups, Tree-sitter has a javascript grammar. 
    '.ts': 'typescript',
    '.tsx': 'tsx',
    '.java': 'java',
    '.c': 'c',
    '.cpp': 'cpp',
    '.h': 'c', # Ambiguous, defaults to C
    '.hpp': 'cpp',
    '.cs': 'c_sharp',
    '.go': 'go',
    '.rs': 'rust',
    '.rb': 'ruby',
    '.php': 'php',
    '.swift': 'swift',
    '.kt': 'kotlin',
    '.sh': 'bash',
    '.bash': 'bash'
}

def detect_language(file_path: str, content: Optional[bytes] = None) -> str:
    """
    Detects the programming language of a file based on its extension.
    If the extension is not mapped, returns 'unknown'.
    """
    ext = os.path.splitext(file_path)[1].lower()
    
    if ext in EXTENSION_MAP:
        return EXTENSION_MAP[ext]
        
    # Content-based detection could be added here for files without extensions,
    # e.g., looking for shebangs like `#!/bin/bash`
    if content:
        try:
            first_line = content.split(b'\n', 1)[0].decode('utf-8', errors='ignore').strip()
            if first_line.startswith('#!'):
                if 'python' in first_line:
                    return 'python'
                if 'bash' in first_line or 'sh' in first_line:
                    return 'bash'
                if 'ruby' in first_line:
                    return 'ruby'
                if 'node' in first_line:
                    return 'javascript'
        except Exception:
            pass
            
    return 'unknown'
