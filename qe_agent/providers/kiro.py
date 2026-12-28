from .base import Provider


class KiroProvider(Provider):
    """kiro-cli headless mode: `kiro-cli chat --no-interactive --agent <name>` with the task piped on stdin.
    Uses your stored `kiro-cli login` session locally, or KIRO_API_KEY in CI (if your admin enables it)."""
    name = "kiro"
    send_message_on_stdin = True

    def build_command(self, agent, message):
        k = self.cfg["kiro"]
        return [self.resolve(k["command"]), "chat", "--no-interactive", "--agent", agent, *self.fmt(k.get("extra_args", []))]
