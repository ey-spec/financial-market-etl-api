import pytest

from etl.payloads.base import ResponseCategory, parse_strict_json
from etl.payloads.eodhd import EodhdPayloadRules
from etl.payloads.registry import PayloadRulesRegistry
from etl.payloads.twelvedata import TwelveDataPayloadRules


def test_parse_strict_json_rejects_empty_and_nan() -> None:
    with pytest.raises(ValueError, match="empty"):
        parse_strict_json("   ")
    with pytest.raises(ValueError, match="Non-finite"):
        parse_strict_json('{"x": NaN}')


def test_twelvedata_valid_payload_and_no_data_and_error_in_200() -> None:
    rules = TwelveDataPayloadRules()
    ok_body = '{"meta":{"symbol":"AAPL"},"values":[{"datetime":"2024-01-02","open":"10","high":"11","low":"9","close":"10.5","volume":"100"}],"status":"ok"}'
    assert rules.classify("AAPL", 200, ok_body) is ResponseCategory.OK
    ok_res = rules.validate("AAPL", 200, ok_body)
    assert ok_res.valid is True
    assert ok_res.row_count == 1

    no_data = '{"code":400,"message":"No data is available on the specified dates.","status":"error"}'
    assert rules.classify("AAPL", 200, no_data) is ResponseCategory.NO_DATA
    nd_res = rules.validate("AAPL", 200, no_data)
    assert nd_res.valid is True
    assert nd_res.is_no_data is True
    assert nd_res.row_count == 0

    err_in_200 = '{"code":429,"message":"You have run out of API credits","status":"error"}'
    assert rules.classify("AAPL", 200, err_in_200) is ResponseCategory.RATE_LIMITED
    bad_res = rules.validate("AAPL", 200, err_in_200)
    assert bad_res.valid is False


def test_twelvedata_rejects_malformed_json_symbol_mismatch_and_bad_types() -> None:
    rules = TwelveDataPayloadRules()

    malformed = rules.validate("AAPL", 200, "{not-json")
    assert malformed.valid is False
    assert malformed.failure_reason is not None and "Invalid JSON" in malformed.failure_reason

    mismatch = rules.validate("AAPL", 200, '{"meta":{"symbol":"MSFT"},"values":[],"status":"ok"}')
    assert mismatch.valid is False
    assert mismatch.failure_reason is not None and "Symbol mismatch" in mismatch.failure_reason

    bad_close = rules.validate(
        "AAPL",
        200,
        '{"meta":{"symbol":"AAPL"},"values":[{"datetime":"2024-01-02","open":"10","high":"11","low":"9","close":null,"volume":"100"}],"status":"ok"}',
    )
    assert bad_close.valid is False

    missing_key = rules.validate(
        "AAPL",
        200,
        '{"meta":{"symbol":"AAPL"},"values":[{"datetime":"2024-01-02","open":"10","high":"11","low":"9","close":"10"}],"status":"ok"}',
    )
    assert missing_key.valid is False
    assert missing_key.failure_reason is not None and "volume" in missing_key.failure_reason


def test_eodhd_rules_classification_and_validation() -> None:
    rules = EodhdPayloadRules()
    ok = '[{"date":"2024-01-02","open":1,"high":2,"low":1,"close":1.5,"volume":50}]'
    assert rules.classify("COMI.EGX", 200, ok) is ResponseCategory.OK
    assert rules.validate("COMI.EGX", 200, ok).valid is True
    assert rules.validate("COMI.EGX", 200, "[]").row_count == 0
    assert rules.classify("COMI.EGX", 401, '{"message":"Unauthorized"}') is ResponseCategory.AUTH_ERROR
    assert rules.validate("COMI.EGX", 200, '{"error":"bad"}').valid is False


def test_payload_registry_is_case_insensitive_and_rejects_unknown() -> None:
    reg = PayloadRulesRegistry.default()
    assert isinstance(reg.for_provider("TwelveData"), TwelveDataPayloadRules)
    assert isinstance(reg.for_provider("EODHD"), EodhdPayloadRules)
    with pytest.raises(KeyError):
        reg.for_provider("unknown")
