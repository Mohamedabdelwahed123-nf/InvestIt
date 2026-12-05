# Fund prospectuses (RAG)

Put fund prospectus / KID PDFs here (text PDFs; OCR scanned ones first). The file name is what
the moderator cites, e.g. `[prospectus_sicav_x.pdf, p. 3]`, so it must not contain `[`, `]` or `,`.

    make migrate
    make ingest      # chunk + embed (EMBEDDING_PROVIDER) + store in pgvector; safe to re-run

Then set `RAG_STORE=db` so the moderator can call `retrieve`.
