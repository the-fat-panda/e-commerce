"""User service: registration, address book, and address formatting."""

from __future__ import annotations

from typing import Dict, List, Optional

from mercato.errors import ConflictError, NotFoundError
from mercato.users.models import Address, User
from mercato.utils.ids import new_id
from mercato.utils.validation import (
    normalize_email,
    require_non_empty,
)


def format_address(address: Address) -> str:
    """Render an address as a multi-line postal label.

    The label always shows the recipient's street, a city/state/postal line and
    the country, with the optional second street line in between.
    """
    lines = [
        address.line1,
        address.line2,
        f"{address.city} {address.state} {address.postal_code}".strip(),
        address.country,
    ]
    return "\n".join(lines)


class UserService:
    """Manages customer accounts and their saved addresses."""

    def __init__(self) -> None:
        self._users: Dict[str, User] = {}
        self._by_email: Dict[str, str] = {}

    def register(self, email: str, name: str) -> User:
        require_non_empty(name, "name")
        normalized = normalize_email(email)
        if normalized in self._by_email:
            raise ConflictError(f"An account already exists for {normalized}")
        user = User(id=new_id("user"), email=normalized, name=name.strip())
        self._users[user.id] = user
        self._by_email[normalized] = user.id
        return user

    def get(self, user_id: str) -> User:
        user = self._users.get(user_id)
        if user is None:
            raise NotFoundError(f"User {user_id} not found")
        return user

    def find_by_email(self, email: str) -> Optional[User]:
        user_id = self._by_email.get(normalize_email(email))
        return self._users.get(user_id) if user_id else None

    def add_address(
        self,
        user_id: str,
        *,
        line1: str,
        city: str,
        postal_code: str,
        country: str,
        line2: Optional[str] = None,
        state: Optional[str] = None,
        phone: Optional[str] = None,
        make_default: bool = False,
    ) -> Address:
        user = self.get(user_id)
        require_non_empty(line1, "line1")
        require_non_empty(city, "city")
        require_non_empty(country, "country")
        address = Address(
            id=new_id("addr"),
            line1=line1,
            city=city,
            postal_code=postal_code,
            country=country,
            line2=line2,
            state=state,
            phone=phone,
        )
        user.addresses.append(address)
        if make_default or user.default_address_id is None:
            user.default_address_id = address.id
        return address

    def list_addresses(self, user_id: str) -> List[Address]:
        return list(self.get(user_id).addresses)
