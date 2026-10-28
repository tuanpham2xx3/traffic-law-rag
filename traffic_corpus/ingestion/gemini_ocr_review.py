"""Structured Gemini OCR review through a local OpenAI-compatible 9Router."""

from __future__ import annotations

import base64
import hashlib
import json
import os
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any


PROMPT_VERSION = "traffic-ocr-review-v1"
ALLOWED_VERDICTS = {"clean", "issues_found", "uncertain"}
ALLOWED_ISSUE_TYPES = {
    "garbage_token",
    "strange_character",
    "mojibake",
    "word_break",
    "legal_marker",
    "number_or_unit",
    "layout_loss",
}
ALLOWED_SUPPORT = {"page_image", "nearby_text", "language_rule", "none"}


class OcrReviewError(RuntimeError):
    pass


@dataclass(frozen=True)
class ReviewerConfig:
    base_url: str = "http://127.0.0.1:20128/v1"
    api_key: str = ""
    model: str = "ag/gemini-3.1-pro-low"
    expected_response_model: str = ""
    timeout_seconds: int = 180
    max_retries: int = 3
    cache_dir: Path = Path("data/laws/preprocessed/_runs/ocr_v2/_cache/gemini")

    @classmethod
    def from_env(cls) -> "ReviewerConfig":
        return cls(
            base_url=os.getenv("OCR_REVIEW_BASE_URL", "http://127.0.0.1:20128/v1").rstrip("/"),
            api_key=os.getenv("OCR_REVIEW_API_KEY", ""),
            model=os.getenv("OCR_REVIEW_MODEL", "ag/gemini-3.1-pro-low"),
            expected_response_model=os.getenv("OCR_REVIEW_EXPECTED_RESPONSE_MODEL", ""),
            timeout_seconds=int(os.getenv("OCR_REVIEW_TIMEOUT_SECONDS", "180")),
            max_retries=int(os.getenv("OCR_REVIEW_MAX_RETRIES", "3")),
            cache_dir=Path(
                os.getenv(
                    "OCR_REVIEW_CACHE_DIR",
                    "data/laws/preprocessed/_runs/ocr_v2/_cache/gemini",
                )
            ),
        )


def _json_request(
    url: str,
    *,
    method: str = "GET",
    payload: dict[str, Any] | None = None,
    api_key: str = "",
    timeout: int = 180,
) -> dict[str, Any]:
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8") if payload is not None else None
    headers = {"Accept": "application/json"}
    if payload is not None:
        headers["Content-Type"] = "application/json"
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    request = urllib.request.Request(url, data=data, headers=headers, method=method)
    with urllib.request.urlopen(request, timeout=timeout) as response:
        value = json.loads(response.read().decode("utf-8"))
    if not isinstance(value, dict):
        raise OcrReviewError("9Router returned a non-object JSON response")
    return value


class NineRouterOcrReviewer:
    def __init__(self, config: ReviewerConfig | None = None) -> None:
        self.config = config or ReviewerConfig.from_env()

    def discover_models(self) -> list[str]:
        response = _json_request(
            f"{self.config.base_url}/models",
            api_key=self.config.api_key,
            timeout=min(self.config.timeout_seconds, 30),
        )
        return [
            str(row.get("id"))
            for row in response.get("data", [])
            if isinstance(row, dict) and row.get("id")
        ]

    def preflight(self) -> dict[str, Any]:
        models = self.discover_models()
        if self.config.model not in models:
            raise OcrReviewError(
                f"Pinned model {self.config.model!r} is unavailable; available Gemini 3.1 models: "
                + ", ".join(model for model in models if "gemini-3.1" in model.lower())
            )
        response = self._request_with_retry(
            {
                "model": self.config.model,
                "stream": False,
                "temperature": 0,
                "messages": [
                    {
                        "role": "user",
                        "content": "Return only the word OCR_PREFLIGHT_OK.",
                    }
                ],
            }
        )
        actual_model = str(response.get("model") or "")
        if not _model_matches(self.config.expected_response_model or self.config.model, actual_model):
            raise OcrReviewError(
                f"9Router preflight model mismatch: requested={self.config.model!r}, actual={actual_model!r}"
            )
        return {
            "ok": True,
            "model": self.config.model,
            "actual_model": actual_model,
            "models_total": len(models),
        }

    def review_page(
        self,
        *,
        doc_id: str,
        page: int,
        text: str,
        extract_method: str,
        deterministic_findings: list[dict[str, Any]] | None = None,
        image_png: bytes | None = None,
    ) -> dict[str, Any]:
        cache_key = self._cache_key(
            doc_id=doc_id,
            page=page,
            text=text,
            extract_method=extract_method,
            image_png=image_png,
        )
        cache_path = self.config.cache_dir / f"{cache_key}.json"
        if cache_path.is_file():
            cached = json.loads(cache_path.read_text(encoding="utf-8"))
            if (cached.get('cache_key') != cache_key or cached.get('requested_model') != self.config.model
                    or cached.get('doc_id') != doc_id or type(cached.get('page')) is not int
                    or cached.get('page') != page or cached.get('extract_method') != extract_method
                    or not _model_matches(self.config.expected_response_model or self.config.model,
                                          str(cached.get('actual_model') or ''))):
                raise OcrReviewError('OCR review cache identity mismatch')
            validate_review(cached, doc_id=doc_id, page=page, text=text)
            cached["cache_hit"] = True
            return cached

        content: list[dict[str, Any]] = [
            {
                "type": "text",
                "text": self._prompt(
                    doc_id=doc_id,
                    page=page,
                    text=text,
                    extract_method=extract_method,
                    deterministic_findings=deterministic_findings or [],
                ),
            }
        ]
        if image_png:
            encoded = base64.b64encode(image_png).decode("ascii")
            content.append({"type": "image_url", "image_url": {"url": f"data:image/png;base64,{encoded}"}})
        payload = {
            "model": self.config.model,
            "stream": False,
            "temperature": 0,
            "messages": [{"role": "user", "content": content}],
        }
        response = self._request_with_retry(payload)
        actual_model = str(response.get("model") or "")
        if not _model_matches(self.config.expected_response_model or self.config.model, actual_model):
            raise OcrReviewError(
                f"9Router model identity mismatch: requested={self.config.model!r}, actual={actual_model!r}"
            )
        try:
            raw_content = response["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise OcrReviewError("9Router response has no assistant content") from exc
        review = validate_review(_parse_json_content(str(raw_content)), doc_id=doc_id, page=page, text=text)
        result = {
            "schema_version": "ocr-gemini-review-v1",
            "prompt_version": PROMPT_VERSION,
            "doc_id": doc_id,
            "page": page,
            "requested_model": self.config.model,
            "actual_model": actual_model,
            "extract_method": extract_method,
            "review_mode": "image_and_text" if image_png else "text_only",
            "verdict": review["verdict"],
            "issues": review["issues"],
            "usage": response.get("usage") or {},
            "cache_key": cache_key,
            "cache_hit": False,
        }
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        temp_path = cache_path.with_suffix(".tmp")
        temp_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        temp_path.replace(cache_path)
        return result

    def _request_with_retry(self, payload: dict[str, Any]) -> dict[str, Any]:
        last_error: Exception | None = None
        for attempt in range(self.config.max_retries + 1):
            try:
                return _json_request(
                    f"{self.config.base_url}/chat/completions",
                    method="POST",
                    payload=payload,
                    api_key=self.config.api_key,
                    timeout=self.config.timeout_seconds,
                )
            except urllib.error.HTTPError as exc:
                last_error = exc
                if exc.code not in {408, 429, 500, 502, 503, 504} or attempt >= self.config.max_retries:
                    break
            except (urllib.error.URLError, TimeoutError) as exc:
                last_error = exc
                if attempt >= self.config.max_retries:
                    break
            time.sleep(min(8.0, 0.75 * (2**attempt)))
        raise OcrReviewError(f"9Router request failed after retries: {type(last_error).__name__}") from last_error

    def _cache_key(
        self,
        *,
        doc_id: str,
        page: int,
        text: str,
        extract_method: str,
        image_png: bytes | None,
    ) -> str:
        digest = hashlib.sha256()
        if self.config.expected_response_model:
            digest.update(self.config.expected_response_model.encode('utf-8'))
            digest.update(b'\0')
        for value in (PROMPT_VERSION, self.config.model, doc_id, str(page), extract_method, text):
            digest.update(value.encode("utf-8"))
            digest.update(b"\0")
        digest.update(image_png or b"")
        return digest.hexdigest()

    @staticmethod
    def _prompt(
        *,
        doc_id: str,
        page: int,
        text: str,
        extract_method: str,
        deterministic_findings: list[dict[str, Any]],
    ) -> str:
        schema = {
            "doc_id": doc_id,
            "page": page,
            "verdict": "clean|issues_found|uncertain",
            "issues": [
                {
                    "type": "garbage_token|strange_character|mojibake|word_break|legal_marker|number_or_unit|layout_loss",
                    "original": "exact substring from OCR text",
                    "suggestion": "minimal replacement or empty",
                    "left_context": "text immediately before occurrence",
                    "right_context": "text immediately after occurrence",
                    "confidence": 0.0,
                    "reason": "brief reason",
                    "source_support": "page_image|nearby_text|language_rule|none",
                }
            ],
        }
        return (
            "Bạn là bộ kiểm định OCR tiếng Việt cho văn bản pháp luật. Không tóm tắt, không viết lại "
            "câu và không tự bổ sung nội dung. Hãy rà toàn bộ text, đối chiếu ảnh trang nếu có. Tìm ký "
            "tự lạ/mojibake, từ vô nghĩa, ghép-tách từ, mất hoặc lặp dòng, đảo cột và nhầm ký tự. Đặc "
            "biệt thận trọng với Điều/Khoản/Điểm, số văn bản, tiền, ngày, đơn vị và biển số. original "
            "phải là substring chính xác trong OCR text; suggestion là bản vá nhỏ nhất. Nếu không chắc, "
            "dùng verdict=uncertain hoặc confidence thấp. Chỉ trả một JSON object hợp schema, không code fence.\n"
            f"SCHEMA={json.dumps(schema, ensure_ascii=False)}\n"
            f"DOC_ID={doc_id}\nPAGE={page}\nEXTRACT_METHOD={extract_method}\n"
            f"DETERMINISTIC_FINDINGS={json.dumps(deterministic_findings, ensure_ascii=False)}\n"
            "OCR_TEXT_BEGIN\n"
            f"{text}\n"
            "OCR_TEXT_END"
        )


def _model_matches(requested: str, actual: str) -> bool:
    return bool(actual) and requested.rsplit("/", 1)[-1].lower() == actual.rsplit("/", 1)[-1].lower()


def _parse_json_content(content: str) -> dict[str, Any]:
    value = content.strip()
    if value.startswith("```"):
        lines = value.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        value = "\n".join(lines).strip()
    try:
        parsed = json.loads(value)
    except json.JSONDecodeError as exc:
        raise OcrReviewError("Gemini returned malformed JSON") from exc
    if not isinstance(parsed, dict):
        raise OcrReviewError("Gemini review must be a JSON object")
    return parsed


def validate_review(value: dict[str, Any], *, doc_id: str, page: int, text: str) -> dict[str, Any]:
    if str(value.get("doc_id")) != doc_id or value.get("page") != page:
        raise OcrReviewError("Gemini review document/page identity mismatch")
    verdict = str(value.get("verdict") or "")
    if verdict not in ALLOWED_VERDICTS:
        raise OcrReviewError(f"Invalid Gemini review verdict: {verdict!r}")
    raw_issues = value.get("issues")
    if not isinstance(raw_issues, list):
        raise OcrReviewError("Gemini review issues must be a list")
    issues: list[dict[str, Any]] = []
    for raw in raw_issues:
        if not isinstance(raw, dict):
            raise OcrReviewError("Gemini review issue must be an object")
        issue_type = str(raw.get("type") or "")
        support = str(raw.get("source_support") or "none")
        original = str(raw.get("original") or "")
        suggestion = str(raw.get("suggestion") or "")
        try:
            confidence = float(raw.get("confidence"))
        except (TypeError, ValueError) as exc:
            raise OcrReviewError("Gemini review confidence must be numeric") from exc
        if issue_type not in ALLOWED_ISSUE_TYPES or support not in ALLOWED_SUPPORT:
            raise OcrReviewError("Gemini review contains an unsupported enum value")
        if not 0.0 <= confidence <= 1.0:
            raise OcrReviewError("Gemini review confidence is outside [0,1]")
        if original and original not in text:
            raise OcrReviewError(f"Gemini original is not present in OCR text: {original!r}")
        issues.append(
            {
                "type": issue_type,
                "original": original,
                "suggestion": suggestion,
                "left_context": str(raw.get("left_context") or ""),
                "right_context": str(raw.get("right_context") or ""),
                "confidence": confidence,
                "reason": str(raw.get("reason") or ""),
                "source_support": support,
            }
        )
    if verdict == "clean" and issues:
        raise OcrReviewError("Clean verdict cannot contain issues")
    if verdict == "issues_found" and not issues:
        raise OcrReviewError("issues_found verdict must contain at least one issue")
    return {"doc_id": doc_id, "page": page, "verdict": verdict, "issues": issues}
