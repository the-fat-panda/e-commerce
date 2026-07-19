"""User and address domain models."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import List, Optional

from mercato.utils.dates import utcnow


@dataclass
class Address:
    """A postal address.

    ``line2`` (apartment/suite) and ``state`` (province/region) are optional —
    many valid addresses, particularly outside the US, have neither.
    """

    id: str
    line1: str
    city: str
    postal_code: str
    country: str
    line2: Optional[str] = None
    state: Optional[str] = None
    phone: Optional[str] = None

    @property
    def is_domestic_us(self) -> bool:
        return self.country.upper() in ("US", "USA", "UNITED STATES")


@dataclass
class User:
    """A customer account."""

    id: str
    email: str
    name: str
    addresses: List[Address] = field(default_factory=list)
    default_address_id: Optional[str] = None
    created_at: datetime = field(default_factory=utcnow)

    def default_address(self) -> Optional[Address]:
        if self.default_address_id is None:
            return self.addresses[0] if self.addresses else None
        for address in self.addresses:
            if address.id == self.default_address_id:
                return address
        return None

    def get_address(self, address_id: str) -> Optional[Address]:
        for address in self.addresses:
            if address.id == address_id:
                return address
        return None
