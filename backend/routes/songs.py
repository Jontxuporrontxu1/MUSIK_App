from fastapi import APIRouter, HTTPException, Depends, UploadFile, File, Form
from fastapi.responses import StreamingResponse
from typing import List, Optional
from motor.motor_asyncio import AsyncIOMotorDatabase
from models.song import Song, SongCreate, SongUpload, SongResponse
from services.filestack_service import filestack_service
from database import get_database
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
    audio_file_handle: str = Form(...),
    cover_file_handle: Optional[str] = Form(None),
    db: AsyncIOMotorDatabase = Depends(get_database),
    current_user: dict = Depends(get_current_user)
):
    """Upload a new song using Filestack handles"""
    
    try:
        # Validate that we have a valid audio file handle
        if not audio_file_handle:
            raise HTTPException(status_code=400, detail="Audio file handle is required")
        
        # Create audio URL from handle
        audio_url = f"https://cdn.filestackcontent.com/{audio_file_handle}"
        
        # Create cover URL if handle provided
        cover_url = None
        if cover_file_handle:
            cover_url = f"https://cdn.filestackcontent.com/{cover_file_handle}"
        
        # Get file metadata for duration (optional)
        duration = None
        try:
            metadata_response = filestack_service.get_file_info(audio_file_handle)
            if metadata_response and 'duration' in metadata_response:
                duration = int(metadata_response['duration'])
        except Exception as e:
            logger.warning(f"Could not get file metadata: {str(e)}")
        
        # Create song document
        song = Song(
            title=title,
            artist=artist,
            album=album,
            genre=genre,
            duration=duration,
            audio_url=audio_url,
            audio_file_handle=audio_file_handle,
            cover_url=cover_url,
            cover_file_handle=cover_file_handle,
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
        raise HTTPException(status_code=500, detail=f"Failed to upload song: {str(e)}")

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
    """Remove a song from library (preserves files on Filestack)"""
    
    song_doc = await db.songs.find_one({"id": song_id})
    if not song_doc:
        raise HTTPException(status_code=404, detail="Song not found")
    
    song = Song(**song_doc)
    
    # Check if user is the uploader
    if song.uploaded_by != current_user['id']:
        raise HTTPException(status_code=403, detail="Not authorized to delete this song")
    
    # NOTE: Files are preserved on Filestack for data retention and platform integrity
    # Only remove the song entry from the database
    await db.songs.delete_one({"id": song_id})
    
    logger.info(f"Song '{song.title}' by '{song.artist}' removed from database but preserved on Filestack (handles: {song.audio_file_handle}, {song.cover_file_handle})")
    
    return {"message": "Song removed from your library successfully"}

@router.delete("/{song_id}/permanent")
async def permanently_delete_song(
    song_id: str,
    admin_key: str,
    db: AsyncIOMotorDatabase = Depends(get_database)
):
    """ADMIN ONLY: Permanently delete song files from Filestack (requires admin key)"""
    
    # Simple admin key check - replace with proper admin authentication in production
    if admin_key != "admin-delete-key-2024":
        raise HTTPException(status_code=403, detail="Admin access required")
    
    song_doc = await db.songs.find_one({"id": song_id})
    if not song_doc:
        raise HTTPException(status_code=404, detail="Song not found")
    
    song = Song(**song_doc)
    
    # Delete files from Filestack (PERMANENT)
    if song.audio_file_handle:
        filestack_service.delete_file(song.audio_file_handle)
        logger.warning(f"PERMANENT DELETION: Audio file {song.audio_file_handle} deleted from Filestack")
    
    if song.cover_file_handle:
        filestack_service.delete_file(song.cover_file_handle)
        logger.warning(f"PERMANENT DELETION: Cover file {song.cover_file_handle} deleted from Filestack")
    
    # Delete from database
    await db.songs.delete_one({"id": song_id})
    
    return {"message": "Song permanently deleted from both database and Filestack"}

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