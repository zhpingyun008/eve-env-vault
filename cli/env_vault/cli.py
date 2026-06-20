"""Env Vault CLI — env-vault command line tool."""
import os
import sys
from pathlib import Path
from getpass import getpass

import click

from . import __version__
from .client import VaultClient
from .crypto import load_key, encrypt_vars, decrypt_vars, parse_dotenv, write_dotenv

# Pass context
class Context:
    def __init__(self):
        self.client = VaultClient()
        self.config_dir = Path.home() / ".env-vault"
        self.config_dir.mkdir(parents=True, exist_ok=True)

    def _get_project_id(self, project_name: str | None) -> str:
        """Resolve project ID from name or .env-vault config."""
        if project_name:
            projects = self.client.list_projects()
            for p in projects:
                if p["name"] == project_name:
                    return p["id"]
            raise click.ClickException(f"Project '{project_name}' not found")

        # Try local config
        config_file = Path(".env-vault/config.json")
        if config_file.exists():
            import json
            cfg = json.loads(config_file.read_text())
            if "project_id" in cfg:
                return cfg["project_id"]
        raise click.ClickException(
            "No project specified. Run 'env-vault init' or pass --project"
        )

    def _ensure_auth(self):
        self.client.load_token()
        if not self.client.token:
            raise click.ClickException(
                "Not logged in. Run 'env-vault login' first."
            )


@click.group()
@click.version_option(__version__, prog_name="env-vault")
@click.pass_context
def cli(ctx):
    """Env Vault — Team environment variable manager.

    Manage your team's .env files with AES-256-GCM encryption.
    """
    ctx.obj = Context()


@cli.command()
@click.option("--project", "-p", help="Project name to configure")
@click.pass_obj
def init(ctx: Context, project: str):
    """Initialize Env Vault in this directory."""
    ctx._ensure_auth()

    if not project:
        # List projects
        projects = ctx.client.list_projects()
        if not projects:
            click.echo("No projects found. Create one via the web panel first.")
            return
        click.echo("Available projects:")
        for i, p in enumerate(projects, 1):
            click.echo(f"  {i}. {p['name']}")
        choice = click.prompt("Select project number", type=int, default=1)
        project = projects[choice - 1]["name"]

    # Resolve project ID
    projects = ctx.client.list_projects()
    project_id = None
    project_name = project
    for p in projects:
        if p["name"] == project:
            project_id = p["id"]
            break
    if not project_id:
        raise click.ClickException(f"Project '{project}' not found")

    # Write config
    config_dir = Path(".env-vault")
    config_dir.mkdir(exist_ok=True)
    import json
    (config_dir / "config.json").write_text(json.dumps({
        "project_id": project_id,
        "project_name": project_name,
    }))

    # Generate or load encryption key
    key_path = config_dir / "key"
    load_key(key_path)

    # Generate .env.example
    env_example = Path(".env.example")
    if not env_example.exists():
        env_example.write_text("# Env Vault - Environment Variables\n# Copy to .env and fill in values\n\n")

    click.echo(f"  ✅ Initialized project '{project_name}' in .env-vault/")


@cli.command()
@click.option("--env", "-e", "env_name", default="dev", help="Environment (dev/staging/prod)")
@click.option("--project", "-p", help="Project name")
@click.option("--output", "-o", default=".env", help="Output file path")
@click.pass_obj
def pull(ctx: Context, env_name: str, project: str, output: str):
    """Download encrypted env vars from vault and decrypt to .env file."""
    ctx._ensure_auth()
    project_id = ctx._get_project_id(project)

    click.echo(f"  📥 Pulling {env_name} environment...")

    # Get encrypted vars from server
    data = ctx.client.get_vars(project_id, env_name)
    if not data.get("encrypted_data"):
        click.echo("  ℹ️  No variables found for this environment.")
        return

    # Load encryption key
    key_path = Path(".env-vault/key")
    if not key_path.exists():
        raise click.ClickException(
            "No encryption key found. Run 'env-vault init' first."
        )
    key_b64 = key_path.read_text().strip()

    # Decrypt
    try:
        vars_dict = decrypt_vars(
            data["encrypted_data"],
            data["nonce"],
            data["tag"],
            key_b64,
        )
    except Exception as e:
        raise click.ClickException(f"Decryption failed: {e}. Wrong key?")

    # Write .env file
    write_dotenv(Path(output), vars_dict)
    click.echo(f"  ✅ Written {len(vars_dict)} variables to {output}")


@cli.command()
@click.option("--env", "-e", "env_name", default="dev", help="Environment (dev/staging/prod)")
@click.option("--project", "-p", help="Project name")
@click.option("--input", "-i", "input_file", default=".env", help="Input .env file path")
@click.option("--message", "-m", default="", help="Version history message")
@click.pass_obj
def push(ctx: Context, env_name: str, project: str, input_file: str, message: str):
    """Encrypt local .env and push to vault."""
    ctx._ensure_auth()
    project_id = ctx._get_project_id(project)

    click.echo(f"  📤 Pushing to {env_name} environment...")

    # Parse .env file
    env_path = Path(input_file)
    if not env_path.exists():
        raise click.ClickException(f"File not found: {input_file}")
    vars_dict = parse_dotenv(env_path)

    if not vars_dict:
        click.echo("  ⚠️  No variables found in file.")
        return

    # Load encryption key
    key_path = Path(".env-vault/key")
    if not key_path.exists():
        raise click.ClickException(
            "No encryption key found. Run 'env-vault init' first."
        )
    key_b64 = key_path.read_text().strip()

    # Encrypt
    encrypted_data, nonce, tag = encrypt_vars(vars_dict, key_b64)
    key_id = "env-vault-key-1"

    # Push to server
    ctx.client.put_vars(project_id, env_name, encrypted_data, nonce, tag, key_id)
    click.echo(f"  ✅ Pushed {len(vars_dict)} variables to {env_name}")


@cli.command()
@click.option("--env", "-e", "env_name", default="dev", help="Environment (dev/staging/prod)")
@click.option("--project", "-p", help="Project name")
@click.pass_obj
def diff(ctx: Context, env_name: str, project: str):
    """Show differences between local .env and vault."""
    ctx._ensure_auth()
    project_id = ctx._get_project_id(project)

    # Get remote vars
    data = ctx.client.get_vars(project_id, env_name)

    key_path = Path(".env-vault/key")
    if not key_path.exists():
        raise click.ClickException("No encryption key found. Run 'env-vault init' first.")
    key_b64 = key_path.read_text().strip()

    remote_vars = {}
    if data.get("encrypted_data"):
        try:
            remote_vars = decrypt_vars(data["encrypted_data"], data["nonce"], data["tag"], key_b64)
        except Exception as e:
            click.echo(f"  ⚠️  Could not decrypt remote vars: {e}")

    # Parse local .env
    local_vars = parse_dotenv(Path(".env"))

    # Compute diff
    all_keys = set(list(local_vars.keys()) + list(remote_vars.keys()))
    added = []
    removed = []
    changed = []
    unchanged = 0

    for key in sorted(all_keys):
        local_val = local_vars.get(key, "")
        remote_val = remote_vars.get(key, "")
        if key not in remote_vars:
            added.append(key)
        elif key not in local_vars:
            removed.append(key)
        elif local_val != remote_val:
            changed.append(key)
        else:
            unchanged += 1

    # Display
    click.echo(f"  📊 Diff for '{env_name}' environment:")
    click.echo(f"  ─────────────────────────────────")
    if added:
        click.echo(f"  🟢 Added ({len(added)}): {', '.join(added)}")
    if removed:
        click.echo(f"  🔴 Removed ({len(removed)}): {', '.join(removed)}")
    if changed:
        click.echo(f"  🟡 Changed ({len(changed)}): {', '.join(changed)}")
    click.echo(f"  ⚪ Unchanged: {unchanged}")
    click.echo(f"  Total: {len(all_keys)} keys")


@cli.command(name="list")
@click.option("--project", "-p", help="Project name")
@click.pass_obj
def list_cmd(ctx: Context, project: str):
    """List environments for a project."""
    ctx._ensure_auth()

    if project:
        project_id = ctx._get_project_id(project)
        envs = ctx.client.list_environments(project_id)
        click.echo(f"  Environments for '{project}':")
        for e in envs:
            click.echo(f"    • {e['name']}")
    else:
        projects = ctx.client.list_projects()
        click.echo("  Projects:")
        for p in projects:
            click.echo(f"    • {p['name']} ({p.get('member_count', 0)} members)")


@cli.command()
@click.option("--email", prompt="Email", help="Login email")
@click.option("--password", prompt=True, hide_input=True, help="Login password")
@click.option("--register", is_flag=True, help="Register new account")
@click.option("--name", help="Name (required for registration)")
@click.pass_obj
def login(ctx: Context, email: str, password: str, register: bool, name: str):
    """Authenticate with Env Vault."""
    if register:
        if not name:
            name = click.prompt("Name")
        ctx.client.register(email, password, name)
    else:
        ctx.client.login(email, password)


def main():
    cli(auto_envvar_prefix="ENV_VAULT")


if __name__ == "__main__":
    main()
