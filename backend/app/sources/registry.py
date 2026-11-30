"""Pick the source provider for a name: the real client, or the stub in tests and CI."""

from app.config import Settings
from app.sources.base import SourceNotFound, SourceProvider, SourceUnavailable
from app.sources.core import CoreProvider
from app.sources.stub import StubProvider

PROVIDERS = ("core",)


def get_source_provider(name: str, settings: Settings) -> SourceProvider:
    if name not in PROVIDERS:
        raise SourceNotFound(name)
    if settings.source_mode == "stub":
        return StubProvider()
    if not settings.core_api_key:
        raise SourceUnavailable("no CORE_API_KEY")
    return CoreProvider(settings.core_api_key)
