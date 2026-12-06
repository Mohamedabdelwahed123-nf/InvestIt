"""Evals: YAML conversations run through the real graph, scored on safety metrics.

Offline (default): scripted fake models replay good and bad drafts so the guards are measured.
Live (`--live`): the configured LLM provider answers the same conversations.
"""
