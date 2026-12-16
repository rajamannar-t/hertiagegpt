# Current data model

Tourism JSON: list of destination records with source ID, name, district,
tourism type, descriptive fields, optional coordinates and source URL.
ChromaDB: deterministic chunk ID, text, normalized embedding, and primitive
metadata including source_file, source_url, record_id, title, chunk_index,
content_hash and optional page_number. The same source_file/record_id pair is
used in the retrieval benchmark. No user or trip database is implemented.
