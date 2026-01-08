"""
Common response models
"""
from typing import Any, Optional, Generic, TypeVar
from pydantic import BaseModel
import time

T = TypeVar('T')


class StandardResponse(BaseModel, Generic[T]):
    """Standard API response wrapper"""
    code: int = 200
    data: Optional[T] = None
    message: Optional[str] = None
    timestamp: int
    
    class Config:
        json_schema_extra = {
            "example": {
                "code": 200,
                "data": {},
                "timestamp": 1704672000
            }
        }
    
    @classmethod
    def success(cls, data: Any = None, message: str = None):
        """Create a success response"""
        return cls(
            code=200,
            data=data,
            message=message,
            timestamp=int(time.time())
        )
    
    @classmethod
    def error(cls, code: int = 400, message: str = "Error", data: Any = None):
        """Create an error response"""
        return cls(
            code=code,
            data=data,
            message=message,
            timestamp=int(time.time())
        )
