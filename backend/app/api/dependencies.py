from fastapi import Request

from app.core.engine import SearchEngine


def get_engine(request: Request) -> SearchEngine:
    """Retrieve the shared SearchEngine instance from FastAPI app state."""
    return request.app.state.engine
