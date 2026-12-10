# Kestrel Nova Company Policy Q&A Assistant

A small, dependency-free REST service that answers employee questions from the fictional policy documents in `policies/`. Answers use policy evidence and include document IDs, section numbers, and exact source quotes. When the policies do not cover a topic, the service returns a refusal with no citations.

## Installation

Requires Python 3.10 or newer. The service uses only Python's standard library, so there are no packages or API keys to install.

```sh
git clone https://github.com/daintysteph/Company-Policy-Q-A-Assistant-.git
cd Company-Policy-Q-A-Assistant-
```

## Run the service

```sh
python3 server.py
```

The service listens on port 8000 by default. To change it, set `PORT` before starting it (for example, `PORT=8080 python3 server.py`). `.env.example` documents this setting; the service reads the environment directly. Check it with `curl http://localhost:8000/health`, then ask a question:

```sh
curl -X POST http://localhost:8000/ask \
  -H 'Content-Type: application/json' \
  -d '{"question":"How many days of annual leave do I get after my probation ends?"}'
```

## Architecture

```mermaid
flowchart LR
    Q[Employee question] --> API[POST /ask]
    API --> R[Local section retriever]
    P[(Markdown policy files)] --> R
    R --> A[Grounded answer rules]
    A --> C[Answer with exact quotes and citations]
    A -->|No supporting policy evidence| F[Refusal with no citations]
    C --> API
    F --> API
```

The service loads numbered policy sections at startup. Retrieval uses local keyword overlap and synonyms; answer rules cite matching source text, while unsupported questions receive a refusal. There is no external model or database.

## Reviewer quick start

From a terminal, run:

```sh
git clone https://github.com/daintysteph/Company-Policy-Q-A-Assistant-.git
cd Company-Policy-Q-A-Assistant-
python3 --version  # requires Python 3.10+
python3 server.py
```

In a second terminal, from the project directory, verify the service and run the 15-question evaluation:

```sh
curl http://localhost:8000/health
python3 evaluate.py
```

`evaluate.py` writes the results to `results.csv`. No package installation, API key, or database setup is required.

The supplied contract is in [`API_CONTRACT.md`](API_CONTRACT.md). The questions and policy source files are included in [`test_questions.csv`](test_questions.csv) and [`policies/`](policies/).

## Models and design

- **Models:** none. The service runs locally without an LLM, embedding model, network access, or secret key.
- **Retrieval:** policy files are parsed into top-level numbered sections. A local lexical retriever ranks sections by query term overlap, with a small synonym map for common paraphrases. It considers up to six candidate sections for supported answer rules; the generic extractive fallback returns its top section. Multi-part answers can cite several sections.
- **Answer generation:** common policy questions are answered from explicit policy passages with grounded response templates. The general fallback returns retrieved policy text verbatim, rather than inventing an unsupported paraphrase. Citations use exact quotes from the source Markdown; quotes are checked before the response is returned.
- **Refusal:** the assistant refuses when the policy corpus lacks the requested subject or when lexical retrieval does not find sufficient support. Refusals have `answered: false` and an empty citations list. It does not infer pension, stock-option, or other missing benefits.
- **Tradeoff:** lexical retrieval and deterministic response logic are lightweight and reproducible, but they are less flexible than semantic embeddings and a capable language model. New policy topics can require synonym or response-rule updates. The service is designed for this assessment corpus, not as a general HR decision system.

## Evaluation

With the service running on port 8000, run:

```sh
python3 evaluate.py
```

This sends all 15 supplied questions to `POST /ask` and writes one row per question to [`results.csv`](results.csv). It checks expected answer facts, verifies cited quotes against the cited policy sections, and records failures with notes. Questions 13–15 are correctly refused because the corpus does not state a pension contribution, stock-option vesting schedule, or dog/office rule.

| Result | Count |
| --- | ---: |
| Correct answers | 12 |
| Correct refusals | 3 |
| Failures | 0 |

