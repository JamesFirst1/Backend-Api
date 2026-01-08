"""
Upload API Routes
Handles file uploads (images, audio).
"""

import os
import uuid
import io
import aiofiles
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File, Request
from fastapi.responses import StreamingResponse
from pydub import AudioSegment
from pydub.utils import which

from app.core.config import settings
from app.core.security import get_current_active_user
from app.core.database import database
from app.models import UploadResponse, SpeechToTextResponse
from app.services import speech_service

# Set ffmpeg path for pydub
AudioSegment.converter = which("ffmpeg") or "ffmpeg"

router = APIRouter(prefix="/upload", tags=["Upload"])

# Ensure upload directory exists
UPLOAD_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)
os.makedirs(os.path.join(UPLOAD_DIR, "images"), exist_ok=True)
os.makedirs(os.path.join(UPLOAD_DIR, "audio"), exist_ok=True)

# Allowed file extensions
ALLOWED_IMAGE_EXTENSIONS = {"jpg", "jpeg", "png", "gif", "webp", "bmp"}
ALLOWED_AUDIO_EXTENSIONS = {"mp3", "wav", "m4a", "ogg", "webm", "flac", "mpeg", "mpga"}


def get_file_extension(filename: str) -> str:
    """Extract file extension from filename."""
    return filename.rsplit(".", 1)[-1].lower() if "." in filename else ""


def generate_unique_filename(original_filename: str) -> str:
    """Generate a unique filename with timestamp and UUID."""
    ext = get_file_extension(original_filename)
    unique_id = str(uuid.uuid4())[:8]
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    return f"{timestamp}_{unique_id}.{ext}"


@router.post("/image", response_model=UploadResponse)
async def upload_image(
    file: UploadFile = File(...),
    current_user: dict = Depends(get_current_active_user)
):
    """
    Upload an image file.
    
    Returns the URL of the uploaded image.
    Used for memory photos and avatar updates.
    """
    # Validate file extension
    ext = get_file_extension(file.filename)
    if ext not in ALLOWED_IMAGE_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid file type. Allowed: {', '.join(ALLOWED_IMAGE_EXTENSIONS)}"
        )
    
    # Validate file size (max 10MB)
    content = await file.read()
    if len(content) > 10 * 1024 * 1024:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File too large. Maximum size is 10MB"
        )
    
    # Generate unique filename
    unique_filename = generate_unique_filename(file.filename)
    file_path = os.path.join(UPLOAD_DIR, "images", unique_filename)
    
    # Save file
    async with aiofiles.open(file_path, "wb") as f:
        await f.write(content)
    
    # Generate URL (this would be your actual server URL in production)
    # For now, using a relative path that can be served by the API
    base_url = getattr(settings, 'base_url', 'http://localhost:8000')
    url = f"{base_url}/api/uploads/images/{unique_filename}"
    
    return UploadResponse(success=True, url=url)


@router.post("/audio", response_model=SpeechToTextResponse)
async def upload_audio_and_transcribe(
    request: Request,
    file: UploadFile = File(...),
    language: Optional[str] = None,
    current_user: dict = Depends(get_current_active_user)
):
    """
    Upload an audio file and transcribe it to text.
    
    Uses OpenAI Whisper API for speech-to-text conversion.
    Supports: mp3, wav, m4a, ogg, webm, flac, mpeg, mpga
    
    Returns the transcribed text and audio URL for storage.
    """
    # Validate file extension
    ext = get_file_extension(file.filename)
    if ext not in ALLOWED_AUDIO_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid audio format. Allowed: {', '.join(ALLOWED_AUDIO_EXTENSIONS)}"
        )
    
    # Validate file size (max 25MB - OpenAI Whisper limit)
    content = await file.read()
    if len(content) > 25 * 1024 * 1024:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Audio file too large. Maximum size is 25MB"
        )
    
    try:
        # Convert to MP3 if not already MP3 (for better browser compatibility)
        mp3_content = content
        if ext != "mp3":
            try:
                print(f"[Audio] Converting {ext} to MP3...")
                # Save temporarily for conversion
                temp_path = f"temp_{uuid.uuid4().hex[:8]}.{ext}"
                with open(temp_path, 'wb') as f:
                    f.write(content)
                
                # Convert using pydub
                audio = AudioSegment.from_file(temp_path, format=ext)
                print(f"[Audio] Audio loaded, duration: {len(audio)}ms")
                
                # Export to bytes
                mp3_buffer = io.BytesIO()
                audio.export(mp3_buffer, format="mp3", bitrate="128k")
                mp3_content = mp3_buffer.getvalue()
                
                # Cleanup temp file
                os.remove(temp_path)
                print(f"[Audio] Conversion successful! MP3 size: {len(mp3_content)} bytes")
            except Exception as convert_error:
                import traceback
                print(f"[Audio] Conversion failed: {convert_error}")
                print(f"[Audio] Traceback: {traceback.format_exc()}")
                mp3_content = content  # Use original
        
        # Store audio in MongoDB GridFS
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        unique_id = str(uuid.uuid4())[:8]
        filename = f"user_{timestamp}_{unique_id}.mp3"
        
        print(f"[Audio] Storing in GridFS: {filename}")
        file_id = await database.fs.upload_from_stream(
            filename,
            mp3_content,
            metadata={
                "content_type": "audio/mpeg",
                "user_id": str(current_user["_id"]),
                "created_at": datetime.utcnow()
            }
        )
        
        # Generate audio URL pointing to GridFS endpoint
        # Use request base URL to support ngrok/proxy
        base_url = str(request.base_url).rstrip('/')
        audio_url = f"{base_url}/api/v1/upload/audio/{file_id}"
        print(f"[Audio] Stored in GridFS with ID: {file_id}, URL: {audio_url}")
        
        # Transcribe audio using OpenAI Whisper
        result = await speech_service.transcribe_audio(
            audio_file=content,
            filename=file.filename,
            language=language
        )
        
        return SpeechToTextResponse(
            success=True,
            text=result["text"],
            language=result.get("language"),
            audioUrl=audio_url
        )
    
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to transcribe audio: {str(e)}"
        )


@router.get("/audio/{file_id}")
async def get_audio(file_id: str):
    """
    Serve an audio file from GridFS.
    
    Args:
        file_id: GridFS file ID
        
    Returns:
        Streaming audio response
    """
    try:
        from bson import ObjectId
        from bson.errors import InvalidId
        
        # Validate ObjectId
        try:
            obj_id = ObjectId(file_id)
        except InvalidId:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid file ID format"
            )
        
        # Download from GridFS
        grid_out = await database.fs.open_download_stream(obj_id)
        content = await grid_out.read()
        
        # Get metadata
        metadata = grid_out.metadata or {}
        content_type = metadata.get("content_type", "audio/mpeg")
        
        print(f"[Audio] Serving file: {grid_out.filename}, size: {len(content)} bytes, type: {content_type}")
        
        # Return response with proper headers
        return StreamingResponse(
            io.BytesIO(content),
            media_type=content_type,
            headers={
                "Content-Length": str(len(content)),
                "Content-Disposition": f"inline; filename={grid_out.filename}",
                "Accept-Ranges": "bytes",
                "Cache-Control": "public, max-age=31536000"
            }
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Audio file not found: {str(e)}"
        )


@router.get("/images/{filename}")
async def get_image(filename: str):
    """
    Serve an uploaded image.
    """
    file_path = os.path.join(UPLOAD_DIR, "images", filename)
    
    if not os.path.exists(file_path):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Image not found"
        )
    
    return FileResponse(file_path)
