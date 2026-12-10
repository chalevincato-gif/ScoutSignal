# Decisions

## Use PostgreSQL with a credential-free local option

PostgreSQL is the main deployment database. SQLite supports the same migrated MVP schema and lets a developer run the demo without a database service or account. The two modes each have their own database.

## Delegate website monitoring

Use changedetection.io for URL fetching, scheduled checks and snapshot history. Store snapshots and bounded text evidence in ScoutSignal to make later reviews reproducible. JavaScript rendering is configured on changedetection.io through its optional browser fetcher. Use browser rendering only for watches that require it.

## Keep evidence and interpretation distinct

Validate structured analyst output and resolve citations against stored excerpts. Construct observed facts on the server. Treat analyst summaries and interpretations as suggestions for a human review process. The mock is deterministic and its confidence values illustrate the schema.

## Store human decisions without campaign execution

A proposal starts pending. Approving or rejecting it stores a final decision and time. There are no advertising or outreach integrations in this slice.

## Keep local demo and authenticated deployments explicit

Demo is a shared, credential-free workspace for local use. Authenticated mode requires an expiring session and workspace membership. Production configuration rejects demo and requires an HTTPS deployment. Use Python's standard-library scrypt with random salts and store only digests of opaque session tokens.

## Use the database as the scheduling authority

Persist each monitoring cycle separately from its workflow operation records. Use a page lease and conditional updates in both databases, with row locking in PostgreSQL. Reuse the existing history cursor and evidence pipeline. Keep fetching with changedetection.io, and let ScoutSignal schedule ingestion and analysis. Run a separate worker process with bounded subprocess execution and retry delays.

## Preserve legacy ownership and review history

Assign all v0.1 brands to a reserved Demo workspace. Backfill terminal proposal decisions as audit records with an unknown reviewer. New authenticated decisions store the reviewer identity and optional comment in the transaction that changes proposal status.

## Retain the existing password derivation

Existing hashes use per-password random 16-byte salts and scrypt with N=32768, r=8, p=3, matching an OWASP-recommended profile. Account and session workflows retain that format. New account sessions revoke the session previously presented by the browser. Browser cross-origin mutations are rejected when Fetch Metadata identifies them, and account mutations still require a session-bound CSRF header. Validation errors omit submitted input.

## Verify citations in application code

SDKs transport plain research data to a configured model using a versioned instruction message. Local Pydantic validation and exact snapshot matching run for every result. Human interpretation and experiment review stay separate from the server's verified quotation channel. Historical analyses and their decisions remain attached to their original versions.

## Run v0.3.2 inference locally

Keep the deterministic mock and use local Ollama for real inference. Application and evaluation entry points reject external providers. Retain the OpenAI and Anthropic adapters and historical cost records. Require a loopback HTTP origin and a locally installed model. Disable cloud features in the Ollama server, run on CPU and begin with a quantized instruction model in the 3B to 4B range. API charges are zero. CPU, RAM, electricity, download size and latency remain separate considerations.

Reuse durable benchmark case claims, objective scoring and blinded review. See the [README setup and evaluation commands](../README.md#ai-providers-evidence-and-evaluation).

## Use JSON packets for blinded review

Share a randomized, provider-free packet and attribute submitted scorecards to workspace identities. Keep provider identity server-side until publication. Exclude obvious model self-identification from packets and treat coordinator knowledge and stylistic model clues as blinding limits. Publish individual scores and disagreements alongside aggregate metrics.


## Evaluate research interventions with a frozen holdout

Preserve the existing development benchmark, original export and blinded packet. Freeze new synthetic cases before inference. Use a separate experiment database, distinct run IDs and prompt versions, and the same local CPU model and generation settings across all arms. Use the original prompt as a new control at the shared runtime settings. Evaluate deterministic gating separately from rubric and citation instructions.

Associate observed factual text with the exact quote that supports it. Keep unsupported free-text claims as a separate review question. Require holdout results and genuine authenticated reviewers before using an experiment as evidence for a general quality improvement.
