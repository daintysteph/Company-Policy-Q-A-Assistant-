#!/usr/bin/env python3
"""Run the supplied assessment questions against a running service."""
import csv
import json
from pathlib import Path
import re
from urllib.error import URLError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent
EXPECTED_ANSWERED = {str(i): i <= 12 for i in range(1, 16)}
EXPECTED_FACTS = {
    "1": ["20 working days", "25 working days"],
    "2": ["5 unused days", "31 March"],
    "3": ["more than 2 consecutive working days"],
    "4": ["Tuesday", "Thursday", "2 days per week"],
    "5": ["21 days", "line manager approval"],
    "6": ["30 days"],
    "7": ["within 24 hours", "lock and wipe", "police"],
    "8": ["NGN 400,000"],
    "9": ["10 working days", "3 months"],
    "10": ["NGN 15,000", "5 working days", "Compliance decides"],
    "11": ["NGN 80,000", "NGN 50,000", "line manager and Finance"],
    "12": ["NGN 150,000", "basic daily rate", "accrued but unused annual leave"],
}


def normalized(text: str) -> str:
    """Ignore Markdown decoration and whitespace as allowed by the contract."""
    return re.sub(r"[\s#*`]+", "", text).casefold()


def main() -> None:
    rows = []
    with (ROOT / "test_questions.csv").open(encoding="utf-8-sig", newline="") as source:
        for item in csv.DictReader(source):
            request = Request(
                "http://127.0.0.1:8000/ask",
                data=json.dumps({"question": item["question"]}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            try:
                with urlopen(request, timeout=60) as response:
                    result = json.loads(response.read())
            except (URLError, TimeoutError) as exc:
                raise SystemExit(f"Could not call service at http://127.0.0.1:8000/ask: {exc}")
            expected = EXPECTED_ANSWERED[item["id"]]
            actual = result["answered"]
            cited_sources = set()
            citation_errors = []
            for citation in result["citations"]:
                doc_id, section = citation["doc_id"], citation["section"]
                cited_sources.add(f"{doc_id}#{section}")
                policy_path = ROOT / "policies" / f"{doc_id}.md"
                if not policy_path.is_file():
                    citation_errors.append(f"unknown policy {doc_id}")
                else:
                    source = policy_path.read_text(encoding="utf-8")
                    section_match = re.search(
                        rf"^##\s+{re.escape(section)}\.\s.*?(?=^##\s+\d+\.|\Z)",
                        source, flags=re.MULTILINE | re.DOTALL,
                    )
                    if section_match is None or normalized(citation["quote"]) not in normalized(section_match.group(0)):
                        citation_errors.append(f"quote not found in {doc_id} section {section}")
            answer_text = result["answer"].casefold()
            missing_facts = [fact for fact in EXPECTED_FACTS.get(item["id"], []) if fact.casefold() not in answer_text]
            if expected and actual and not missing_facts and not citation_errors and result["citations"]:
                outcome, notes = "correct", ""
            elif expected and actual:
                details = []
                if missing_facts:
                    details.append("Missing expected facts: " + ", ".join(missing_facts) + ".")
                if citation_errors:
                    details.append("Citation issues: " + "; ".join(citation_errors) + ".")
                if not result["citations"]:
                    details.append("Answered response has no citations.")
                outcome, notes = "partially_correct", " ".join(details)
            elif not expected and not actual:
                if result["citations"]:
                    outcome, notes = "incorrect", "Refusal should have an empty citations list."
                else:
                    outcome, notes = "correct_refusal", ""
            elif expected and not actual:
                outcome, notes = "wrong_refusal", "The supplied policies contain an answer, but the service refused."
            elif not expected and actual:
                outcome, notes = "missed_refusal", "The supplied policies do not contain an answer, but the service answered."
            else:  # pragma: no cover - exhaustive boolean cases
                outcome, notes = "incorrect", "Unexpected response state."
            rows.append({
                "id": item["id"], "question": item["question"],
                "answered": str(actual).lower(), "answer": result["answer"],
                "citations": ";".join(sorted(cited_sources)),
                "outcome": outcome, "notes": notes,
            })
    with (ROOT / "results.csv").open("w", encoding="utf-8", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=["id", "question", "answered", "answer", "citations", "outcome", "notes"])
        writer.writeheader()
        writer.writerows(rows)
    counts = {}
    for row in rows:
        counts[row["outcome"]] = counts.get(row["outcome"], 0) + 1
    print(f"Evaluated {len(rows)} questions: {counts}")


if __name__ == "__main__":
    main()
