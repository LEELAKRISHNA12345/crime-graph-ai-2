"""
CrimeGraph AI Rebuild (Version 2)
Module 2 — Advanced Multi-Format Evidence Intelligence Processor.

Delegates core extraction, normalization, and source traceability to UnifiedEvidenceProcessor
while maintaining full backward compatibility for existing routes, tests, and models.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Tuple

from rebuild.backend.app.services.unified_processor import (
    EvidenceNormalizer,
    UnifiedEvidenceProcessor,
    UnifiedFinding,
)

logger = logging.getLogger("crimegraph.evidence_processor")

# Backward compatibility alias
EvidenceFinding = UnifiedFinding


class EvidenceProcessor:
    """
    Unified Evidence Processor (Module 2).
    Transforms raw heterogeneous files into normalized text, structural metadata,
    and granular evidence findings with unbroken source traceability.
    """

    @classmethod
    def process_file(
        cls,
        file_bytes: bytes,
        file_name: str,
        mime_type: str,
        source_type: str
    ) -> Tuple[str, str, Dict[str, Any], List[UnifiedFinding]]:
        """
        Extracts SHA-256 hash, normalized text, structural metadata,
        and standardized granular findings.
        Returns: (sha256_hash, extracted_text, metadata_dict, findings_list)
        """
        return UnifiedEvidenceProcessor.process_file(
            file_bytes=file_bytes,
            file_name=file_name,
            mime_type=mime_type,
            source_type=source_type
        )
