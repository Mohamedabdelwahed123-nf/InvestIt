# Raw CMF bulletins

Put CMF bulletin PDFs here, plus `fund_aliases.csv` (`name,code`: fund name exactly as printed
in the bulletin → our fund code). See `docs/CMF_FORMAT.md` and `fund_aliases.example.csv`.

    make parse-cmf ARGS=--dry-run   # parse and report, write nothing
    make parse-cmf                  # upsert NAVs (source = cmf:<file name>)
