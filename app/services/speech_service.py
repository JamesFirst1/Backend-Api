"""
Speech Service
Handles speech-to-text conversion using OpenAI Whisper API.
"""

import io
import tempfile
import os
from typing import Optional, BinaryIO, Union
from datetime import datetime

from openai import AsyncOpenAI
from fastapi import UploadFile

from app.core.config import settings


class SpeechService:
    """Service for speech-to-text conversion using OpenAI Whisper."""
    
    def __init__(self):
        self._client: Optional[AsyncOpenAI] = None
        
        # Supported audio formats
        self.supported_formats = [
            "flac", "m4a", "mp3", "mp4", "mpeg", 
            "mpga", "oga", "ogg", "wav", "webm"
        ]
    
    @property
    def client(self) -> AsyncOpenAI:
        """Get or create OpenAI client instance."""
        if self._client is None:
            self._client = AsyncOpenAI(api_key=settings.openai_api_key)
        return self._client
    
    def _validate_audio_format(self, filename: str) -> bool:
        """
        Validate that the audio file has a supported format.
        
        Args:
            filename: Name of the audio file
            
        Returns:
            True if format is supported
        """
        if not filename:
            return False
        ext = filename.rsplit(".", 1)[-1].lower()
        return ext in self.supported_formats
    
    async def transcribe_audio(
        self,
        audio_file: Union[UploadFile, BinaryIO, bytes],
        filename: str = "audio.wav",
        language: str = None,
        prompt: str = None
    ) -> dict:
        """
        Transcribe audio to text using OpenAI Whisper.
        
        Args:
            audio_file: Audio file (UploadFile, file-like object, or bytes)
            filename: Name of the audio file (for format detection)
            language: Optional language code (e.g., 'en', 'zh')
            prompt: Optional prompt to guide transcription
            
        Returns:
            Dictionary containing transcribed text and metadata
        """
        # Read audio content
        if isinstance(audio_file, UploadFile):
            audio_content = await audio_file.read()
            filename = audio_file.filename or filename
        elif isinstance(audio_file, bytes):
            audio_content = audio_file
        else:
            audio_content = audio_file.read()
        
        # Validate format
        if not self._validate_audio_format(filename):
            raise ValueError(
                f"Unsupported audio format. Supported formats: {', '.join(self.supported_formats)}"
            )
        
        # Create temporary file for OpenAI API
        ext = filename.rsplit(".", 1)[-1].lower()
        with tempfile.NamedTemporaryFile(suffix=f".{ext}", delete=False) as tmp_file:
            tmp_file.write(audio_content)
            tmp_path = tmp_file.name
        
        try:
            # Open file for API call
            with open(tmp_path, "rb") as audio:
                # Prepare API parameters
                params = {
                    "file": audio,
                    "model": "whisper-1",
                    "response_format": "json"
                }
                
                if language:
                    params["language"] = language
                
                if prompt:
                    params["prompt"] = prompt
                
                # Call OpenAI Whisper API
                response = await self.client.audio.transcriptions.create(**params)
                
                return {
                    "text": response.text,
                    "language": language,
                    "model": "whisper-1",
                    "transcribed_at": datetime.utcnow().isoformat()
                }
        
        finally:
            # Clean up temporary file
            if os.path.exists(tmp_path):
                os.unlink(tmp_path)
    
    async def transcribe_audio_with_timestamps(
        self,
        audio_file: Union[UploadFile, BinaryIO, bytes],
        filename: str = "audio.wav",
        language: str = None,
        granularity: str = "segment"
    ) -> dict:
        """
        Transcribe audio with timestamps.
        
        Args:
            audio_file: Audio file
            filename: Name of the audio file
            language: Optional language code
            granularity: Timestamp granularity ('word' or 'segment')
            
        Returns:
            Dictionary with transcription and timestamps
        """
        # Read audio content
        if isinstance(audio_file, UploadFile):
            audio_content = await audio_file.read()
            filename = audio_file.filename or filename
        elif isinstance(audio_file, bytes):
            audio_content = audio_file
        else:
            audio_content = audio_file.read()
        
        # Validate format
        if not self._validate_audio_format(filename):
            raise ValueError(
                f"Unsupported audio format. Supported formats: {', '.join(self.supported_formats)}"
            )
        
        # Create temporary file
        ext = filename.rsplit(".", 1)[-1].lower()
        with tempfile.NamedTemporaryFile(suffix=f".{ext}", delete=False) as tmp_file:
            tmp_file.write(audio_content)
            tmp_path = tmp_file.name
        
        try:
            with open(tmp_path, "rb") as audio:
                params = {
                    "file": audio,
                    "model": "whisper-1",
                    "response_format": "verbose_json",
                    "timestamp_granularities": [granularity]
                }
                
                if language:
                    params["language"] = language
                
                response = await self.client.audio.transcriptions.create(**params)
                
                result = {
                    "text": response.text,
                    "language": response.language if hasattr(response, 'language') else language,
                    "duration": response.duration if hasattr(response, 'duration') else None,
                    "model": "whisper-1",
                    "transcribed_at": datetime.utcnow().isoformat()
                }
                
                # Add segments or words based on granularity
                if granularity == "word" and hasattr(response, 'words'):
                    result["words"] = [
                        {
                            "word": w.word,
                            "start": w.start,
                            "end": w.end
                        }
                        for w in response.words
                    ]
                elif hasattr(response, 'segments'):
                    result["segments"] = [
                        {
                            "id": s.id,
                            "text": s.text,
                            "start": s.start,
                            "end": s.end
                        }
                        for s in response.segments
                    ]
                
                return result
        
        finally:
            if os.path.exists(tmp_path):
                os.unlink(tmp_path)


# Global speech service instance
speech_service = SpeechService()


async def get_speech_service() -> SpeechService:
    """Dependency to get speech service instance."""
    return speech_service
