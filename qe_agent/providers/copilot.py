from .base import Provider


class CopilotProvider(Provider):
    """GitHub Copilot CLI programmatic mode: `copilot -p <task> --agent <name>` with scoped tool permissions."""
    name = "copilot"

    def build_command(self, agent, message):
        c = self.cfg["copilot"]
        cmd = [self.resolve(c["command"]), "-p", message, "--agent", agent]
        for t in c.get("allow_tools", []):
            cmd += ["--allow-tool", t]
        for t in c.get("deny_tools", []):
            cmd += ["--deny-tool", t]
        return cmd + self.fmt(c.get("extra_args", []))
