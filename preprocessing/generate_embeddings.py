"""Compatibility entry point. Use python -m preprocessing.ingest_knowledge_base."""
if __package__:
    from .ingest_knowledge_base import main
else:
    from ingest_knowledge_base import main

if __name__ == "__main__":
    raise SystemExit(main())
