from fastapi import APIRouter, HTTPException, Depends, UploadFile, File, Form
from fastapi.responses import StreamingResponse
from typing import List, Optional
from motor.motor_asyncio import AsyncIOMotorDatabase
from ..models.song import Song, SongCreate, SongUpload, SongResponse
from ..services.filestack_service import filestack_service
from ..database import get_database
import logging
import io

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/songs", tags=["songs"])

# Mock current user - replace with actual auth
async def get_current_user():
    return {"id": "user-1", "name": "Test User"}

@router.post("/upload", response_model=SongResponse)
async def upload_song(
    title: str = Form(...),
    artist: str = Form(...),
    album: Optional[str] = Form(None),
    genre: Optional[str] = Form(None),
    audio_file: UploadFile = File(...),
    cover_file: Optional[UploadFile] = File(None),
    db: AsyncIOMotorDatabase = Depends(get_database),
    current_user: dict = Depends(get_current_user)
):
    """Upload a new song with audio file and optional cover art"""
    
    # Validate audio file
    allowed_audio_types = [
        'audio/mpeg',      # MP3
        'audio/mp3',       # MP3 alternative
        'audio/wav',       # WAV
        'audio/ogg',       # OGG
        'audio/m4a',       # M4A
        'audio/aac',       # AAC
        'audio/flac',      # FLAC
        'audio/webm'       # WebM audio
    ]
    
    # Also check file extension as backup
    allowed_extensions = ['.mp3', '.wav', '.ogg', '.m4a', '.aac', '.flac']
    file_extension = audio_file.filename.lower().split('.')[-1] if audio_file.filename else ""
    
    if not (audio_file.content_type in allowed_audio_types or f".{file_extension}" in allowed_extensions):
        raise HTTPException(
            status_code=400, 
            detail=f"Invalid audio file type. Supported formats: MP3, WAV, OGG, M4A, AAC, FLAC. Got: {audio_file.content_type}"
        )
    
    try:
        # Upload audio file to Filestack
        audio_content = await audio_file.read()
        audio_upload_result = filestack_service.upload_file(
            audio_content, 
            audio_file.filename, 
            audio_file.content_type
        )
        
        if not audio_upload_result:
            raise HTTPException(status_code=500, detail="Failed to upload audio file")
        
        # Upload cover file if provided
        cover_upload_result = None
        if cover_file and cover_file.content_type.startswith('image/'):
            cover_content = await cover_file.read()
            cover_upload_result = filestack_service.upload_file(
                cover_content,
                cover_file.filename,
                cover_file.content_type
            )
        
        # Create song document
        song = Song(
            title=title,
            artist=artist,
            album=album,
            genre=genre,
            audio_url=audio_upload_result['url'],
            audio_file_handle=audio_upload_result['handle'],
            cover_url=cover_upload_result['url'] if cover_upload_result else None,
            cover_file_handle=cover_upload_result['handle'] if cover_upload_result else None,
            uploaded_by=current_user['id']
        )
        
        # Save to database
        result = await db.songs.insert_one(song.dict())
        
        # Return response
        return SongResponse(
            id=song.id,
            title=song.title,
            artist=song.artist,
            album=song.album,
            genre=song.genre,
            duration=song.duration,
            audio_url=song.audio_url,
            cover_url=song.cover_url,
            liked=current_user['id'] in song.liked_by,
            created_at=song.created_at
        )
        
    except Exception as e:
        logger.error(f"Error uploading song: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to upload song")

@router.get("/", response_model=List[SongResponse])
async def get_songs(
    skip: int = 0,
    limit: int = 50,
    search: Optional[str] = None,
    db: AsyncIOMotorDatabase = Depends(get_database),
    current_user: dict = Depends(get_current_user)
):
    """Get all songs with optional search"""
    
    query = {}
    if search:
        query = {
            "$or": [
                {"title": {"$regex": search, "$options": "i"}},
                {"artist": {"$regex": search, "$options": "i"}},
                {"album": {"$regex": search, "$options": "i"}}
            ]
        }
    
    cursor = db.songs.find(query).skip(skip).limit(limit)
    songs = await cursor.to_list(length=limit)
    
    # Convert to response format
    response_songs = []
    for song_doc in songs:
        song = Song(**song_doc)
        response_songs.append(SongResponse(
            id=song.id,
            title=song.title,
            artist=song.artist,
            album=song.album,
            genre=song.genre,
            duration=song.duration,
            audio_url=song.audio_url,
            cover_url=song.cover_url,
            liked=current_user['id'] in song.liked_by,
            created_at=song.created_at
        ))
    
    return response_songs

@router.get("/{song_id}", response_model=SongResponse)
async def get_song(
    song_id: str,
    db: AsyncIOMotorDatabase = Depends(get_database),
    current_user: dict = Depends(get_current_user)
):
    """Get a specific song by ID"""
    
    song_doc = await db.songs.find_one({"id": song_id})
    if not song_doc:
        raise HTTPException(status_code=404, detail="Song not found")
    
    song = Song(**song_doc)
    return SongResponse(
        id=song.id,
        title=song.title,
        artist=song.artist,
        album=song.album,
        genre=song.genre,
        duration=song.duration,
        audio_url=song.audio_url,
        cover_url=song.cover_url,
        liked=current_user['id'] in song.liked_by,
        created_at=song.created_at
    )

@router.post("/{song_id}/like")
async def like_song(
    song_id: str,
    db: AsyncIOMotorDatabase = Depends(get_database),
    current_user: dict = Depends(get_current_user)
):
    """Like or unlike a song"""
    
    song_doc = await db.songs.find_one({"id": song_id})
    if not song_doc:
        raise HTTPException(status_code=404, detail="Song not found")
    
    song = Song(**song_doc)
    user_id = current_user['id']
    
    if user_id in song.liked_by:
        # Unlike the song
        song.liked_by.remove(user_id)
        liked = False
    else:
        # Like the song
        song.liked_by.append(user_id)
        liked = True
    
    # Update in database
    await db.songs.update_one(
        {"id": song_id},
        {"$set": {"liked_by": song.liked_by}}
    )
    
    return {"liked": liked}

@router.delete("/{song_id}")
async def delete_song(
    song_id: str,
    db: AsyncIOMotorDatabase = Depends(get_database),
    current_user: dict = Depends(get_current_user)
):
    """Delete a song (only by uploader)"""
    
    song_doc = await db.songs.find_one({"id": song_id})
    if not song_doc:
        raise HTTPException(status_code=404, detail="Song not found")
    
    song = Song(**song_doc)
    
    # Check if user is the uploader
    if song.uploaded_by != current_user['id']:
        raise HTTPException(status_code=403, detail="Not authorized to delete this song")
    
    # Delete files from Filestack
    if song.audio_file_handle:
        filestack_service.delete_file(song.audio_file_handle)
    
    if song.cover_file_handle:
        filestack_service.delete_file(song.cover_file_handle)
    
    # Delete from database
    await db.songs.delete_one({"id": song_id})
    
    return {"message": "Song deleted successfully"}

@router.get("/liked", response_model=List[SongResponse])
async def get_liked_songs(
    db: AsyncIOMotorDatabase = Depends(get_database),
    current_user: dict = Depends(get_current_user)
):
    """Get all songs liked by the current user"""
    
    cursor = db.songs.find({"liked_by": current_user['id']})
    songs = await cursor.to_list(length=None)
    
    response_songs = []
    for song_doc in songs:
        song = Song(**song_doc)
        response_songs.append(SongResponse(
            id=song.id,
            title=song.title,
            artist=song.artist,
            album=song.album,
            genre=song.genre,
            duration=song.duration,
            audio_url=song.audio_url,
            cover_url=song.cover_url,
            liked=True,
            created_at=song.created_at
        ))
    
    return response_songs