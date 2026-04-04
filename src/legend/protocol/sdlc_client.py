"""Lightweight clients for loading models from Legend SDLC and Depot APIs.

Uses only :mod:`urllib` (no extra dependencies).
"""

from __future__ import annotations

import json
import logging
import urllib.error
import urllib.request
from typing import TYPE_CHECKING, Any

from legend.protocol.serialization import (
    from_depot_entities,
    load_model_from_dict,
)

if TYPE_CHECKING:
    from legend.core.m3.graph import PureModel

logger = logging.getLogger(__name__)


class LegendSdlcClientError(Exception):
    """Raised when an SDLC or Depot API call fails."""

    pass


def _fetch_json(url: str, timeout: int = 30) -> Any:
    """Fetch JSON from a URL using urllib.

    Args:
        url: The URL to fetch.
        timeout: Request timeout in seconds.

    Returns:
        Parsed JSON data.

    Raises:
        LegendSdlcClientError: On network errors or invalid JSON.
    """
    try:
        req = urllib.request.Request(url)
        req.add_header("Accept", "application/json")
        with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310
            body = resp.read().decode("utf-8")
        return json.loads(body)
    except urllib.error.URLError as exc:
        raise LegendSdlcClientError(f"Failed to fetch {url}: {exc}") from exc
    except json.JSONDecodeError as exc:
        raise LegendSdlcClientError(f"Invalid JSON response from {url}: {exc}") from exc


class LegendSdlcClient:
    """Load models from the Legend SDLC API.

    Example::

        client = LegendSdlcClient("http://legend-sdlc:7070/api")
        model = client.load_model("PROD-12345")
    """

    def __init__(self, base_url: str, timeout: int = 30) -> None:
        # Strip trailing slash
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    def get_entities(
        self,
        project_id: str,
        workspace_id: str | None = None,
    ) -> list[dict[str, Any]]:
        """Fetch entities from the SDLC API.

        Args:
            project_id: The SDLC project identifier.
            workspace_id: Optional workspace. If omitted, fetches from HEAD.

        Returns:
            A list of raw entity dicts.

        Raises:
            LegendSdlcClientError: On network or parsing errors.
        """
        if workspace_id:
            url = f"{self.base_url}/projects/{project_id}/workspaces/{workspace_id}/entities"
        else:
            url = f"{self.base_url}/projects/{project_id}/entities"

        data = _fetch_json(url, timeout=self.timeout)
        if isinstance(data, list):
            return data
        # Some endpoints return {"_type": "data", "elements": [...]}
        if isinstance(data, dict):
            return data.get("elements", data.get("entities", []))
        return []

    def load_model(
        self,
        project_id: str,
        workspace_id: str | None = None,
    ) -> PureModel:
        """Fetch entities from SDLC and compile into a PureModel.

        Args:
            project_id: The SDLC project identifier.
            workspace_id: Optional workspace.

        Returns:
            A fully compiled PureModel.

        Raises:
            LegendSdlcClientError: On network or parsing errors.
        """
        entities = self.get_entities(project_id, workspace_id)
        # Build a PureModelContextData-like dict and load
        pmcd_dict: dict[str, Any] = {
            "_type": "data",
            "serializer": {},
            "elements": [],
        }
        for entity in entities:
            if isinstance(entity, dict):
                if "content" in entity:
                    pmcd_dict["elements"].append(entity["content"])
                elif "_type" in entity:
                    pmcd_dict["elements"].append(entity)
        return load_model_from_dict(pmcd_dict)


class LegendDepotClient:
    """Load models from the Legend Depot API.

    Example::

        client = LegendDepotClient("http://legend-depot:6200/api")
        model = client.load_model("org.example", "my-model", "1.0.0")
    """

    def __init__(self, base_url: str, timeout: int = 30) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    def get_entities(
        self,
        group_id: str,
        artifact_id: str,
        version: str,
    ) -> list[dict[str, Any]]:
        """Fetch entities from the Depot API.

        Args:
            group_id: Maven group ID (e.g. ``"org.example"``).
            artifact_id: Maven artifact ID (e.g. ``"my-model"``).
            version: Version string (e.g. ``"1.0.0"``).

        Returns:
            A list of raw entity dicts.

        Raises:
            LegendSdlcClientError: On network or parsing errors.
        """
        url = f"{self.base_url}/projects/{group_id}/{artifact_id}/versions/{version}/entities"
        data = _fetch_json(url, timeout=self.timeout)
        if isinstance(data, list):
            return data
        if isinstance(data, dict):
            return data.get("elements", data.get("entities", []))
        return []

    def load_model(
        self,
        group_id: str,
        artifact_id: str,
        version: str,
    ) -> PureModel:
        """Fetch entities from Depot and compile into a PureModel.

        Args:
            group_id: Maven group ID.
            artifact_id: Maven artifact ID.
            version: Version string.

        Returns:
            A fully compiled PureModel.

        Raises:
            LegendSdlcClientError: On network or parsing errors.
        """
        entities = self.get_entities(group_id, artifact_id, version)
        return from_depot_entities(entities)
