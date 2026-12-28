from .base import Provider, ProviderError


def get_provider(name, cfg):
    name = (name or cfg["provider"]).lower()
    if name == "kiro":
        from .kiro import KiroProvider
        return KiroProvider(cfg)
    if name == "copilot":
        from .copilot import CopilotProvider
        return CopilotProvider(cfg)
    if name == "mock":
        from .mock import MockProvider
        return MockProvider(cfg)
    raise ProviderError(f"Unknown provider '{name}' (use kiro, copilot or mock)")


__all__ = ["get_provider", "Provider", "ProviderError"]
