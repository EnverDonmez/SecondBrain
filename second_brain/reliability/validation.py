"""Deterministic validators over actual bytes, independent of the producing model."""

import hashlib
import io
import json
from collections.abc import Callable

from .schema import Check, CheckResult, Product, Status


def _json(text):
    def reject_constant(value):
        raise ValueError("Non-finite JSON constant")

    def unique_object(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("Duplicate JSON key")
            result[key] = value
        return result

    return json.loads(text, parse_constant=reject_constant, object_pairs_hook=unique_object)


def json_object(product, parameters, inputs):
    try:
        parsed = _json(product.text)
    except (ValueError, RecursionError):
        return Status.FAIL, "invalid_json"
    return (Status.PASS, "json_object") if isinstance(parsed, dict) else (Status.FAIL, "not_json_object")


def json_field_equals(product, parameters, inputs):
    from ..db import dumps

    field = parameters.get("field")
    if not isinstance(field, str) or not field or "expected" not in parameters:
        return Status.UNVERIFIED, "invalid_validator_parameters"
    try:
        parsed = _json(product.text)
    except (ValueError, RecursionError):
        return Status.FAIL, "invalid_json"
    if not isinstance(parsed, dict) or field not in parsed:
        return Status.FAIL, "json_field_missing"
    same = dumps(parsed[field]) == dumps(parameters["expected"])
    return (Status.PASS, "json_field_match") if same else (Status.FAIL, "json_field_mismatch")


def contains_text(product, parameters, inputs):
    text = parameters.get("text")
    if not isinstance(text, str) or not text:
        return Status.UNVERIFIED, "invalid_validator_parameters"
    return (Status.PASS, "text_present") if text in product.text else (Status.FAIL, "text_missing")


def image_size(product, parameters, inputs):
    from PIL import Image

    width, height = parameters.get("width"), parameters.get("height")
    if type(width) is not int or type(height) is not int or min(width, height) < 1:
        return Status.UNVERIFIED, "invalid_validator_parameters"
    content = product.artifacts.get(parameters.get("artifact", "final.png"))
    if content is None:
        return Status.FAIL, "artifact_missing"
    with Image.open(io.BytesIO(content)) as image:
        image.load()
        return (
            (Status.PASS, "image_size")
            if image.size == (width, height)
            else (Status.FAIL, "wrong_image_size")
        )


def sha256(product, parameters, inputs):
    content = product.artifacts.get(parameters.get("artifact", "final.png"))
    expected = parameters.get("sha256")
    if not isinstance(expected, str) or len(expected) != 64:
        return Status.UNVERIFIED, "invalid_validator_parameters"
    if content is None:
        return Status.FAIL, "artifact_missing"
    return (
        (Status.PASS, "hash_match")
        if hashlib.sha256(content).hexdigest() == expected
        else (Status.FAIL, "hash_mismatch")
    )


def composite_png(background: bytes, original: bytes, width: int, x: int, y: int) -> bytes:
    """Only proportional resize and translation, with fully bounded placement."""
    from PIL import Image

    if any(type(value) is not int for value in (width, x, y)) or width < 1 or min(x, y) < 0:
        raise ValueError("Invalid placement")
    with Image.open(io.BytesIO(background)) as raw_base, Image.open(io.BytesIO(original)) as raw_logo:
        if raw_logo.format != "PNG":
            raise ValueError("Original must be PNG")
        base, logo = raw_base.convert("RGBA"), raw_logo.convert("RGBA")
        height = max(1, round(logo.height * width / logo.width))
        if x + width > base.width or y + height > base.height:
            raise ValueError("Placement exceeds canvas")
        layer = logo.resize((width, height), Image.Resampling.LANCZOS)
        base.alpha_composite(layer, (x, y))
        stream = io.BytesIO()
        base.save(stream, format="PNG")
        return stream.getvalue()


def original_composite(product, parameters, inputs):
    from PIL import Image

    source = inputs.get(parameters.get("source", "logo.png"))
    background = inputs.get(parameters.get("background", "background.png"))
    content = product.artifacts.get(parameters.get("artifact", "final.png"))
    if source is None or background is None:
        return Status.UNVERIFIED, "original_asset_missing"
    if content is None:
        return Status.FAIL, "artifact_missing"
    if hashlib.sha256(source).hexdigest() != parameters.get("source_sha256"):
        return Status.FAIL, "source_hash_mismatch"
    expected = composite_png(background, source, parameters["width"], parameters["x"], parameters["y"])
    with Image.open(io.BytesIO(expected)) as reference, Image.open(io.BytesIO(content)) as actual:
        a, b = reference.convert("RGBA"), actual.convert("RGBA")
        same = a.size == b.size and a.tobytes() == b.tobytes()
    return (Status.PASS, "composite_pixels_match") if same else (Status.FAIL, "composite_pixels_mismatch")


class Validators:
    def __init__(self):
        self.registry: dict[str, Callable] = {
            "json_object": json_object,
            "json_field_equals": json_field_equals,
            "contains_text": contains_text,
            "image_size": image_size,
            "sha256": sha256,
            "original_composite": original_composite,
        }

    def run(self, rule_id: str, check: Check, product: Product, inputs) -> CheckResult:
        handler = self.registry.get(check.validator)
        if handler is None:
            return CheckResult(
                rule_id=rule_id, check_id=check.id, status=Status.UNVERIFIED, code="validator_unavailable"
            )
        try:
            status, code = handler(product, check.parameters, inputs)
            return CheckResult(rule_id=rule_id, check_id=check.id, status=status, code=code)
        except Exception:
            # Exceptions including corrupt bytes never count as proof or leak payloads.
            return CheckResult(
                rule_id=rule_id, check_id=check.id, status=Status.UNVERIFIED, code="validator_error"
            )
