from collections.abc import Mapping

from etl.payloads.base import PayloadRules
from etl.payloads.eodhd import EodhdPayloadRules
from etl.payloads.twelvedata import TwelveDataPayloadRules


class PayloadRulesRegistry:
    def __init__(self, rules: Mapping[str, PayloadRules]) -> None:
        self._rules = {name.lower(): rule for name, rule in rules.items()}

    @classmethod
    def default(cls) -> "PayloadRulesRegistry":
        return cls(
            {
                "twelvedata": TwelveDataPayloadRules(),
                "eodhd": EodhdPayloadRules(),
            }
        )

    def for_provider(self, provider: str) -> PayloadRules:
        key = provider.lower()
        if key not in self._rules:
            raise KeyError(f"No payload rules registered for provider '{provider}'")
        return self._rules[key]