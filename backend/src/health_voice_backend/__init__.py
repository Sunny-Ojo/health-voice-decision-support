"""Health Worker Voice Decision Support backend package."""

import uvicorn


def main() -> None:
    """CLI entry point to run the local FastAPI dev server."""
    uvicorn.run(
        "health_voice_backend.main:app",
        host="127.0.0.1",
        port=8000,
        reload=True,
    )
