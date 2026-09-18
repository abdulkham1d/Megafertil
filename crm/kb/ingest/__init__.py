"""KB ingest: client PDF -> structured entries -> KBEntry rows (Phase 1).

Django-free modules (parse, classify, report) so the parser is testable without a
database; the `ingest_kb` management command wires them to the ORM.
"""
