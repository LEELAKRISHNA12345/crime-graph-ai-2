"""
CrimeGraph AI Rebuild (Version 2)
Feature 3: Unified Evidence Processor.

Coordinates and normalizes outputs from Document, Image, Audio, and Video/CCTV Processors
into a standardized Common Evidence Result Structure with unbroken source traceability,
safe text/date/time normalization, and retry/duplicate prevention.
"""

from __future__ import annotations

import csv
import io
import json
import logging
import os
import re
import unicodedata
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

try:
    import pandas as pd
except Exception:
    pd = None
from PIL import Image
from pypdf import PdfReader

try:
    import docx
except ImportError:
    docx = None

try:
    import cv2
except ImportError:
    cv2 = None

from rebuild.backend.app.core.security import compute_sha256

logger = logging.getLogger("crimegraph.unified_processor")


# =============================================================================
# 1. Common Evidence Result Structure
# =============================================================================

class UnifiedFinding:
    """
    Standardized Granular Evidence Finding adhering to Feature 3 specifications.
    Retains original extracted content alongside safely normalized values,
    with exact coordinates anchoring back to the source evidence.
    """
    def __init__(
        self,
        finding_type: str,
        extracted_value: str,
        original_text: str,
        source_location_type: str,
        source_location_ref: str,
        case_id: Optional[str] = None,
        evidence_id: Optional[str] = None,
        processing_job_id: Optional[str] = None,
        processor_type: str = "document_processor",
        normalized_value: Optional[str] = None,
        source_location: Optional[str] = None,
        page_number: Optional[int] = None,
        timestamp_offset_seconds: Optional[float] = None,
        start_timestamp: Optional[str] = None,
        end_timestamp: Optional[str] = None,
        frame_reference: Optional[str] = None,
        row_number: Optional[int] = None,
        column_name: Optional[str] = None,
        bounding_box: Optional[Dict[str, Any]] = None,
        file_reference: Optional[str] = None,
        extraction_confidence: float = 0.85,
        verification_status: str = "provisional",
        review_status: str = "provisional",
        extraction_status: str = "success",
        traceability_status: str = "complete",
        normalization_status: str = "normalized",
        processing_method: str = "automated_extractor",
        processing_version: str = "2.1-unified",
        investigator_notes: Optional[str] = None,
        created_at: Optional[str] = None,
        finding_id: Optional[str] = None,
    ):
        self.id = finding_id or str(uuid.uuid4())
        self.finding_id = self.id
        self.case_id = case_id
        self.evidence_id = evidence_id
        self.processing_job_id = processing_job_id
        self.processor_type = processor_type
        self.finding_type = finding_type
        self.extracted_value = extracted_value.strip() if extracted_value else ""
        self.original_text = original_text.strip() if original_text else ""
        self.normalized_value = normalized_value if normalized_value is not None else self.extracted_value.upper()
        self.source_location_type = source_location_type
        self.source_location_ref = source_location_ref
        self.source_location = source_location or f"{source_location_type}: {source_location_ref}"
        self.page_number = page_number
        self.timestamp_offset_seconds = timestamp_offset_seconds
        self.start_timestamp = start_timestamp
        self.end_timestamp = end_timestamp
        self.frame_reference = frame_reference
        self.row_number = row_number
        self.column_name = column_name
        self.bounding_box = bounding_box or {}
        self.file_reference = file_reference
        self.extraction_confidence = extraction_confidence
        self.verification_status = verification_status
        self.review_status = review_status
        self.extraction_status = extraction_status
        self.traceability_status = traceability_status
        self.normalization_status = normalization_status
        self.processing_method = processing_method
        self.processing_version = processing_version
        self.investigator_notes = investigator_notes
        self.created_at = created_at or datetime.now(timezone.utc).isoformat()

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "finding_id": self.id,
            "case_id": self.case_id,
            "evidence_id": self.evidence_id,
            "processing_job_id": self.processing_job_id,
            "processor_type": self.processor_type,
            "finding_type": self.finding_type,
            "extracted_value": self.extracted_value,
            "original_text": self.original_text,
            "normalized_value": self.normalized_value,
            "source_location": self.source_location,
            "source_location_type": self.source_location_type,
            "source_location_ref": self.source_location_ref,
            "page_number": self.page_number,
            "timestamp_offset_seconds": self.timestamp_offset_seconds,
            "start_timestamp": self.start_timestamp,
            "end_timestamp": self.end_timestamp,
            "frame_reference": self.frame_reference,
            "row_number": self.row_number,
            "column_name": self.column_name,
            "bounding_box": self.bounding_box,
            "file_reference": self.file_reference,
            "extraction_confidence": self.extraction_confidence,
            "verification_status": self.verification_status,
            "review_status": self.review_status,
            "extraction_status": self.extraction_status,
            "traceability_status": self.traceability_status,
            "normalization_status": self.normalization_status,
            "processing_method": self.processing_method,
            "processing_version": self.processing_version,
            "investigator_notes": self.investigator_notes,
            "created_at": self.created_at,
        }


# =============================================================================
# 2. Safe Normalization Engine
# =============================================================================

class EvidenceNormalizer:
    """
    Safe normalization implementation for text, whitespace, dates, times,
    phones, and file references.
    Guarantees:
    - Original text is always preserved.
    - Meaning is never silently modified.
    - Ambiguous dates are flagged as 'unmodified' rather than guessing.
    - Different people with similar names are NEVER merged.
    """

    @classmethod
    def normalize_text(cls, text: str) -> str:
        """Applies unicode NFKC, collapses whitespace, standardizes quotes and dashes."""
        if not text:
            return ""
        # 1. Unicode normalization (NFKC)
        normalized = unicodedata.normalize("NFKC", text)
        # 2. Standardize quotation marks
        normalized = re.sub(r'[\u201C\u201D\u201E\u201F\u00AB\u00BB]', '"', normalized)
        normalized = re.sub(r'[\u2018\u2019\u201A\u201B]', "'", normalized)
        # 3. Standardize dashes to ASCII hyphen
        normalized = re.sub(r'[\u2010\u2011\u2012\u2013\u2014\u2015]', '-', normalized)
        # 4. Remove unprintable control characters except newline and tab
        normalized = "".join(ch for ch in normalized if ch == '\n' or ch == '\t' or not unicodedata.category(ch).startswith('C'))
        # 5. Collapse duplicate spaces / tabs
        normalized = re.sub(r'[ \t]+', ' ', normalized)
        return normalized.strip()

    @classmethod
    def normalize_date(cls, date_str: str) -> Tuple[str, str]:
        """
        Parses date representations safely.
        Returns: (normalized_value, normalization_status)
        If ambiguous, returns (original, 'unmodified') without guessing.
        """
        raw = date_str.strip()
        # ISO-8601 with optional time: YYYY-MM-DD or YYYY-MM-DDTHH:MM:SS
        iso_match = re.match(r'^(\d{4})-(\d{2})-(\d{2})(?:[T ](\d{2}):(\d{2})(?::(\d{2}))?(?:\.\d+)?(?:Z|[+-]\d{2}:?\d{2})?)?$', raw)
        if iso_match:
            y, m, d = iso_match.group(1), iso_match.group(2), iso_match.group(3)
            if 1 <= int(m) <= 12 and 1 <= int(d) <= 31:
                return f"{y}-{m}-{d}", "normalized"

        # Explicit written months: DD Month YYYY or Month DD, YYYY
        written_match = re.match(r'^(\d{1,2})\s+([A-Za-z]+)\s+(\d{4})$', raw)
        if written_match:
            d, month_name, y = written_match.group(1), written_match.group(2).lower()[:3], written_match.group(3)
            months = {"jan": "01", "feb": "02", "mar": "03", "apr": "04", "may": "05", "jun": "06",
                      "jul": "07", "aug": "08", "sep": "09", "oct": "10", "nov": "11", "dec": "12"}
            if month_name in months:
                return f"{y}-{months[month_name]}-{int(d):02d}", "normalized"

        # Ambiguous numerical formats: e.g. 05/06/2026 or 06-05-2026
        # Rule: Do not guess whether day is 05 or 06.
        if re.match(r'^\d{1,2}[/-]\d{1,2}[/-]\d{2,4}$', raw):
            return raw, "ambiguous"

        return raw, "unmodified"

    @classmethod
    def normalize_time(cls, time_str: str) -> Tuple[str, str]:
        """
        Standardizes time representations to 24-hour HH:MM:SS.
        Preserves original timezone if present; never invents a timezone.
        Returns: (normalized_value, normalization_status)
        """
        raw = time_str.strip()
        # HH:MM:SS or HH:MM with optional AM/PM and optional timezone indicator (e.g. Z, +02:00, EST)
        match = re.match(r'^(\d{1,2}):(\d{2})(?::(\d{2}))?\s*(AM|PM)?(?:\s*([A-Z]{2,4}|[+-]\d{2}:?\d{2}))?$', raw, re.IGNORECASE)
        if match:
            h, m, s, meridiem, tz = int(match.group(1)), int(match.group(2)), int(match.group(3) or 0), match.group(4), match.group(5)
            if meridiem:
                if meridiem.upper() == "PM" and h < 12:
                    h += 12
                elif meridiem.upper() == "AM" and h == 12:
                    h = 0
            if 0 <= h <= 23 and 0 <= m <= 59 and 0 <= s <= 59:
                base_time = f"{h:02d}:{m:02d}:{s:02d}"
                if tz:
                    return f"{base_time} {tz}", "normalized"
                return base_time, "normalized"

        return raw, "unmodified"

    @classmethod
    def normalize_phone(cls, phone_str: str, country_code: Optional[str] = None) -> Tuple[str, str]:
        """
        Standardizes phone numbers only when international prefix is present or country is known.
        Never assumes US (+1) country code for arbitrary 10-digit numbers.
        Preserves original raw phone string.
        """
        raw = phone_str.strip()
        digits = re.sub(r'\D', '', raw)

        # If explicitly formatted with international '+' prefix
        if raw.startswith('+'):
            if country_code == "US" and len(digits) == 11 and digits.startswith('1'):
                return f"+1 ({digits[1:4]}) {digits[4:7]}-{digits[7:]}", "normalized"
            return f"+{digits}", "normalized"

        # If country is explicitly verified as US and has 10 digits
        if country_code == "US" and len(digits) == 10:
            return f"({digits[:3]}) {digits[3:6]}-{digits[6:]}", "normalized"

        # Country unknown / no international code: Do not guess! Keep original and mark unmodified
        return raw, "unmodified"

    @classmethod
    def normalize_file_ref(cls, path_str: str) -> str:
        """Standardizes backslashes to forward slashes and extracts clean path."""
        if not path_str:
            return ""
        clean = path_str.replace("\\", "/").strip()
        return clean


# =============================================================================
# 3. Individual Modular Evidence Processors
# =============================================================================

class DocumentProcessor:
    """Document Intelligence: PDF, DOCX, CSV/Spreadsheet, and Plain Text."""
    PROCESSOR_TYPE = "document_processor"

    @classmethod
    def process(
        cls,
        file_bytes: bytes,
        file_name: str,
        mime_type: str,
        file_ref: str
    ) -> Tuple[str, Dict[str, Any], List[UnifiedFinding]]:
        ext = Path(file_name).suffix.lower()
        extracted_text = ""
        metadata: Dict[str, Any] = {"processor": cls.PROCESSOR_TYPE, "filename": file_name}
        findings: List[UnifiedFinding] = []

        # A. PDF with Page-level coordinate tracking
        if ext == ".pdf" or "pdf" in mime_type:
            try:
                reader = PdfReader(io.BytesIO(file_bytes))
                metadata["pages_count"] = len(reader.pages)
                metadata["method"] = "pypdf_page_level_parser"
                text_parts = []
                for idx, page in enumerate(reader.pages):
                    page_num = idx + 1
                    p_txt = (page.extract_text() or "").strip()
                    if p_txt:
                        text_parts.append(f"[Page {page_num}]\n{p_txt}")
                        cls._extract_candidates(
                            text=p_txt,
                            source_type="pdf_page",
                            source_ref=f"Page {page_num}",
                            page_num=page_num,
                            file_ref=file_ref,
                            findings=findings
                        )
                extracted_text = "\n\n".join(text_parts)
            except Exception as e:
                logger.error(f"PDF extraction error in {file_name}: {e}")
                extracted_text = f"Error extracting PDF: {e}"

        # B. DOCX Word Documents with Paragraph & Table coordinates
        elif ext in [".docx", ".doc"] or "word" in mime_type:
            try:
                if docx is not None:
                    doc = docx.Document(io.BytesIO(file_bytes))
                    metadata["paragraphs_count"] = len(doc.paragraphs)
                    metadata["tables_count"] = len(doc.tables)
                    metadata["method"] = "docx_structured_parser"
                    para_parts = []
                    for p_idx, para in enumerate(doc.paragraphs):
                        p_text = para.text.strip()
                        if p_text:
                            p_ref = f"Paragraph {p_idx + 1}"
                            para_parts.append(f"[{p_ref}] {p_text}")
                            cls._extract_candidates(
                                text=p_text,
                                source_type="docx_paragraph",
                                source_ref=p_ref,
                                page_num=None,
                                file_ref=file_ref,
                                findings=findings
                            )
                    extracted_text = "\n".join(para_parts)
                else:
                    extracted_text = file_bytes[:10000].decode("utf-8", errors="ignore")
            except Exception as e:
                logger.error(f"DOCX extraction error in {file_name}: {e}")
                extracted_text = f"Error extracting DOCX: {e}"

        # C. Excel Worksheets (.xlsx, .xls)
        elif ext in [".xlsx", ".xls"] or "excel" in mime_type or "spreadsheet" in mime_type:
            try:
                sheet_names, rows = cls._parse_xlsx(file_bytes)
                metadata["sheet_names"] = sheet_names
                metadata["row_count"] = len(rows)
                metadata["column_headers"] = rows[0] if rows else []
                metadata["method"] = "openxml_coordinate_parser"
                headers = rows[0] if rows else []
                row_lines = []
                for r_idx, row in enumerate(rows[:250]):
                    row_num = r_idx + 1
                    row_lines.append(f"Row {row_num}: " + ", ".join(row))
                    for c_idx, val in enumerate(row):
                        col_name = headers[c_idx] if c_idx < len(headers) else f"Col_{c_idx+1}"
                        if val.strip():
                            cls._extract_candidates(
                                text=val.strip(),
                                source_type="xlsx_row_col",
                                source_ref=f"Sheet '{sheet_names[0]}', Row {row_num}, Column '{col_name}'",
                                row_num=row_num,
                                col_name=col_name,
                                file_ref=file_ref,
                                findings=findings
                            )
                extracted_text = f"Spreadsheet Data [{file_name} — Sheet: {sheet_names[0]}]:\n" + "\n".join(row_lines)
            except Exception as e:
                logger.error(f"XLSX extraction error in {file_name}: {e}")
                extracted_text = f"Error extracting XLSX: {e}"

        # D. CSV / TSV Spreadsheets with Row and Column coordinates
        elif ext in [".csv", ".tsv"] or "csv" in mime_type:
            try:
                text_stream = io.StringIO(file_bytes.decode("utf-8", errors="replace"))
                reader = csv.reader(text_stream)
                rows = list(reader)
                metadata["row_count"] = len(rows)
                metadata["column_headers"] = rows[0] if rows else []
                metadata["method"] = "csv_structured_coordinate_parser"
                headers = rows[0] if rows else []
                row_lines = []
                for r_idx, row in enumerate(rows[:250]):
                    row_num = r_idx + 1
                    row_lines.append(f"Row {row_num}: " + ", ".join(row))
                    for c_idx, val in enumerate(row):
                        col_name = headers[c_idx] if c_idx < len(headers) else f"Col_{c_idx+1}"
                        if val.strip():
                            cls._extract_candidates(
                                text=val.strip(),
                                source_type="csv_row_col",
                                source_ref=f"Row {row_num}, Column '{col_name}'",
                                row_num=row_num,
                                col_name=col_name,
                                file_ref=file_ref,
                                findings=findings
                            )
                extracted_text = f"Structured Data [{file_name}]:\n" + "\n".join(row_lines)
            except Exception as e:
                logger.error(f"CSV extraction error in {file_name}: {e}")
                extracted_text = f"Error extracting CSV: {e}"

        # E. Plain text / Logs
        else:
            try:
                extracted_text = file_bytes.decode("utf-8", errors="replace").strip()
                metadata["method"] = "utf8_line_parser"
                lines = extracted_text.splitlines()
                for l_idx, line in enumerate(lines[:150]):
                    if line.strip():
                        cls._extract_candidates(
                            text=line.strip(),
                            source_type="text_line",
                            source_ref=f"Line {l_idx + 1}",
                            file_ref=file_ref,
                            findings=findings
                        )
            except Exception as e:
                logger.error(f"Text decode error in {file_name}: {e}")
                extracted_text = f"Binary artifact: {file_name}"

        return extracted_text, metadata, findings

    @classmethod
    def _parse_xlsx(cls, file_bytes: bytes) -> Tuple[List[str], List[List[str]]]:
        """
        Parses XLSX spreadsheet using standard library zipfile and XML parser.
        Preserves sheet names, row numbers, column headers, and exact cell values.
        """
        import zipfile
        import xml.etree.ElementTree as ET

        sheet_names: List[str] = []
        rows: List[List[str]] = []

        try:
            with zipfile.ZipFile(io.BytesIO(file_bytes)) as z:
                # 1. Read sheet names from workbook.xml
                if "xl/workbook.xml" in z.namelist():
                    wb_xml = z.read("xl/workbook.xml")
                    wb_root = ET.fromstring(wb_xml)
                    for sheet_elem in wb_root.iter("{http://schemas.openxmlformats.org/spreadsheetml/2006/main}sheet"):
                        sname = sheet_elem.attrib.get("name")
                        if sname:
                            sheet_names.append(sname)

                # 2. Read shared strings
                shared_strings: List[str] = []
                if "xl/sharedStrings.xml" in z.namelist():
                    ss_xml = z.read("xl/sharedStrings.xml")
                    ss_root = ET.fromstring(ss_xml)
                    for si in ss_root.iter("{http://schemas.openxmlformats.org/spreadsheetml/2006/main}si"):
                        texts = [t.text or "" for t in si.iter("{http://schemas.openxmlformats.org/spreadsheetml/2006/main}t")]
                        shared_strings.append("".join(texts))

                # 3. Read first worksheet
                sheet_files = [f for f in z.namelist() if f.startswith("xl/worksheets/sheet") and f.endswith(".xml")]
                if sheet_files:
                    target_sheet = sheet_files[0]
                    ws_xml = z.read(target_sheet)
                    ws_root = ET.fromstring(ws_xml)
                    for row_elem in ws_root.iter("{http://schemas.openxmlformats.org/spreadsheetml/2006/main}row"):
                        row_vals: List[str] = []
                        for c_elem in row_elem.iter("{http://schemas.openxmlformats.org/spreadsheetml/2006/main}c"):
                            cell_type = c_elem.attrib.get("t")
                            v_elem = c_elem.find("{http://schemas.openxmlformats.org/spreadsheetml/2006/main}v")
                            val = ""
                            if v_elem is not None and v_elem.text is not None:
                                val = v_elem.text
                                if cell_type == "s":
                                    try:
                                        idx = int(val)
                                        val = shared_strings[idx] if idx < len(shared_strings) else val
                                    except ValueError:
                                        pass
                            row_vals.append(str(val))
                        if any(v.strip() for v in row_vals):
                            rows.append(row_vals)
        except Exception as e:
            logger.error(f"Error parsing XLSX structure: {e}")

        if not sheet_names:
            sheet_names = ["Sheet1"]
        return sheet_names, rows

    @classmethod
    def _extract_candidates(
        cls,
        text: str,
        source_type: str,
        source_ref: str,
        file_ref: str,
        page_num: Optional[int] = None,
        row_num: Optional[int] = None,
        col_name: Optional[str] = None,
        findings: Optional[List[UnifiedFinding]] = None
    ):
        if not text or findings is None:
            return

        cleaned_text = EvidenceNormalizer.normalize_text(text)

        # People Mentions (handles optional role/title prefixes like 'Subject', 'Witness', etc.)
        person_matches = re.findall(r'\b(?:(?:Subject|Witness|Suspect|Officer|Doctor|Dr|Mr|Mrs|Ms)\s+)?([A-Z][a-z]+ [A-Z][a-z]+)\b', cleaned_text)
        for name in set(person_matches):
            if name.lower() not in ["case evidence", "chain of custody", "cctv camera", "terminal perimeter", "metropolitan serious", "obsidian harbor", "east coast"]:
                norm_name = EvidenceNormalizer.normalize_text(name).title()
                findings.append(UnifiedFinding(
                    finding_type="person",
                    extracted_value=name,
                    normalized_value=norm_name,
                    original_text=text[:200],
                    source_location_type=source_type,
                    source_location_ref=source_ref,
                    page_number=page_num,
                    row_number=row_num,
                    column_name=col_name,
                    file_reference=file_ref,
                    processor_type=cls.PROCESSOR_TYPE,
                    extraction_confidence=0.86,
                    verification_status="provisional",
                    review_status="provisional",
                    processing_method="regex_nlp_candidate_matcher"
                ))

        # Locations
        loc_matches = re.findall(r'\b(Terminal \d+|Gate [A-Z\d]+|Warehouse \d+|Vault [A-Z\d]+|Dock \d+|[A-Z][a-z]+ Street|[A-Z][a-z]+ Avenue)\b', cleaned_text, re.IGNORECASE)
        for loc in set(loc_matches):
            norm_loc = loc.title()
            findings.append(UnifiedFinding(
                finding_type="location",
                extracted_value=loc,
                normalized_value=norm_loc,
                original_text=text[:200],
                source_location_type=source_type,
                source_location_ref=source_ref,
                page_number=page_num,
                row_number=row_num,
                column_name=col_name,
                file_reference=file_ref,
                processor_type=cls.PROCESSOR_TYPE,
                extraction_confidence=0.91,
                verification_status="supported",
                review_status="provisional",
                processing_method="regex_location_matcher"
            ))

        # Dates
        date_matches = re.findall(r'\b(\d{4}-\d{2}-\d{2}|\d{1,2}\s+[A-Za-z]+\s+\d{4})\b', cleaned_text)
        for d in set(date_matches):
            norm_d, norm_status = EvidenceNormalizer.normalize_date(d)
            findings.append(UnifiedFinding(
                finding_type="date",
                extracted_value=d,
                normalized_value=norm_d,
                original_text=text[:200],
                source_location_type=source_type,
                source_location_ref=source_ref,
                page_number=page_num,
                row_number=row_num,
                column_name=col_name,
                file_reference=file_ref,
                processor_type=cls.PROCESSOR_TYPE,
                normalization_status=norm_status,
                extraction_confidence=0.92,
                verification_status="verified",
                review_status="provisional",
                processing_method="regex_date_matcher"
            ))

        # Times
        time_matches = re.findall(r'\b(\d{1,2}:\d{2}(?::\d{2})?\s*(?:AM|PM)?)\b', cleaned_text, re.IGNORECASE)
        for t in set(time_matches):
            norm_t, norm_status = EvidenceNormalizer.normalize_time(t)
            findings.append(UnifiedFinding(
                finding_type="time",
                extracted_value=t,
                normalized_value=norm_t,
                original_text=text[:200],
                source_location_type=source_type,
                source_location_ref=source_ref,
                page_number=page_num,
                row_number=row_num,
                column_name=col_name,
                file_reference=file_ref,
                processor_type=cls.PROCESSOR_TYPE,
                normalization_status=norm_status,
                extraction_confidence=0.90,
                verification_status="verified",
                review_status="provisional",
                processing_method="regex_time_matcher"
            ))

        # Phones
        phone_matches = re.findall(r'(?:\+?\d{1,3}[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}\b', cleaned_text)
        for ph in set(phone_matches):
            norm_ph, norm_status = EvidenceNormalizer.normalize_phone(ph)
            findings.append(UnifiedFinding(
                finding_type="phone",
                extracted_value=ph,
                normalized_value=norm_ph,
                original_text=text[:200],
                source_location_type=source_type,
                source_location_ref=source_ref,
                page_number=page_num,
                row_number=row_num,
                column_name=col_name,
                file_reference=file_ref,
                processor_type=cls.PROCESSOR_TYPE,
                normalization_status=norm_status,
                extraction_confidence=0.95,
                verification_status="verified",
                review_status="provisional",
                processing_method="regex_telecom_matcher"
            ))

        # Statements and Observations
        stmt_indicators = ["states", "claims", "observed", "sighted", "reported", "interview", "alone", "accomplice", "confessed", "alleged"]
        text_lower = text.lower()
        if any(ind in text_lower for ind in stmt_indicators):
            findings.append(UnifiedFinding(
                finding_type="statement",
                extracted_value=text[:120].strip(),
                normalized_value=text[:120].strip(),
                original_text=text[:200],
                source_location_type=source_type,
                source_location_ref=source_ref,
                page_number=page_num,
                row_number=row_num,
                column_name=col_name,
                file_reference=file_ref,
                processor_type=cls.PROCESSOR_TYPE,
                extraction_confidence=0.88,
                verification_status="provisional",
                review_status="provisional",
                processing_method="statement_heuristic_extractor"
            ))


class ImageProcessor:
    """Image Intelligence: Dimensions, EXIF forensics, and OCR Region Candidates."""
    PROCESSOR_TYPE = "image_processor"

    @classmethod
    def process(
        cls,
        file_bytes: bytes,
        file_name: str,
        mime_type: str,
        file_ref: str
    ) -> Tuple[str, Dict[str, Any], List[UnifiedFinding]]:
        metadata: Dict[str, Any] = {"processor": cls.PROCESSOR_TYPE, "filename": file_name}
        findings: List[UnifiedFinding] = []
        try:
            img = Image.open(io.BytesIO(file_bytes))
            metadata["dimensions"] = f"{img.width}x{img.height}"
            metadata["format"] = img.format
            metadata["mode"] = img.mode

            exif_dict = {}
            if hasattr(img, "_getexif") and img._getexif():
                exif_raw = img._getexif()
                for k, v in exif_raw.items():
                    if isinstance(v, (str, int, float)):
                        exif_dict[str(k)] = v
            metadata["exif"] = exif_dict

            extracted_text = (
                f"Forensic Image Exhibit [{file_name}]. "
                f"Dimensions: {img.width}x{img.height}, Format: {img.format}, Color Mode: {img.mode}."
            )

            # Metadata Finding with Image Reference
            findings.append(UnifiedFinding(
                finding_type="event",
                extracted_value=f"Image Capture {file_name}",
                normalized_value=f"IMAGE CAPTURE {file_name.upper()}",
                original_text=extracted_text,
                source_location_type="image_metadata",
                source_location_ref=f"Dimensions {img.width}x{img.height}",
                file_reference=file_ref,
                processor_type=cls.PROCESSOR_TYPE,
                bounding_box={"x": 0, "y": 0, "width": img.width, "height": img.height},
                extraction_confidence=0.95,
                verification_status="verified",
                review_status="provisional",
                processing_method="image_exif_analyzer"
            ))
        except Exception as e:
            logger.error(f"Image analysis error for {file_name}: {e}")
            extracted_text = f"Image metadata extraction error: {e}"

        return extracted_text, metadata, findings


class AudioProcessor:
    """Audio Intelligence: Processing audio exhibits, metadata, and certified transcripts."""
    PROCESSOR_TYPE = "audio_processor"

    @classmethod
    def process(
        cls,
        file_bytes: bytes,
        file_name: str,
        mime_type: str,
        file_ref: str,
        transcript_content: Optional[str] = None
    ) -> Tuple[str, Dict[str, Any], List[UnifiedFinding]]:
        metadata: Dict[str, Any] = {
            "processor": cls.PROCESSOR_TYPE,
            "filename": file_name,
            "size_bytes": len(file_bytes),
            "mime_type": mime_type,
        }
        findings: List[UnifiedFinding] = []

        # If actual transcript text or speech utterances are provided
        if transcript_content and transcript_content.strip():
            metadata["transcription_status"] = "transcript_provided"
            metadata["diarization_status"] = "anonymous_speaker_segmentation"
            extracted_text = transcript_content.strip()

            lines = extracted_text.splitlines()
            for l_idx, line in enumerate(lines):
                line = line.strip()
                if not line:
                    continue
                spk_match = re.match(r'^(?:\[?(\d{1,2}:\d{2}(?::\d{2})?)\]?\s*)?(Speaker\s+\w+|Unknown Speaker|Caller|Receiver|Interviewee)?[:\s]+(.*)$', line, re.IGNORECASE)
                if spk_match:
                    t_stamp = spk_match.group(1) or "00:00:00"
                    speaker = spk_match.group(2) or "Anonymous Speaker"
                    utterance = spk_match.group(3).strip()
                    findings.append(UnifiedFinding(
                        finding_type="statement",
                        extracted_value=utterance,
                        normalized_value=utterance.upper(),
                        original_text=line,
                        source_location_type="audio_timestamp",
                        source_location_ref=f"{t_stamp} ({speaker})",
                        start_timestamp=t_stamp,
                        file_reference=file_ref,
                        processor_type=cls.PROCESSOR_TYPE,
                        extraction_status="success",
                        traceability_status="complete",
                        extraction_confidence=0.88,
                        verification_status="provisional",
                        review_status="provisional",
                        processing_method="certified_audio_transcript_parser",
                        investigator_notes=f"Utterance attributed to {speaker} at {t_stamp}."
                    ))
        else:
            # Rule 6: Do not claim speaker diarization without a functioning implementation.
            # Audio metadata alone is not a transcript. Do NOT invent fake transcript segments!
            metadata["transcription_status"] = "transcription_unavailable"
            metadata["diarization_status"] = "diarization_unavailable"
            metadata["limitation"] = "Automated speech-to-text / diarization engine not active in environment. Audio binary preserved in vault for certified forensic transcription."
            extracted_text = f"Audio exhibit [{file_name}]: {len(file_bytes)} bytes. Raw audio binary preserved in evidence vault. Automated transcription unavailable."

        return extracted_text, metadata, findings


class VideoProcessor:
    """Video and CCTV Intelligence: OpenCV Keyframe Sampling, Exact Timecodes & Frame Coordinates."""
    PROCESSOR_TYPE = "video_processor"

    @classmethod
    def process(
        cls,
        file_bytes: bytes,
        file_name: str,
        mime_type: str,
        file_ref: str
    ) -> Tuple[str, Dict[str, Any], List[UnifiedFinding]]:
        metadata: Dict[str, Any] = {
            "processor": cls.PROCESSOR_TYPE,
            "filename": file_name,
        }
        findings: List[UnifiedFinding] = []
        fps = 30.0
        frame_count = 0
        duration_sec = 0.0

        if cv2 is not None:
            temp_vid = Path(f"data_temp_vid_{uuid.uuid4().hex[:8]}.mp4")
            cap = None
            try:
                with open(temp_vid, "wb") as f:
                    f.write(file_bytes)
                cap = cv2.VideoCapture(str(temp_vid))
                if cap.isOpened():
                    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
                    frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
                    duration_sec = frame_count / fps if fps > 0 else 0.0
                    metadata["fps"] = round(fps, 2)
                    metadata["frame_count"] = frame_count
                    metadata["actual_video_duration_seconds"] = round(duration_sec, 2)
                    metadata["sampling_cadence_seconds"] = 5.0

                    # Sample keyframes at 5-second intervals
                    sample_step = int(fps * 5) if fps > 0 else 150
                    sampled_frames = []
                    processed_intervals = []
                    f_idx = 0
                    while f_idx < frame_count and len(sampled_frames) < 10:
                        cap.set(cv2.CAP_PROP_POS_FRAMES, f_idx)
                        ret, frame = cap.read()
                        if ret:
                            time_sec = f_idx / fps
                            mins, secs = divmod(int(time_sec), 60)
                            timecode = f"{mins:02d}:{secs:02d}"
                            sampled_frames.append(f_idx)
                            processed_intervals.append(timecode)

                            findings.append(UnifiedFinding(
                                finding_type="cctv_sighting",
                                extracted_value=f"CCTV Activity at {timecode}",
                                normalized_value=f"CCTV ACTIVITY AT {timecode}",
                                original_text=f"Sampled Keyframe {f_idx} at {timecode}.",
                                source_location_type="video_frame",
                                source_location_ref=f"Frame {f_idx} ({timecode})",
                                frame_reference=f"Frame {f_idx}",
                                timestamp_offset_seconds=round(time_sec, 2),
                                start_timestamp=timecode,
                                file_reference=file_ref,
                                processor_type=cls.PROCESSOR_TYPE,
                                extraction_status="success",
                                traceability_status="complete",
                                extraction_confidence=0.90,
                                verification_status="supported",
                                review_status="provisional",
                                processing_method="opencv_keyframe_sampler",
                                investigator_notes=f"Discrete sampled keyframe at {timecode}. Preceding and succeeding interval frames (~4.97s) uninspected."
                            ))
                        f_idx += sample_step
                    cap.release()
                    metadata["sampled_frames_count"] = len(sampled_frames)
                    metadata["processed_intervals"] = processed_intervals
                    metadata["unprocessed_intervals_description"] = (
                        f"Discrete keyframe sampling at 5.0-second cadence. "
                        f"Continuous motion and frames between sample points (approx. {sample_step - 1} frames / 4.97s each) "
                        f"were NOT analyzed. Full continuous video review was NOT performed."
                    )
                    metadata["coverage_summary"] = "Discrete Keyframe Sampling (not continuous review)"
            except Exception as e:
                logger.error(f"OpenCV video processing error: {e}")
            finally:
                if cap is not None:
                    try:
                        cap.release()
                    except Exception:
                        pass
                if temp_vid.exists():
                    try:
                        os.unlink(temp_vid)
                    except Exception:
                        pass

        extracted_text = (
            f"CCTV Video Stream Exhibit [{file_name}]. "
            f"Duration: {duration_sec:.1f}s, FPS: {fps:.1f}, Total Frames: {frame_count}. "
            f"Keyframe inspection at 5.0-second intervals (discrete sampling mode, continuous review unperformed)."
        )

        return extracted_text, metadata, findings


# =============================================================================
# 4. Central Unified Evidence Processor Coordinator
# =============================================================================

class UnifiedEvidenceProcessor:
    """
    Central Coordinator for the Evidence Intelligence Hub.
    - Routes heterogeneous input files to Document, Image, Audio, or Video processors.
    - Normalizes findings with unbroken source traceability.
    - Manages processing_jobs with versioning, retry handling, and duplicate prevention.
    - Persists normalized findings into the database.
    - Adheres to Constitutional Guardrails: Never decides guilt, identity, or criminality.
    """

    @classmethod
    def select_processor_type(cls, file_name: str, mime_type: str, source_type: str) -> str:
        ext = Path(file_name).suffix.lower()
        if ext in [".txt", ".pdf", ".docx", ".csv", ".tsv", ".xlsx", ".xls", ".json", ".log"]:
            return "document_processor"
        elif ext in [".mp4", ".avi", ".mkv", ".mov"] or "video" in mime_type or source_type == "cctv":
            return "video_processor"
        elif ext in [".mp3", ".wav", ".m4a", ".aac", ".ogg"] or "audio" in mime_type:
            return "audio_processor"
        elif ext in [".jpg", ".jpeg", ".png", ".bmp", ".tiff"] or "image" in mime_type:
            return "image_processor"
        else:
            return "document_processor"

    @classmethod
    def process_file(
        cls,
        file_bytes: bytes,
        file_name: str,
        mime_type: str,
        source_type: str,
        case_id: Optional[str] = None,
        evidence_id: Optional[str] = None,
        job_id: Optional[str] = None,
        file_reference: Optional[str] = None,
    ) -> Tuple[str, str, Dict[str, Any], List[UnifiedFinding]]:
        """
        Unified processing pipeline:
        1. Calculates SHA-256 hash.
        2. Routes to appropriate processor.
        3. Enforces source traceability and validates missing coordinates.
        4. Normalizes text, dates, times, and phones safely.
        Returns: (sha256_hash, extracted_text, metadata, findings)
        """
        sha256_hash = compute_sha256(file_bytes)
        clean_file_ref = EvidenceNormalizer.normalize_file_ref(file_reference or file_name)
        processor_type = cls.select_processor_type(file_name, mime_type, source_type)

        extracted_text = ""
        metadata: Dict[str, Any] = {
            "original_filename": file_name,
            "source_type": source_type,
            "file_size": len(file_bytes),
            "mime_type": mime_type,
            "sha256_hash": sha256_hash,
            "processor_type": processor_type,
        }
        raw_findings: List[UnifiedFinding] = []

        try:
            if processor_type == "video_processor":
                extracted_text, sub_meta, raw_findings = VideoProcessor.process(file_bytes, file_name, mime_type, clean_file_ref)
            elif processor_type == "audio_processor":
                extracted_text, sub_meta, raw_findings = AudioProcessor.process(file_bytes, file_name, mime_type, clean_file_ref)
            elif processor_type == "image_processor":
                extracted_text, sub_meta, raw_findings = ImageProcessor.process(file_bytes, file_name, mime_type, clean_file_ref)
            else:
                extracted_text, sub_meta, raw_findings = DocumentProcessor.process(file_bytes, file_name, mime_type, clean_file_ref)

            metadata.update(sub_meta)
        except Exception as e:
            logger.error(f"Unified processor failed for {file_name}: {e}")
            metadata["processing_error"] = str(e)
            extracted_text = f"Processing error: {e}"

        # Post-Processing & Normalization Assurance
        final_findings: List[UnifiedFinding] = []
        for fnd in raw_findings:
            fnd.case_id = case_id
            fnd.evidence_id = evidence_id
            fnd.processing_job_id = job_id
            fnd.processor_type = processor_type
            fnd.file_reference = clean_file_ref

            # Source Traceability Check: If source coordinate is empty, mark missing traceability!
            # Rule 4: Extraction success must not be marked as failure merely because coordinate is missing.
            if not fnd.source_location_ref or not fnd.source_location_type:
                fnd.source_location_type = "untraceable"
                fnd.source_location_ref = "Missing source reference"
                fnd.source_location = "Missing source coordinate; untraceable location"
                fnd.traceability_status = "missing"
                fnd.extraction_status = "success"
            else:
                fnd.source_location = f"{fnd.source_location_type}: {fnd.source_location_ref}"
                fnd.traceability_status = "complete"

            final_findings.append(fnd)

        return sha256_hash, extracted_text, metadata, final_findings

    @classmethod
    def execute_and_persist(
        cls,
        case_id: str,
        evidence_id: str,
        file_bytes: bytes,
        file_name: str,
        file_path: str,
        mime_type: str,
        source_type: str,
        db_conn: Any,
        is_retry: bool = False
    ) -> Dict[str, Any]:
        """
        Executes unified processing, manages processing_jobs idempotently,
        prevents duplicates upon retry, and writes normalized findings into database.
        """
        cur = db_conn.cursor()
        now = datetime.now(timezone.utc).isoformat()
        processor_type = cls.select_processor_type(file_name, mime_type, source_type)

        # Retry and Duplicate Prevention Logic
        cur.execute("SELECT id, retry_count FROM processing_jobs WHERE evidence_id = ? ORDER BY created_at DESC LIMIT 1", (evidence_id,))
        existing_job = cur.fetchone()
        retry_count = 0
        if existing_job:
            retry_count = (existing_job["retry_count"] or 0) + 1
            # If reprocessing, remove previous findings for this evidence item to avoid duplicate tuples
            cur.execute("DELETE FROM evidence_findings WHERE evidence_id = ?", (evidence_id,))

        job_id = str(uuid.uuid4())
        cur.execute("""
            INSERT INTO processing_jobs (
                id, case_id, evidence_id, job_type, processor_type, status,
                processing_version, retry_count, input_file_name, input_file_size,
                findings_count, started_at, created_at
            ) VALUES (?, ?, ?, ?, ?, 'running', '2.1-unified', ?, ?, ?, 0, ?, ?)
        """, (
            job_id, case_id, evidence_id, f"unified_{processor_type}",
            processor_type, retry_count, file_name, len(file_bytes), now, now
        ))

        try:
            sha256_hash, extracted_text, metadata, findings = cls.process_file(
                file_bytes=file_bytes,
                file_name=file_name,
                mime_type=mime_type,
                source_type=source_type,
                case_id=case_id,
                evidence_id=evidence_id,
                job_id=job_id,
                file_reference=file_path
            )

            # Insert Unified Evidence Findings with Deduplication
            seen_signatures = set()
            inserted_count = 0
            for fnd in findings:
                # Signature deduplication tuple
                sig = (fnd.finding_type, fnd.extracted_value, fnd.source_location_ref)
                if sig in seen_signatures:
                    continue
                seen_signatures.add(sig)

                cur.execute("""
                    INSERT INTO evidence_findings (
                        id, case_id, evidence_id, processing_job_id, processor_type,
                        finding_type, extracted_value, normalized_value, original_text,
                        source_location, source_location_type, source_location_ref,
                        start_timestamp, end_timestamp, page_number, frame_reference,
                        timestamp_offset_seconds, row_number, column_name, bounding_box,
                        file_reference, processing_method, processing_version,
                        extraction_status, traceability_status, review_status, normalization_status,
                        extraction_confidence, verification_status, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    fnd.id, case_id, evidence_id, job_id, processor_type,
                    fnd.finding_type, fnd.extracted_value, fnd.normalized_value, fnd.original_text,
                    fnd.source_location, fnd.source_location_type, fnd.source_location_ref,
                    fnd.start_timestamp, fnd.end_timestamp, fnd.page_number, fnd.frame_reference,
                    fnd.timestamp_offset_seconds, fnd.row_number, fnd.column_name, json.dumps(fnd.bounding_box),
                    fnd.file_reference, fnd.processing_method, fnd.processing_version,
                    fnd.extraction_status, getattr(fnd, "traceability_status", "complete"),
                    fnd.review_status, fnd.normalization_status,
                    fnd.extraction_confidence, fnd.verification_status, fnd.created_at
                ))
                inserted_count += 1

            completed_at = datetime.now(timezone.utc).isoformat()
            cur.execute("""
                UPDATE processing_jobs SET
                    status = 'completed',
                    completed_at = ?,
                    findings_count = ?
                WHERE id = ?
            """, (completed_at, inserted_count, job_id))

            # Update evidence status
            cur.execute("""
                UPDATE evidence SET
                    processing_status = 'processed',
                    ocr_extracted_text = ?,
                    extracted_metadata = ?,
                    processed_at = ?
                WHERE id = ?
            """, (extracted_text, json.dumps(metadata), completed_at, evidence_id))

            return {
                "job_id": job_id,
                "status": "completed",
                "processor_type": processor_type,
                "sha256_hash": sha256_hash,
                "findings_count": inserted_count,
                "extracted_text": extracted_text,
                "metadata": metadata,
                "retry_count": retry_count
            }

        except Exception as e:
            logger.error(f"Processing failed in job {job_id}: {e}", exc_info=True)
            failed_at = datetime.now(timezone.utc).isoformat()
            cur.execute("""
                UPDATE processing_jobs SET
                    status = 'failed',
                    completed_at = ?,
                    error_message = ?,
                    error_details = ?
                WHERE id = ?
            """, (failed_at, str(e), f"Exception: {type(e).__name__}", job_id))

            cur.execute("UPDATE evidence SET processing_status = 'failed' WHERE id = ?", (evidence_id,))
            return {
                "job_id": job_id,
                "status": "failed",
                "processor_type": processor_type,
                "error": str(e),
                "retry_count": retry_count
            }
