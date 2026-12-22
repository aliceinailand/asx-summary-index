#!/usr/bin/env python3
"""
ASX Summary Index - Deterministic text analysis tool
Inspired by Alison Scorpion Tools (findex, fpatterns, fread concepts)
Provides deterministic pattern detection, text indexing, and summarization.

Author: Alison Scorpion
License: Internal use
"""

import sys
import re
import json
import hashlib
import os
from pathlib import Path
from datetime import datetime
from dataclasses import dataclass, asdict
from typing import List, Dict, Optional, Tuple
from enum import Enum

from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QTextEdit, QLineEdit, QComboBox, QPushButton, QLabel, QSplitter,
    QFileDialog, QMessageBox, QGroupBox, QCheckBox, QFileDialog,
    QStatusBar, QProgressBar
)
from PyQt6.QtCore import Qt, QThread, pyqtSignal
from PyQt6.QtGui import QTextCursor, QFont

# Try to import optional dependencies
try:
    import pymupdf  # PyMuPDF for PDF
    HAS_PYMUPDF = True
except ImportError:
    HAS_PYMUPDF = False

try:
    from docx import Document
    HAS_DOCX = True
except ImportError:
    HAS_DOCX = False

try:
    import markdown
    HAS_MARKDOWN = True
except ImportError:
    HAS_MARKDOWN = False

try:
    from reportlab.lib.pagesizes import letter
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
    from reportlab.lib.units import inch
    HAS_REPORTLAB = True
except ImportError:
    HAS_REPORTLAB = False

# Try to import lede for deterministic summarization
try:
    from lede import summarize, SummaryResult
    HAS_LEDE = True
except ImportError:
    HAS_LEDE = False


class ComplexityLevel(Enum):
    SIMPLE = "Simple"
    MODERATE = "Moderate"
    DETAILED = "Detailed"


class OutputType(Enum):
    SUMMARY = "Summary"
    EXPLANATION = "Explanation"
    REPORT = "Report"


@dataclass
class PatternMatch:
    pattern_type: str
    text: str
    position: Tuple[int, int]
    confidence: float


@dataclass
class FIndexResult:
    source_file: str
    char_count: int
    word_count: int
    line_count: int
    paragraph_count: int
    patterns: List[PatternMatch]
    sections: List[str]
    entities: Dict[str, List[str]]
    sha256: str


class PatternDetector:
    """Deterministic pattern detection inspired by fpatterns"""

    # Predefined patterns (regex-based, deterministic)
    PATTERNS = {
        "email": r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}',
        "phone": r'\b\d{3}[-.]?\d{3}[-.]?\d{4}\b|\(\d{3}\)\s*\d{3}[-.]?\d{4}',
        "url": r'https?://[^\s<>"{}|\\^`\[\]]+',
        "date": r'\b\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b|\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*[\s,]+\d{1,2}[,]+\s+\d{4}\b',
        "money": r'\$\s*\d+(?:,\d{3})*(?:\.\d{2})?',
        "percentage": r'\d+(?:\.\d+)?%',
        "citation": r'\b[A-Z][a-z]+\s+\d+:\d+\b|\b\d+\s*[A-Z][a-z]+\s+\d+\b',
        "heading": r'^(#{1,6}\s.+|^[A-Z][A-Z\s]{5,}$)',
    }

    def __init__(self):
        self.compiled_patterns = {
            name: re.compile(pattern, re.IGNORECASE | re.MULTILINE)
            for name, pattern in self.PATTERNS.items()
        }

    def detect_patterns(self, text: str) -> List[PatternMatch]:
        """Detect all patterns in text deterministically"""
        matches = []
        for pattern_name, pattern in self.compiled_patterns.items():
            for match in pattern.finditer(text):
                matches.append(PatternMatch(
                    pattern_type=pattern_name,
                    text=match.group(),
                    position=(match.start(), match.end()),
                    confidence=1.0  # Regex matches are deterministic
                ))
        # Sort by position for deterministic output
        matches.sort(key=lambda m: m.position[0])
        return matches

    def detect_sections(self, text: str) -> List[str]:
        """Detect section headings"""
        lines = text.split('\n')
        sections = []
        for i, line in enumerate(lines):
            stripped = line.strip()
            # Heading patterns: markdown #, all caps, centered-looking
            if (stripped.startswith('#') or
                (stripped.isupper() and len(stripped) > 3 and len(stripped) < 80) or
                (stripped.endswith(':') and len(stripped) < 100)):
                sections.append(f"Line {i+1}: {stripped}")
        return sections

    def extract_entities(self, text: str) -> Dict[str, List[str]]:
        """Extract entities by pattern type"""
        matches = self.detect_patterns(text)
        entities = {}
        for match in matches:
            if match.pattern_type not in entities:
                entities[match.pattern_type] = []
            if match.text not in entities[match.pattern_type]:
                entities[match.pattern_type].append(match.text)
        return entities


class FIndex:
    """findex-inspired file content indexer"""

    def __init__(self):
        self.pattern_detector = PatternDetector()

    def index_text(self, text: str, source_file: str = "<pasted>") -> FIndexResult:
        """Index text content deterministically"""
        sha256 = hashlib.sha256(text.encode('utf-8')).hexdigest()
        char_count = len(text)
        word_count = len(text.split())
        line_count = len(text.split('\n'))
        paragraph_count = len([p for p in text.split('\n\n') if p.strip()])

        patterns = self.pattern_detector.detect_patterns(text)
        sections = self.pattern_detector.detect_sections(text)
        entities = self.pattern_detector.extract_entities(text)

        return FIndexResult(
            source_file=source_file,
            char_count=char_count,
            word_count=word_count,
            line_count=line_count,
            paragraph_count=paragraph_count,
            patterns=patterns,
            sections=sections,
            entities=entities,
            sha256=sha256
        )


class FRead:
    """fread-inspired repository structure analyzer"""

    EXCLUDED_DIRS = {".git", ".hg", ".svn", "node_modules", "vendor", "dist", "build",
                      "target", ".venv", "venv", "env", "__pycache__", ".pytest_cache",
                      ".ruff_cache", ".tox", ".idea", ".vscode", "coverage"}

    CODE_EXTS = {".py", ".pyw", ".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".go", ".rs",
                 ".sh", ".bash", ".zsh", ".c", ".h", ".cc", ".cpp", ".hpp", ".java", ".kt"}

    LANG_MAP = {
        ".py": "Python", ".pyw": "Python", ".js": "JavaScript", ".jsx": "JavaScript",
        ".ts": "TypeScript", ".tsx": "TypeScript", ".mjs": "JavaScript", ".cjs": "JavaScript",
        ".go": "Go", ".rs": "Rust", ".sh": "Shell", ".bash": "Shell", ".zsh": "Shell",
        ".c": "C", ".h": "C/C++", ".cc": "C++", ".cpp": "C++", ".hpp": "C++",
        ".java": "Java", ".kt": "Kotlin",
    }

    def __init__(self):
        self.pattern_detector = PatternDetector()

    def scan_directory(self, directory: str) -> Dict[str, any]:
        """Scan directory and return structure analysis"""
        dir_path = Path(directory)
        if not dir_path.exists() or not dir_path.is_dir():
            return {"error": "Invalid directory"}

        results = {
            "total_files": 0,
            "code_files": 0,
            "languages": {},
            "file_structure": [],
            "patterns": {},
            "total_size_bytes": 0
        }

        for root, dirs, files in os.walk(dir_path):
            # Filter excluded directories
            dirs[:] = [d for d in dirs if d not in self.EXCLUDED_DIRS]

            for file in files:
                file_path = Path(root) / file
                rel_path = file_path.relative_to(dir_path)

                results["total_files"] += 1
                results["total_size_bytes"] += file_path.stat().st_size

                ext = file_path.suffix.lower()
                if ext in self.CODE_EXTS:
                    results["code_files"] += 1
                    lang = self.LANG_MAP.get(ext, "Other")
                    results["languages"][lang] = results["languages"].get(lang, 0) + 1

                    # Try to read and analyze code file
                    try:
                        if file_path.stat().st_size < 1024 * 1024:  # Under 1MB
                            text = file_path.read_text(encoding='utf-8', errors='replace')
                            patterns = self.pattern_detector.detect_patterns(text)
                            for match in patterns:
                                ptype = match.pattern_type
                                results["patterns"][ptype] = results["patterns"].get(ptype, 0) + 1
                    except Exception:
                        pass

                results["file_structure"].append(str(rel_path))

        return results


class TextAnalyzer:
    """Text analysis engine combining findex, fpatterns, fread, and summarization"""

    def __init__(self):
        self.findex = FIndex()
        self.fread = FRead()
        self.has_lede = HAS_LEDE

    def simpled_summary(self, text: str, tags: Optional[List[str]] = None) -> str:
        """Simple level: basic statistics + top patterns"""
        result = self.findex.index_text(text)

        output = ["=== SIMPLE ANALYSIS ===\n"]
        output.append(f"Source: {result.source_file}")
        output.append(f"Characters: {result.char_count}")
        output.append(f"Words: {result.word_count}")
        output.append(f"Lines: {result.line_count}")
        output.append(f"Paragraphs: {result.paragraph_count}")
        output.append(f"SHA256: {result.sha256}")

        if tags:
            output.append(f"\n=== USER TAGS ===")
            output.extend(tags)
        else:
            output.append(f"\n=== AUTO-DETECTED PATTERNS ===")
            for pattern_type, items in result.entities.items():
                output.append(f"{pattern_type}: {', '.join(items[:5])}")

        # First few lines as preview
        lines = text.split('\n')[:3]
        output.append(f"\n=== CONTENT PREVIEW ===")
        output.extend(lines)

        return "\n".join(output)

    def moderate_summary(self, text: str, tags: Optional[List[str]] = None) -> str:
        """Moderate level: patterns + sections + basic extraction"""
        result = self.findex.index_text(text)

        output = ["=== MODERATE ANALYSIS ===\n"]
        output.append(f"Source: {result.source_file}")
        output.append(f"SHA256: {result.sha256}\n")

        if tags:
            output.append("=== USER TAGS ===")
            output.extend(tags)
            output.append("")

        output.append("=== DETECTED PATTERNS ===")
        for pattern_type, items in result.entities.items():
            output.append(f"{pattern_type}: {', '.join(items)}")

        output.append("\n=== SECTIONS ===")
        if result.sections:
            output.extend(result.sections[:10])
        else:
            output.append("No clear sections detected")

        # Use lede if available, otherwise extractive fallback
        if self.has_lede:
            try:
                summary_result = summarize(text, max_length=1000, mode="default")
                output.append("\n=== EXTRACTIVE SUMMARY ===")
                output.append(summary_result.summary)
            except Exception as e:
                output.append(f"\n=== SUMMARY (fallback) ===")
                output.append("First 500 characters:")
                output.append(text[:500])
        else:
            output.append("\n=== SUMMARY (extractive fallback) ===")
            paragraphs = text.split('\n\n')
            output.extend(paragraphs[:3])

        return "\n".join(output)

    def detailed_report(self, text: str, tags: Optional[List[str]] = None) -> str:
        """Detailed level: full findex + structured report"""
        result = self.findex.index_text(text)

        output = ["=== DETAILED REPORT ===\n"]
        output.append(f"Source: {result.source_file}")
        output.append(f"Analysis Date: {datetime.now().isoformat()}")
        output.append(f"SHA256: {result.sha256}\n")

        output.append("=== FILE METRICS ===")
        output.append(f"Characters: {result.char_count}")
        output.append(f"Words: {result.word_count}")
        output.append(f"Lines: {result.line_count}")
        output.append(f"Paragraphs: {result.paragraph_count}\n")

        if tags:
            output.append("=== USER TAGS ===")
            output.extend(tags)
            output.append("")

        output.append("=== ENTITY EXTRACT ===")
        for pattern_type, items in sorted(result.entities.items()):
            output.append(f"\n{pattern_type.upper()}:")
            for item in items:
                output.append(f"  - {item}")

        output.append("\n=== SECTIONS ===")
        if result.sections:
            output.extend(result.sections)
        else:
            output.append("No clear sections detected")

        output.append("\n=== PATTERN MATCHES ===")
        for match in result.patterns[:20]:
            output.append(f"{match.pattern_type}: {match.text} (pos {match.position[0]}-{match.position[1]})")

        # Use lede for longer summary
        if self.has_lede:
            try:
                summary_result = summarize(text, max_length=2000, mode="coverage")
                output.append("\n=== COMPREHENSIVE SUMMARY ===")
                output.append(summary_result.summary)
            except Exception as e:
                output.append(f"\n=== SUMMARY (fallback) ===")
                paragraphs = text.split('\n\n')
                output.extend(paragraphs[:5])
        else:
            output.append("\n=== SUMMARY (extractive fallback) ===")
            paragraphs = text.split('\n\n')
            output.extend(paragraphs[:5])

        return "\n".join(output)

    def generate_output(self, text: str, complexity: ComplexityLevel,
                      output_type: OutputType, tags: Optional[List[str]] = None) -> str:
        """Generate output based on complexity and output type combination"""

        # Complexity determines how much data to collect
        if complexity == ComplexityLevel.SIMPLED:
            base_output = self.simpled_summary(text, tags)
        elif complexity == ComplexityLevel.MODERATE:
            base_output = self.moderate_summary(text, tags)
        else:  # DETAILED
            base_output = self.detailed_report(text, tags)

        # Output type determines presentation format
        if output_type == OutputType.SUMMARY:
            # Keep as-is (already summary format)
            return base_output
        elif output_type == OutputType.EXPLANATION:
            # Add explanatory header
            return f"""=== EXPLANATION ===
This analysis was generated using FTools-inspired deterministic text processing.

{base_output}

---
Analysis Method:
- Pattern detection: Regex-based (deterministic)
- Entity extraction: Rule-based extraction
- Summarization: {'lede library (deterministic extractive)' if self.has_lede else 'extractive fallback'}
- Complexity level: {complexity.value}
- Output type: {output_type.value}
"""
        else:  # REPORT
            # Add report formatting
            return f"""ASX SUMMARY INDEX REPORT
{'=' * 50}
Generated: {datetime.now().isoformat()}
Complexity: {complexity.value}
Output Type: {output_type.value}

{base_output}

{'=' * 50}
END OF REPORT
"""


class FileImportThread(QThread):
    """Background thread for file imports"""
    finished = pyqtSignal(str, str)  # (text, filename)
    error = pyqtSignal(str)

    def __init__(self, filepath: str):
        super().__init__()
        self.filepath = filepath

    def run(self):
        try:
            path = Path(self.filepath)
            ext = path.suffix.lower()

            if ext == '.pdf':
                if not HAS_PYMUPDF:
                    self.error.emit("PyMuPDF not installed. Cannot import PDFs.")
                    return
                doc = pymupdf.open(self.filepath)
                text = ""
                for page in doc:
                    text += page.get_text()
                doc.close()
                self.finished.emit(text, path.name)

            elif ext == '.txt':
                with open(self.filepath, 'r', encoding='utf-8', errors='replace') as f:
                    text = f.read()
                self.finished.emit(text, path.name)

            elif ext == '.md':
                with open(self.filepath, 'r', encoding='utf-8', errors='replace') as f:
                    text = f.read()
                self.finished.emit(text, path.name)

            elif ext == '.docx':
                if not HAS_DOCX:
                    self.error.emit("python-docx not installed. Cannot import DOCX files.")
                    return
                doc = Document(self.filepath)
                text = "\n".join([p.text for p in doc.paragraphs])
                self.finished.emit(text, path.name)

            else:
                self.error.emit(f"Unsupported file type: {ext}")

        except Exception as e:
            self.error.emit(f"Error importing file: {str(e)}")


class FToolsGUI(QMainWindow):
    """Main FTools GUI application"""

    def __init__(self):
        super().__init__()
        self.analyzer = TextAnalyzer()
        self.current_filename = "<pasted>"
        self.init_ui()

    def init_ui(self):
        self.setWindowTitle("ASX Summary Index")
        self.setGeometry(100, 100, 1200, 800)

        # Central widget
        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)

        # Control panel
        control_panel = QGroupBox("Analysis Controls")
        control_layout = QHBoxLayout()

        # Tags input
        tags_layout = QVBoxLayout()
        tags_layout.addWidget(QLabel("Tags (optional, comma-separated):"))
        self.tags_input = QLineEdit()
        self.tags_input.setPlaceholderText("e.g., legal, contract, email")
        tags_layout.addWidget(self.tags_input)
        control_layout.addLayout(tags_layout)

        # Complexity selector
        complexity_layout = QVBoxLayout()
        complexity_layout.addWidget(QLabel("Complexity:"))
        self.combo_complexity = QComboBox()
        for level in ComplexityLevel:
            self.combo_complexity.addItem(level.value)
        complexity_layout.addWidget(self.combo_complexity)
        control_layout.addLayout(complexity_layout)

        # Output type selector
        output_layout = QVBoxLayout()
        output_layout.addWidget(QLabel("Output Type:"))
        self.combo_output = QComboBox()
        for ot in OutputType:
            self.combo_output.addItem(ot.value)
        output_layout.addWidget(self.combo_output)
        control_layout.addLayout(output_layout)

        # Import button
        self.btn_import = QPushButton("Import File...")
        self.btn_import.clicked.connect(self.import_file)
        control_layout.addWidget(self.btn_import)

        # Analyze button
        self.btn_analyze = QPushButton("Analyze")
        self.btn_analyze.clicked.connect(self.analyze_text)
        control_layout.addWidget(self.btn_analyze)

        control_panel.setLayout(control_layout)
        layout.addWidget(control_panel)

        # Splitter for original text and output
        self.splitter = QSplitter(Qt.Orientation.Horizontal)

        # Original text area
        original_panel = QWidget()
        original_layout = QVBoxLayout(original_panel)
        original_layout.addWidget(QLabel("Original Text:"))
        self.text_input = QTextEdit()
        self.text_input.setPlaceholderText("Paste text here or import a file...")
        original_layout.addWidget(self.text_input)
        self.splitter.addWidget(original_panel)

        # Output area
        output_panel = QWidget()
        output_layout = QVBoxLayout(output_panel)
        output_layout.addWidget(QLabel("Analysis Output:"))
        self.text_output = QTextEdit()
        self.text_output.setReadOnly(True)
        self.text_output.setFont(QFont("Courier", 10))
        output_layout.addWidget(self.text_output)

        # Output buttons
        output_buttons = QHBoxLayout()
        self.btn_copy = QPushButton("Copy")
        self.btn_copy.clicked.connect(self.copy_output)
        output_buttons.addWidget(self.btn_copy)

        self.btn_export = QPushButton("Export As...")
        self.btn_export.clicked.connect(self.export_output)
        output_buttons.addWidget(self.btn_export)

        output_layout.addLayout(output_buttons)
        self.splitter.addWidget(output_panel)

        # Set initial splitter proportions (50/50)
        self.splitter.setSizes([600, 600])
        layout.addWidget(self.splitter)

        # Status bar
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        self.update_status()

    def update_status(self):
        deps = []
        if HAS_PYMUPDF:
            deps.append("PDF")
        if HAS_DOCX:
            deps.append("DOCX")
        if HAS_MARKDOWN:
            deps.append("Markdown")
        if HAS_REPORTLAB:
            deps.append("PDF Export")
        if HAS_LEDE:
            deps.append("lede summarization")

        self.status_bar.showMessage(f"Ready. Imports: {', '.join(deps) if deps else 'Text only'}")

    def import_file(self):
        filepath, _ = QFileDialog.getOpenFileName(
            self,
            "Import File",
            str(Path.home()),
            "Supported Files (*.pdf *.txt *.md *.docx);;All Files (*)"
        )

        if filepath:
            # Check for fmerge sidecar files (AI-sidecar data, should be excluded)
            path = Path(filepath)
            basename = path.name.lower()

            # Skip patterns from FMERGE_SIDECAR_SKIP_LIST
            skip_markers = [
                '-index.txt', '-index.manifest.json', '-read-receipt.json',
                '-read-receipt.txt', '.hardened.', '.verify.json',
                '.verify-receipt.', '.quiz.txt', 'fmerge_merged',
                'amerge_merged', 'asxmerge_merged', 'fmerge_added.tsv',
                'fmerge_skipped.tsv', 'fmerge_summary.json'
            ]

            for marker in skip_markers:
                if marker in basename:
                    QMessageBox.warning(
                        self,
                        "Sidecar File Skipped",
                        f"This file appears to be an AI-sidecar file ({marker}).\n"
                        "These files are generated for AI consumption and should not be analyzed as source content."
                    )
                    return

            self.status_bar.showMessage("Importing file...")
            self.btn_import.setEnabled(False)

            self.import_thread = FileImportThread(filepath)
            self.import_thread.finished.connect(self.on_import_finished)
            self.import_thread.error.connect(self.on_import_error)
            self.import_thread.start()

    def on_import_finished(self, text: str, filename: str):
        self.text_input.setPlainText(text)
        self.current_filename = filename
        self.status_bar.showMessage(f"Imported: {filename}")
        self.btn_import.setEnabled(True)

    def on_import_error(self, error_msg: str):
        QMessageBox.critical(self, "Import Error", error_msg)
        self.status_bar.showMessage("Import failed")
        self.btn_import.setEnabled(True)

    def analyze_text(self):
        text = self.text_input.toPlainText()
        if not text:
            QMessageBox.warning(self, "No Text", "Please enter or import text first.")
            return

        tags_str = self.tags_input.text().strip()
        tags = [t.strip() for t in tags_str.split(',')] if tags_str else None

        complexity = ComplexityLevel(self.combo_complexity.currentText())
        output_type = OutputType(self.combo_output.currentText())

        self.status_bar.showMessage("Analyzing...")
        QApplication.processEvents()

        try:
            output = self.analyzer.generate_output(text, complexity, output_type, tags)
            self.text_output.setPlainText(output)
            self.status_bar.showMessage(f"Analysis complete: {complexity.value} / {output_type.value}")
        except Exception as e:
            QMessageBox.critical(self, "Analysis Error", f"Error during analysis: {str(e)}")
            self.status_bar.showMessage("Analysis failed")

    def copy_output(self):
        output = self.text_output.toPlainText()
        if output:
            clipboard = QApplication.clipboard()
            clipboard.setText(output)
            self.status_bar.showMessage("Copied to clipboard")
        else:
            QMessageBox.warning(self, "No Output", "No analysis output to copy.")

    def export_output(self):
        output = self.text_output.toPlainText()
        if not output:
            QMessageBox.warning(self, "No Output", "No analysis output to export.")
            return

        filepath, selected_filter = QFileDialog.getSaveFileName(
            self,
            "Export Output",
            str(Path.home() / "Desktop" / "Office" / f"ftools_analysis_{datetime.now().strftime('%Y%m%d_%H%M%S')}"),
            "Text Files (*.txt);;Markdown Files (*.md);;PDF Files (*.pdf)"
        )

        if filepath:
            try:
                path = Path(filepath)
                ext = path.suffix.lower()

                if ext == '.txt':
                    path.write_text(output, encoding='utf-8')
                elif ext == '.md':
                    path.write_text(output, encoding='utf-8')
                elif ext == '.pdf':
                    if not HAS_REPORTLAB:
                        QMessageBox.warning(
                            self,
                            "PDF Export Not Available",
                            "reportlab is not installed. Cannot export to PDF."
                        )
                        return
                    self.export_to_pdf(output, filepath)
                else:
                    # Default to txt
                    path = path.with_suffix('.txt')
                    path.write_text(output, encoding='utf-8')

                self.status_bar.showMessage(f"Exported: {path.name}")
            except Exception as e:
                QMessageBox.critical(self, "Export Error", f"Error exporting file: {str(e)}")

    def export_to_pdf(self, text: str, filepath: str):
        """Export text to PDF using reportlab"""
        doc = SimpleDocTemplate(filepath, pagesize=letter)
        styles = getSampleStyleSheet()
        story = []

        # Split text into paragraphs
        paragraphs = text.split('\n')
        for para in paragraphs:
            if para.strip():
                p = Paragraph(para, styles['Normal'])
                story.append(p)
                story.append(Spacer(1, 0.1 * inch))

        doc.build(story)


def main():
    app = QApplication(sys.argv)
    window = FToolsGUI()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
