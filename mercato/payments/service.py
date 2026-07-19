"""Payment service: charge orders and issue refunds via the gateway."""

from __future__ import annotations

from typing import Dict, Optional

from mercato.errors import NotFoundError, PaymentError, ValidationError
from mercato.money import Money
from mercato.payments.gateway import SimulatedGateway
from mercato.payments.models import Payment, PaymentStatus, Refund
from mercato.utils.ids import new_id


class PaymentService:
    """Charges and refunds, backed by a (simulated) gateway."""

    def __init__(self, gateway: Optional[SimulatedGateway] = None) -> None:
        self.gateway = gateway or SimulatedGateway()
        self._payments: Dict[str, Payment] = {}

    def charge(self, order_id: str, amount: Money, card_number: str) -> Payment:
        """Authorize and capture a payment for an order.

        Raises :class:`PaymentError` if the gateway declines.
        """
        result = self.gateway.authorize(amount, card_number)
        if not result.approved:
            raise PaymentError(result.message, decline_code=result.decline_code)
        self.gateway.capture(result.auth_code)
        payment = Payment(
            id=new_id("pay"),
            order_id=order_id,
            amount=amount,
            status=PaymentStatus.CAPTURED,
            last4=self.gateway._last4(card_number),
            auth_code=result.auth_code,
        )
        self._payments[payment.id] = payment
        return payment

    def get(self, payment_id: str) -> Payment:
        payment = self._payments.get(payment_id)
        if payment is None:
            raise NotFoundError(f"Payment {payment_id} not found")
        return payment

    def find_for_order(self, order_id: str) -> Optional[Payment]:
        for payment in self._payments.values():
            if payment.order_id == order_id:
                return payment
        return None

    def refund(self, payment_id: str, amount: Optional[Money] = None,
               reason: str = "") -> Refund:
        """Refund all or part of a captured payment.

        Refund amount defaults to the remaining net-captured balance and may
        not exceed it.
        """
        payment = self.get(payment_id)
        remaining = payment.net_captured
        if amount is None:
            amount = remaining
        if not amount.is_positive():
            raise ValidationError("refund amount must be positive")
        if amount > remaining:
            raise ValidationError(
                f"refund of {amount} exceeds remaining {remaining}")

        result = self.gateway.refund(payment.auth_code, amount)
        if not result.approved:
            raise PaymentError(result.message)

        refund = Refund(id=new_id("ref"), amount=amount, reason=reason)
        payment.refunds.append(refund)
        if payment.net_captured.is_zero():
            payment.status = PaymentStatus.REFUNDED
        else:
            payment.status = PaymentStatus.PARTIALLY_REFUNDED
        return refund
