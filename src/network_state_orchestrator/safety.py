from __future__ import annotations

from dataclasses import dataclass


class MutationDenied(RuntimeError):
    """Raised when a mutation is attempted without explicit confirmation."""


@dataclass(frozen=True)
class CommitRequest:
    """A proposed network/config mutation.

    REVIEW-HIGH: Any future adapter that executes this request is crossing a trust
    boundary. Keep preview and confirmation checks close to the mutation call.
    """

    target: str
    action: str
    payload_summary: str
    confirmed: bool = False

    def require_confirmation(self) -> None:
        # REVIEW-CRITICAL: Do not bypass this guard in real NetBox, SSH, NAPALM,
        # Ansible, Docker, or Containerlab mutation paths.
        if not self.confirmed:
            raise MutationDenied(
                f"Refusing to mutate {self.target}: explicit confirmation required for {self.action}."
            )
