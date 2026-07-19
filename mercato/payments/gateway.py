"""A simulated payment gateway.

The gateway is deterministic so tests never flake: authorization outcome is
decided purely by the card number. Cards ending in ``0000`` are declined,
cards ending in ``0127`` simulate an insufficient-funds decline, everything
else authorizes. No real network calls are made.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from mercato.money import Money
from mercato.utils.ids import new_id


@dataclass(frozen=True)
class GatewayResult:
    """Outcome of a gateway operation."""

    approved: bool
    auth_code: Optional[str] = None
    decline_code: Optional[str] = None
    message: str = ""


class SimulatedGateway:
    """A fake card processor with deterministic outcomes."""

    def _last4(self, card_number: str) -> str:
        digits = "".join(ch for ch in card_number if ch.isdigit())
        return digits[-4:].rjust(4, "0")

    def authorize(self, amount: Money, card_number: str) -> GatewayResult:
        if not amount.is_positive():
            return GatewayResult(
                approved=False,
                decline_code="invalid_amount",
                message="Authorization amount must be positive",
            )
        last4 = self._last4(card_number)
        if last4 == "0000":
            return GatewayResult(
                approved=False,
                decline_code="card_declined",
                message="Your card was declined",
            )
        if last4 == "0127":
            return GatewayResult(
                approved=False,
                decline_code="insufficient_funds",
                message="Insufficient funds",
            )
        return GatewayResult(
            approved=True,
            auth_code=new_id("auth").upper(),
            message="Approved",
        )

    def capture(self, auth_code: str) -> GatewayResult:
        return GatewayResult(approved=True, auth_code=auth_code, message="Captured")

    def refund(self, auth_code: str, amount: Money) -> GatewayResult:
        return GatewayResult(approved=True, auth_code=auth_code, message="Refunded")
