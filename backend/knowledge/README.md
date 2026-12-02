# FlowSaathi knowledge base

Each `*.md` file is one short topic, written in our own words from the cited public source. Files
have front-matter (`id`, `title`, `source_name`, `source_url`, `status`) and `##` sections. Every
section is chunked, embedded locally (Sentence Transformers) and stored in ChromaDB.

**Status:** all entries are `pending_review`. They were summarised from ACOG and NHS pages
and checked against those sources by the developers, but they have **not** been reviewed by a
clinician. Before a public launch, have a qualified clinician review each file, then change its
status to `approved` and set `KNOWLEDGE_ALLOWED_STATUSES=approved` in production.

Adding knowledge: create a new `.md` file with the same front-matter and run
`python -m scripts.ingest_knowledge`. Only add statements that the cited source supports.
Please spot-check the URLs: websites reorganise their pages.
