"""Ready-made source/layer combinations (used by the GUI and the CLI)."""

from __future__ import annotations

from pathlib import Path

from isoblend.config.schema import LIGHT_BLUE, YELLOW, IsosurfaceLayer, SourceConfig
from isoblend.io.names import parse_mode_name, partner_path


def resolvent_sources(response_path: str | Path, forcing_path: str | Path | None = None) -> dict:
    """{"response": ..., "forcing": ...} for a resolvent response file; the forcing is found by name."""
    response_path = Path(response_path)
    if parse_mode_name(response_path)["kind"] != "response":
        raise ValueError(f"{response_path.name} does not look like a resolvent response file")
    forcing = Path(forcing_path) if forcing_path else partner_path(response_path, "forcing")
    if not forcing.exists():
        raise FileNotFoundError(f"No forcing file found for {response_path.name} (looked for {forcing.name})")
    return {"response": SourceConfig(path=str(response_path)), "forcing": SourceConfig(path=str(forcing))}


def response_forcing_layers(response_field: str, forcing_field: str | None = None, level: float = 0.2,
                            forcing_level: float | None = None, part: str = "real") -> list[IsosurfaceLayer]:
    """Response ± pair (red/blue) followed by the forcing ± pair (yellow/light blue)."""
    return [
        IsosurfaceLayer(source="response", field=response_field, part=part, mode="dual", levels=[level],
                        name=f"response.{response_field}"),
        IsosurfaceLayer(source="forcing", field=forcing_field or response_field, part=part, mode="dual",
                        levels=[forcing_level if forcing_level is not None else level],
                        colors=[list(YELLOW), list(LIGHT_BLUE)],
                        name=f"forcing.{forcing_field or response_field}"),
    ]
