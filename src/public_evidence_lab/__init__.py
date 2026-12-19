"""Original educational evidence lab. No network activity at import."""

import os

# Override inherited tracing settings: public fixture requests never enable hosted telemetry.
os.environ["LANGSMITH_TRACING"] = "false"
os.environ["LANGCHAIN_TRACING_V2"] = "false"
os.environ["OTEL_SDK_DISABLED"] = "true"

__version__ = "0.1.0"
