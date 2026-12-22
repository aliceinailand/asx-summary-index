# ASX Summary Index

Inspired by Alison Scorpion Tools deterministic text summarization and pattern extraction tool - part of the Alison Scorpion ecosystem.

## Overview

ASX Summary Index is a Linux desktop application that provides deterministic text analysis inspired by Alison Scorpion Tools, including `findex`, `fpatterns`, and `fread` concepts for repository analysis.

## Features

- **Text Input**: Paste text directly or import from PDF, TXT, MD, or DOCX files
- **Tag-Based Filtering**: Optional user tags guide extraction; automatic pattern detection when tags are absent
- **Complexity Levels**:
  - Simpled: Basic statistics + top patterns
  - Moderate: Patterns + sections + basic extraction
  - Detailed: Full findex + structured report
- **Output Types**:
  - Summary: Concise summary format
  - Explanation: Adds explanatory header
  - Report: Full report formatting
- **Export Options**: TXT, Markdown, PDF
- **Sidecar File Exclusion**: Automatically excludes fmerge/findex sidecar files (AI-generated metadata)

## Deterministic Design

This tool follows Alison Scorpion's record-first principles:

- **Pattern Detection**: Regex-based, deterministic pattern matching (emails, phones, URLs, dates, money, citations, headings)
- **Entity Extraction**: Rule-based extraction from detected patterns
- **Summarization**: Uses `lede` library for deterministic extractive summarization (no LLM, reproducible output)
- **Exclusion**: AI-sidecar files (fmerge/findex outputs) are automatically excluded from analysis

## Dependencies

### Required
- Python 3.10+
- PyQt6 (GUI framework)

### Optional (for extended functionality)
- `pymupdf` (PyMuPDF) - PDF import
- `python-docx` - DOCX import
- `markdown` - Markdown export
- `reportlab` - PDF export
- `lede` - Deterministic extractive summarization

## Installation

```bash
# Create virtual environment
python3 -m venv venv
source venv/bin/activate

# Install base dependencies
pip install PyQt6

# Install optional dependencies
pip install pymupdf python-docx markdown reportlab lede
```

## Usage

```bash
# Run the application
python ftools_gui.py
```

## Architecture

### Core Components

- `PatternDetector`: Deterministic regex-based pattern detection
- `FIndex`: findex-inspired file content indexer
- `TextAnalyzer`: Combines findex, fpatterns, and summarization
- `FToolsGUI`: PyQt6 desktop interface

### Sidecar File Exclusion

Files matching these patterns are automatically excluded as AI-sidecar data:
- `-index.txt`, `-index.manifest.json`, `-read-receipt.json`
- `.hardened.`, `.verify.json`, `.verify-receipt.`, `.quiz.txt`
- `fmerge_merged`, `amerge_merged`, `asxmerge_merged`
- `fmerge_added.tsv`, `fmerge_skipped.tsv`, `fmerge_summary.json`

These files are generated for AI consumption and should not be analyzed as source content.

## Session Continuity

See `/home/alice/.agents/devin/asx-summary-index_session_notes.md` for continuity information. If token exhaustion occurs, instruct the next AI to read the devin session notes to continue work.

## License

Internal use - Alison Scorpion ecosystem.

## Related Projects

- [Alison Scorpion](https://github.com/aliceinailand/alisonscorpion) - Main project repository
- FTools Search - Inspiration for findex/fpatterns concepts
