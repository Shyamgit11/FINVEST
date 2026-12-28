# AI and document pipeline

## Answering a question

```mermaid
flowchart TD
  Q[Question] --> R[Find companies: chosen, named, or from the last answer]
  R --> F[Facts: statement figures]
  R --> C[Calculated metrics and peer medians]
  Q --> D[Document passages by vector search]
  F --> B[Evidence book: F1, C1, D1 ...]
  C --> B
  D --> B
  B --> E[Engine: Claude or rule-based]
  E --> S[Structured draft: claims with kind and evidence ids]
  S --> V[Verifier]
  B --> V
  V -->|passes| OK[Fact, calculation or interpretation]
  V -->|fails| NO[Not verified, with the reason]
```

1. **Evidence first.** The backend looks up every figure and assigns ids. The model is told to use only these.
2. **Structured output.** Claude returns JSON that follows the `DraftAnswer` schema. The rule-based demo engine returns the same shape, so the rest of the system is identical in both modes.
3. **Verification** (`ai/verifier.py`). For each claim:
   - cited ids must exist; invented ones are removed and counted;
   - facts and calculations need suitable evidence;
   - every number must match a cited value, in the same unit, at the precision written. "About $12bn" matches 11.82bn; "$11.82m" does not.
4. **Honest display.** Each claim shows its kind and its sources. Failed claims are kept, marked and left out of the history sent with the next question.

The check does not cover direction words ("rose", "fell"), reasoning, or facts without numbers. That is why interpretations are always labelled.

## Reading documents

| Step | Where | Notes |
|---|---|---|
| Upload | `api/routes/ai.py` | Size limit applied while reading |
| Extract | `ai/ingestion.py` | pypdf, page by page; encrypted, damaged and scanned files get a clear message |
| Clean | `ai/ingestion.py` | Joins hyphenated words, drops repeated headers and footers |
| Chunk | `ai/ingestion.py` | About 1,100 characters with overlap. A chunk never crosses a page, so page citations are exact |
| Embed | `ai/embeddings.py` | Local hashing (free, matches wording) or OpenAI embeddings (matches meaning) |
| Store | `document_chunks` | pgvector on PostgreSQL, JSON on SQLite |
| Retrieve | `ai/retrieval.py` | Owner-only cosine search, then a re-rank with keyword coverage. Weak matches are dropped rather than shown |

Search is exact, without an approximate index: a user has at most 50 documents, and filtering by owner first keeps it fast and complete.

A document remembers which embedding model indexed it. After switching models, upload it again.

`samples/haldenmoor-annual-report.pdf` is a fictional report for trying the upload.

## Swapping parts

`AnalystEngine` and `Embedder` are small protocols. A new model provider needs one class with one method.
