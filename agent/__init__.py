"""Mega Fertil consultation agent — Phase 1: text mode, no audio.

Sub-packages: llm (backends), lang (per-language resources), intake (facts schema and
extraction), rules (routing table), dialogue (state machine and phrases). The agent has
no Django dependency; it reaches the CRM over HTTP (crm_client) and the KB either over
HTTP (production) or from kb/entries.json (tests, offline).
"""
