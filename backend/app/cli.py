"""Commands for the GaitSafe AI team (`flask --app wsgi <command>`)."""
from __future__ import annotations

import click

from .extensions import db


def register_cli(app) -> None:
    @app.cli.command("reset-password")
    @click.argument("email")
    @click.password_option("--password", prompt="New password", help="Asked for when left out; never printed.")
    def reset_password(email: str, password: str) -> None:
        """Set a new password for EMAIL and sign out every phone of that account (docs/app-issues.md U45).

        There is no reset by email in this version; the app tells a family member to ask the team."""
        from .api.auth import PASSWORD_MIN
        from .models import Account, RefreshToken, utcnow
        from .security import hash_password

        if len(password) < PASSWORD_MIN:
            raise click.ClickException(f"The password needs at least {PASSWORD_MIN} characters.")
        account = Account.query.filter_by(email=email.strip().lower()).first()
        if account is None:
            raise click.ClickException("No account with this email.")
        account.password_hash = hash_password(password)
        now = utcnow()
        for row in RefreshToken.query.filter_by(account_id=account.id, revoked_at=None):
            row.revoked_at = now
        db.session.commit()
        click.echo("Password changed; every phone of this account must sign in again.")
