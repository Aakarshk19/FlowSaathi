# AI operations

The chat provider is disabled by default. To enable it, set `AI_PROVIDER=openai` and supply `OPENAI_API_KEY` only to the API/worker environment. The browser never receives this key.

Knowledge is indexed in Chroma only after content review. Each chunk must retain the publisher, canonical URL, review status, and source text. Index only records whose status is `approved`; never put user messages, notes, or raw health records in the shared knowledge collection.

The chat route first applies deterministic emergency triage, then retrieves approved vector matches when OpenAI embeddings are configured, and streams the model response as SSE. A retrieval/provider failure must not turn into medical advice: the user receives a safe unavailable response instead.
