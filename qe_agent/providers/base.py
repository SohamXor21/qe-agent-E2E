import shutil
import subprocess
import time
from pathlib import Path

from ..agentgen import agent_name


class ProviderError(Exception):
    pass


class Provider:
    """Runs one agent non-interactively. The agent must write ctx['output']; Python validates it."""
    name = "base"
    send_message_on_stdin = False

    def __init__(self, cfg):
        self.cfg = cfg

    def resolve(self, command):
        exe = shutil.which(command)
        if not exe:
            raise ProviderError(f"'{command}' not found on PATH. Install it or set '{self.name}.command' in qe_config.json")
        return exe

    def fmt(self, args):
        return [a.format(framework_repo=str(self.cfg.framework_repo)) for a in args]

    def build_command(self, agent, message):
        raise NotImplementedError

    def run(self, role, tier, ctx, log_path, timeout):
        agent = agent_name(role, tier)
        cmd = self.build_command(agent, ctx["message"])
        t = time.time()
        try:
            proc = subprocess.run(cmd, input=ctx["message"] if self.send_message_on_stdin else None,
                                  cwd=str(self.cfg.root), capture_output=True, text=True,
                                  encoding="utf-8", errors="replace", timeout=timeout)
            out, code = (proc.stdout or "") + "\n--- stderr ---\n" + (proc.stderr or ""), proc.returncode
        except subprocess.TimeoutExpired:
            out, code = f"TIMEOUT after {timeout}s", -1
        Path(log_path).write_text(f"provider={self.name} agent={agent} exit={code}\n"
                                  f"message={ctx['message']}\n\n{out}", encoding="utf-8")
        return {"agent": agent, "exit_code": code, "seconds": round(time.time() - t, 1)}
