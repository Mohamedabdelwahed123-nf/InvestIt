"""RAG over fund prospectuses: chunking, embeddings, pgvector store, retrieval with citations.

Passages are definitions and facts from documents, never calculator numbers. Every passage keeps
its document name and page so the moderator can cite it ("[document, p. N]").
"""
