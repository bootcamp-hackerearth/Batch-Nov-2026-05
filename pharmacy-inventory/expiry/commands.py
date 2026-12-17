
import click

from flask import current_app
from expiry import run_database_expiry_job


def register_expiry_commands(app):

    @app.cli.command("run-expiry")
    def run_expiry():
        """Run the daily batch expiry job."""
        with app.app_context():
            result = run_database_expiry_job()

            click.echo(
                f"Expiry job completed for {result['run_date']}"
            )
            click.echo(f"Quarantined: {result['quarantined']}")
            click.echo(f"Near expiry: {result['near_expiry']}")
