"""
Utility functions
"""
from typing import TypeVar, Generic
from pydantic import BaseModel

T = TypeVar('T')


class APIResponse(BaseModel, Generic[T]):
    """Standard API response format"""
    success: bool
    data: T | None = None
    message: str | None = None
    error: str | None = None


def format_success(data: T, message: str | None = None) -> dict:
    """Format success response"""
    return {
        "success": True,
        "data": data,
        "message": message
    }


def format_error(error: str, message: str | None = None) -> dict:
    """Format error response"""
    return {
        "success": False,
        "error": error,
        "message": message
    }
