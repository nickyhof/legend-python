"""Protocol serialization — JSON serde for PureModelContextData."""

from legend.protocol.model import PureModelContextData
from legend.protocol.serialization import (
    compile_protocol,
    from_depot_entities,
    from_json,
    from_protocol,
    from_sdlc_json,
    load_model_from_dict,
    load_model_from_file,
    load_model_from_url,
    merge_models,
    to_json,
    to_protocol,
)

__all__ = [
    "PureModelContextData",
    "compile_protocol",
    "from_depot_entities",
    "from_json",
    "from_protocol",
    "from_sdlc_json",
    "load_model_from_dict",
    "load_model_from_file",
    "load_model_from_url",
    "merge_models",
    "to_json",
    "to_protocol",
]
