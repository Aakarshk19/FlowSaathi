# Architecture notes

* **Layers**: `api` (HTTP only) → `application` (pure business rules, no I/O: easily unit-tested) → `infrastructure`
  (repositories, DB, crypto) → `domain` (models). `ai/` is self-contained: swap the vector store, embedder or LLM via
  the `VectorStore`, `Embedder` and `LLMProvider` interfaces.
* **Sessions & streaming**: the chat endpoint finishes all request-scoped DB work (saving the user message, retrieval,
  personalisation) before streaming, and the stream saves the assistant message with its *own* session, because the
  request-scoped session may already be closed once streaming begins.
* **Encryption**: `EncryptedText` (SQLAlchemy TypeDecorator) transparently encrypts messages, notes and titles with
  Fernet; values are prefixed `enc1:` so unencrypted legacy rows stay readable.
* **Auth**: access token (15 min) in JS memory; refresh token in an httpOnly, SameSite=Lax cookie scoped to
  `/api/v1/auth`. The SPA is served from the same origin, so no CORS is needed. `users.token_version` revokes tokens.
* **Retrieval index**: chunk ids are content hashes, so `sync_index` embeds only new/changed chunks and deletes stale
  ones; the Chroma collection name includes a hash of the embedding model so models are never mixed.
