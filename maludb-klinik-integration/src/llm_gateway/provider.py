from __future__ import annotations

import hashlib
import json
import subprocess
from dataclasses import dataclass
from typing import Any

from typing import Protocol, runtime_checkable

from models.source_package import SourcePackage
from models.claim import Claim


@runtime_checkable
class LLMProvider(Protocol):
    model_alias: str
    model_version: str

    def extract_claims(self, source_package: SourcePackage) -> list[Claim]:
        ...


DEFAULT_LLAMA_CLI = "llama-cli"

EXTRACTION_PROMPT_TEMPLATE = """\
Extrahiere aus dem folgenden klinischen Freitext-Befund alle medizinischen
Aussagen als SVO-Tripel (Subject-Verb-Object).
Gib die Antwort ALS NUR EIN JSON-ARRAY ohne erklärenden Text zurück.

Format:
[{{"subject": "Patient_X", "verb": "indicates", "object": "Diagnose_Y",
  "confidence": {"extraction": 0.95}}}]

Befund:
{content}
"""


@dataclass
class _ExtractionResult:
    claims: list[dict[str, Any]]
    model_alias: str
    input_hash: bytes
    output_hash: bytes


class LlamaCppQwenProvider:
    model_alias: str
    model_version: str

    def __init__(
        self,
        model_alias: str = "qwen-2.5-7b-instruct",
        model_path: str = "/var/lib/maludb/models/qwen2.5-7b-instruct-q4_k_m.gguf",
        model_version: str = "v1.2",
        llama_cli_path: str = DEFAULT_LLAMA_CLI,
        temperature: float = 0.0,
        max_tokens: int = 512,
    ):
        self.model_alias = model_alias
        self.model_version = model_version
        self._model_path = model_path
        self._llama_cli_path = llama_cli_path
        self._temperature = temperature
        self._max_tokens = max_tokens

    def extract_claims(self, source_package: SourcePackage) -> list[Claim]:
        result = self._run_extraction(source_package)
        return [
            Claim(
                subject=c.get("subject", ""),
                verb=c.get("verb", ""),
                predicate=c.get("predicate", {}),
                object_value=c.get("object"),
                confidence=c.get("confidence", {"extraction": 0.0}),
                source_package_id=0,
                statement_text=json.dumps(c, ensure_ascii=False),
            )
            for c in result.claims
        ]

    def _run_extraction(self, source_package: SourcePackage) -> _ExtractionResult:
        content_text = self._decode_content(source_package.content_bytes)
        prompt = EXTRACTION_PROMPT_TEMPLATE.format(content=content_text)

        input_hash = hashlib.sha256(prompt.encode("utf-8")).digest()

        output_text = self._call_llama(prompt)
        output_hash = hashlib.sha256(output_text.encode("utf-8")).digest()

        claims = self._parse_json_response(output_text)
        return _ExtractionResult(
            claims=claims,
            model_alias=self.model_alias,
            input_hash=input_hash,
            output_hash=output_hash,
        )

    def _call_llama(self, prompt: str) -> str:
        try:
            result = subprocess.run(
                [
                    self._llama_cli_path,
                    "-m", self._model_path,
                    "--temp", str(self._temperature),
                    "--n-predict", str(self._max_tokens),
                    "--no-display-prompt",
                    "-p", prompt,
                ],
                capture_output=True,
                text=True,
                timeout=60,
            )
            if result.returncode != 0:
                raise RuntimeError(
                    f"llama-cli failed with rc={result.returncode}: {result.stderr}"
                )
            return result.stdout.strip()
        except FileNotFoundError:
            raise RuntimeError(
                f"llama-cli not found at {self._llama_cli_path}. "
                "Install llama.cpp or set llama_cli_path."
            )

    @staticmethod
    def _decode_content(content_bytes: bytes) -> str:
        try:
            obj = json.loads(content_bytes.decode("utf-8"))
            return json.dumps(obj, ensure_ascii=False, indent=2)
        except (json.JSONDecodeError, UnicodeDecodeError):
            return content_bytes.decode("utf-8", errors="replace")

    @staticmethod
    def _parse_json_response(output: str) -> list[dict[str, Any]]:
        for attempt in range(3):
            for wrapper in ("```json", "```"):
                if wrapper in output:
                    start = output.find(wrapper) + len(wrapper)
                    end = output.find("```", start)
                    if end > start:
                        output = output[start:end]
                        break

            try:
                parsed = json.loads(output.strip())
                if parsed is None:
                    return []
                if isinstance(parsed, dict) and "claims" in parsed:
                    parsed = parsed["claims"]
                if isinstance(parsed, list):
                    return parsed
                return [parsed] if isinstance(parsed, dict) else []
            except json.JSONDecodeError:
                if attempt == 0:
                    output = output.replace("'", '"')
                continue

        return []


class DeterministicMockProvider:
    model_alias = "deterministic-mock"
    model_version = "v1.0"

    def extract_claims(self, source_package: SourcePackage) -> list[Claim]:
        content = LlamaCppQwenProvider._decode_content(source_package.content_bytes)

        diagnosis_keywords = [
            "Milzruptur", "Polytrauma", "Beckenringfraktur", "Thoraxprellung",
            "Fraktur", "Hämatom", "Schock", "Sepsis",
        ]

        found_diagnoses = [
            kw for kw in diagnosis_keywords if kw.lower() in content.lower()
        ]

        if not found_diagnoses:
            chief_complaint = ""
            try:
                obj = json.loads(content)
                chief_complaint = obj.get("chief_complaint", "")
            except json.JSONDecodeError:
                chief_complaint = content[:100]

            if chief_complaint:
                found_diagnoses = [chief_complaint]

        return [
            Claim(
                subject=source_package.source_reference.get("patient_id", "UNKNOWN"),
                verb="indicates",
                predicate={"finding": diag, "source": source_package.source_system},
                object_value=diag,
                confidence={"extraction": 0.88, "source": 0.90},
                source_package_id=0,
                statement_text=f"{source_package.source_reference.get('patient_id', 'UNKNOWN')} indicates {diag}",
            )
            for diag in found_diagnoses
        ]
