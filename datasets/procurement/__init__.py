"""Synthetic weekly 500M VND procurement corpus, exact oracle, lineage, and leakage checks."""

from .generator import generate_corpus, verify_corpus
from .leakage import check_corpus_leakage
from .lineage import export_lineage_tsv
from .oracle import line_breakdown, solve_bruteforce, solve_reference, validate_plan

__all__ = [
    "check_corpus_leakage",
    "export_lineage_tsv",
    "generate_corpus",
    "line_breakdown",
    "solve_bruteforce",
    "solve_reference",
    "validate_plan",
    "verify_corpus",
]
