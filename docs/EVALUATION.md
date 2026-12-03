# Evaluation and test report

## Controlled scenario results

| Area | Expected behavior | Local result |
|---|---|---|
| Valid PDF | Extract text and page metadata | PASS |
| Malformed PDF | Reject before persistence | PASS |
| Encrypted PDF | Reject with useful error | PASS |
| Duplicate upload | Detect same-owner content hash | PASS |
| Account isolation | Foreign paper is not disclosed | PASS |
| Supported quote | Exact quote on cited page is verified | PASS |
| Unsupported quote | Nonmatching quote remains unverified | PASS |
| Daily request cap | Enforce configured cap | PASS |
| Missing semantic model | Use lexical retrieval fallback | PASS |
| Storage failure | Roll back and remove temporary file | PASS |

These local checks use temporary data and test doubles. They do not substitute for PostgreSQL, provider accounts, or the target cloud.

## Acceptance checks after setup

1. Start PostgreSQL, apply Alembic migrations, and verify `/health/ready`.
2. Register two accounts; upload to one and confirm the other cannot list, read, analyze, or delete the paper.
3. Try malformed, encrypted, duplicate, and image-only PDFs.
4. Configure a provider key and run all six workflows. Check every quote and page against the original PDF.
5. Verify model usage, daily request/cost caps, and fallback after a provider error.
6. Compare semantic retrieval with lexical fallback if the optional model is installed.
7. Build and deploy containers with PostgreSQL/pgvector, secrets, durable private file storage, HTTPS, and a restricted frontend origin.

## Known limits

- Scanned/image-only PDFs need OCR and currently have no extracted text.
- The optional SentenceTransformer package/model was not installed during this build.
- Provider access and cost depend on account, region, quotas, and current pricing.
- In-memory rate limiting does not coordinate between API replicas.
- Live database, provider, browser acceptance, and Nimbus checks need those services and credentials.
