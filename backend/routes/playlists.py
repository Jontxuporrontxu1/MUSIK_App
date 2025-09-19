from fastapi import APIRouter, HTTPException, Depends, UploadFile, File
from typing import List, Optional
from motor.motor_asyncio import AsyncIOMotorDatabase
from models.playlist import Playlist, PlaylistCreate, PlaylistUpdate, PlaylistResponse, PlaylistWithSongs
from models.song import Song, SongResponse
from services.filestack_service import filestack_service
from database import get_database
import logging

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/playlists", tags=["playlists"])

# Mock current user - replace with actual auth
async def get_current_user():
    return {"id": "user-1", "name": "Test User"}

@router.post("/", response_model=PlaylistResponse)
async def create_playlist(
    playlist_data: PlaylistCreate,
    db: AsyncIOMotorDatabase = Depends(get_database),
    current_user: dict = Depends(get_current_user)
):
    """Create a new playlist"""
    
    playlist = Playlist(
        name=playlist_data.name,
        description=playlist_data.description,
        is_public=playlist_data.is_public,
        owner=current_user['id']
    )
    
    # Save to database
    result = await db.playlists.insert_one(playlist.dict())
    
    return PlaylistResponse(
        id=playlist.id,
        name=playlist.name,
        description=playlist.description,
        cover_url=playlist.cover_url,
        owner=playlist.owner,
        songs_count=len(playlist.songs),
        is_public=playlist.is_public,
        created_at=playlist.created_at
    )

@router.get("/", response_model=List[PlaylistResponse])
async def get_playlists(
    skip: int = 0,
    limit: int = 50,
    db: AsyncIOMotorDatabase = Depends(get_database),
    current_user: dict = Depends(get_current_user)
):
    """Get user's playlists"""
    
    cursor = db.playlists.find({"owner": current_user['id']}).skip(skip).limit(limit)
    playlists = await cursor.to_list(length=limit)
    
    response_playlists = []
    for playlist_doc in playlists:
        playlist = Playlist(**playlist_doc)
        response_playlists.append(PlaylistResponse(
            id=playlist.id,
            name=playlist.name,
            description=playlist.description,
            cover_url=playlist.cover_url,
            owner=playlist.owner,
            songs_count=len(playlist.songs),
            is_public=playlist.is_public,
            created_at=playlist.created_at
        ))
    
    return response_playlists

@router.get("/{playlist_id}", response_model=PlaylistWithSongs)
async def get_playlist(
    playlist_id: str,
    db: AsyncIOMotorDatabase = Depends(get_database),
    current_user: dict = Depends(get_current_user)
):
    """Get a specific playlist with songs"""
    
    playlist_doc = await db.playlists.find_one({"id": playlist_id})
    if not playlist_doc:
        raise HTTPException(status_code=404, detail="Playlist not found")
    
    playlist = Playlist(**playlist_doc)
    
    # Check access permissions
    if not playlist.is_public and playlist.owner != current_user['id']:
        raise HTTPException(status_code=403, detail="Access denied")
    
    # Get songs in playlist
    songs = []
    if playlist.songs:
        cursor = db.songs.find({"id": {"$in": playlist.songs}})
        song_docs = await cursor.to_list(length=None)
        
        # Maintain order of songs in playlist
        song_dict = {song_doc['id']: song_doc for song_doc in song_docs}
        for song_id in playlist.songs:
            if song_id in song_dict:
                song = Song(**song_dict[song_id])
                songs.append({
                    "id": song.id,
                    "title": song.title,
                    "artist": song.artist,
                    "album": song.album,
                    "genre": song.genre,
                    "duration": song.duration,
                    "audio_url": song.audio_url,
                    "cover_url": song.cover_url,
                    "liked": current_user['id'] in song.liked_by,
                    "created_at": song.created_at
                })
    
    return PlaylistWithSongs(
        id=playlist.id,
        name=playlist.name,
        description=playlist.description,
        cover_url=playlist.cover_url,
        owner=playlist.owner,
        songs=songs,
        is_public=playlist.is_public,
        created_at=playlist.created_at
    )

@router.put("/{playlist_id}", response_model=PlaylistResponse)
async def update_playlist(
    playlist_id: str,
    playlist_data: PlaylistUpdate,
    db: AsyncIOMotorDatabase = Depends(get_database),
    current_user: dict = Depends(get_current_user)
):
    """Update a playlist"""
    
    playlist_doc = await db.playlists.find_one({"id": playlist_id})
    if not playlist_doc:
        raise HTTPException(status_code=404, detail="Playlist not found")
    
    playlist = Playlist(**playlist_doc)
    
    # Check ownership
    if playlist.owner != current_user['id']:
        raise HTTPException(status_code=403, detail="Not authorized to update this playlist")
    
    # Update fields
    update_data = {}
    if playlist_data.name is not None:
        update_data["name"] = playlist_data.name
    if playlist_data.description is not None:
        update_data["description"] = playlist_data.description
    if playlist_data.is_public is not None:
        update_data["is_public"] = playlist_data.is_public
    
    # Handle cover art update
    if playlist_data.cover_file_handle:
        # Delete old cover if exists
        if playlist.cover_file_handle:
            filestack_service.delete_file(playlist.cover_file_handle)
        
        # Get new cover URL
        file_info = filestack_service.get_file_info(playlist_data.cover_file_handle)
        if file_info:
            update_data["cover_url"] = f"https://cdn.filestackcontent.com/{playlist_data.cover_file_handle}"
            update_data["cover_file_handle"] = playlist_data.cover_file_handle
    
    if update_data:
        await db.playlists.update_one(
            {"id": playlist_id},
            {"$set": update_data}
        )
        
        # Refresh playlist data
        playlist_doc = await db.playlists.find_one({"id": playlist_id})
        playlist = Playlist(**playlist_doc)
    
    return PlaylistResponse(
        id=playlist.id,
        name=playlist.name,
        description=playlist.description,
        cover_url=playlist.cover_url,
        owner=playlist.owner,
        songs_count=len(playlist.songs),
        is_public=playlist.is_public,
        created_at=playlist.created_at
    )

@router.post("/{playlist_id}/songs/{song_id}")
async def add_song_to_playlist(
    playlist_id: str,
    song_id: str,
    db: AsyncIOMotorDatabase = Depends(get_database),
    current_user: dict = Depends(get_current_user)
):
    """Add a song to a playlist"""
    
    # Check if playlist exists and user owns it
    playlist_doc = await db.playlists.find_one({"id": playlist_id})
    if not playlist_doc:
        raise HTTPException(status_code=404, detail="Playlist not found")
    
    playlist = Playlist(**playlist_doc)
    if playlist.owner != current_user['id']:
        raise HTTPException(status_code=403, detail="Not authorized to modify this playlist")
    
    # Check if song exists
    song_doc = await db.songs.find_one({"id": song_id})
    if not song_doc:
        raise HTTPException(status_code=404, detail="Song not found")
    
    # Add song to playlist if not already there
    if song_id not in playlist.songs:
        await db.playlists.update_one(
            {"id": playlist_id},
            {"$push": {"songs": song_id}}
        )
    
    return {"message": "Song added to playlist"}

@router.delete("/{playlist_id}/songs/{song_id}")
async def remove_song_from_playlist(
    playlist_id: str,
    song_id: str,
    db: AsyncIOMotorDatabase = Depends(get_database),
    current_user: dict = Depends(get_current_user)
):
    """Remove a song from a playlist"""
    
    # Check if playlist exists and user owns it
    playlist_doc = await db.playlists.find_one({"id": playlist_id})
    if not playlist_doc:
        raise HTTPException(status_code=404, detail="Playlist not found")
    
    playlist = Playlist(**playlist_doc)
    if playlist.owner != current_user['id']:
        raise HTTPException(status_code=403, detail="Not authorized to modify this playlist")
    
    # Remove song from playlist
    await db.playlists.update_one(
        {"id": playlist_id},
        {"$pull": {"songs": song_id}}
    )
    
    return {"message": "Song removed from playlist"}

@router.delete("/{playlist_id}")
async def delete_playlist(
    playlist_id: str,
    db: AsyncIOMotorDatabase = Depends(get_database),
    current_user: dict = Depends(get_current_user)
):
    """Delete a playlist"""
    
    playlist_doc = await db.playlists.find_one({"id": playlist_id})
    if not playlist_doc:
        raise HTTPException(status_code=404, detail="Playlist not found")
    
    playlist = Playlist(**playlist_doc)
    
    # Check ownership
    if playlist.owner != current_user['id']:
        raise HTTPException(status_code=403, detail="Not authorized to delete this playlist")
    
    # Delete cover art from Filestack if exists
    if playlist.cover_file_handle:
        filestack_service.delete_file(playlist.cover_file_handle)
    
    # Delete from database
    await db.playlists.delete_one({"id": playlist_id})
    
    return {"message": "Playlist deleted successfully"}

@router.post("/{playlist_id}/cover")
async def upload_playlist_cover(
    playlist_id: str,
    cover_file: UploadFile = File(...),
    db: AsyncIOMotorDatabase = Depends(get_database),
    current_user: dict = Depends(get_current_user)
):
    """Upload cover art for a playlist"""
    
    # Validate image file
    if not cover_file.content_type.startswith('image/'):
        raise HTTPException(status_code=400, detail="Invalid image file type")
    
    # Check if playlist exists and user owns it
    playlist_doc = await db.playlists.find_one({"id": playlist_id})
    if not playlist_doc:
        raise HTTPException(status_code=404, detail="Playlist not found")
    
    playlist = Playlist(**playlist_doc)
    if playlist.owner != current_user['id']:
        raise HTTPException(status_code=403, detail="Not authorized to modify this playlist")
    
    try:
        # Upload cover to Filestack
        cover_content = await cover_file.read()
        cover_upload_result = filestack_service.upload_file(
            cover_content,
            cover_file.filename,
            cover_file.content_type
        )
        
        if not cover_upload_result:
            raise HTTPException(status_code=500, detail="Failed to upload cover image")
        
        # Delete old cover if exists
        if playlist.cover_file_handle:
            filestack_service.delete_file(playlist.cover_file_handle)
        
        # Update playlist with new cover
        await db.playlists.update_one(
            {"id": playlist_id},
            {"$set": {
                "cover_url": cover_upload_result['url'],
                "cover_file_handle": cover_upload_result['handle']
            }}
        )
        
        return {
            "message": "Cover uploaded successfully",
            "cover_url": cover_upload_result['url']
        }
        
    except Exception as e:
        logger.error(f"Error uploading playlist cover: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to upload cover")