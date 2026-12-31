"""Vercel Python ASGI entrypoint for citabilitygraph FastAPI backend."""

from citabilitygraph.server import app

__all__ = ["app"]
