from datetime import datetime, timezone

from langchain.tools import tool


@tool
def get_current_timestamp() -> str:
    """
    name: get_current_timestamp
    Returns the current timestamp in the format YYYYMMDDHHmmss.
    """
    return datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
