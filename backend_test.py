#!/usr/bin/env python3
"""
Backend API Tests for Musik App - MP3 Upload and Song Deletion Functionality
Tests the POST /api/songs/upload, GET /api/songs, and DELETE /api/songs endpoints
"""

import requests
import json
import time
from typing import Dict, Any, Optional

# Configuration
BACKEND_URL = "http://localhost:8001/api"
UPLOAD_ENDPOINT = f"{BACKEND_URL}/songs/upload"
SONGS_ENDPOINT = f"{BACKEND_URL}/songs"
ADMIN_DELETE_KEY = "admin-delete-key-2024"

# Test data
TEST_AUDIO_HANDLE = "test-audio-handle-123"
TEST_COVER_HANDLE = "test-cover-handle-456"

class BackendTester:
    def __init__(self):
        self.test_results = []
        self.uploaded_song_ids = []
        
    def log_test(self, test_name: str, passed: bool, details: str = ""):
        """Log test result"""
        status = "✅ PASS" if passed else "❌ FAIL"
        result = {
            "test": test_name,
            "status": status,
            "passed": passed,
            "details": details
        }
        self.test_results.append(result)
        print(f"{status}: {test_name}")
        if details:
            print(f"   Details: {details}")
        print()
    
    def test_upload_valid_complete(self):
        """Test 1: Upload with valid audio_file_handle and all metadata"""
        test_name = "Upload with complete valid data"
        
        try:
            form_data = {
                "title": "Test Song Complete",
                "artist": "Test Artist",
                "album": "Test Album",
                "genre": "Rock",
                "audio_file_handle": TEST_AUDIO_HANDLE,
                "cover_file_handle": TEST_COVER_HANDLE
            }
            
            response = requests.post(UPLOAD_ENDPOINT, data=form_data)
            
            if response.status_code == 200:
                data = response.json()
                
                # Validate response structure
                required_fields = ["id", "title", "artist", "album", "genre", "audio_url", "cover_url", "liked", "created_at"]
                missing_fields = [field for field in required_fields if field not in data]
                
                if missing_fields:
                    self.log_test(test_name, False, f"Missing fields in response: {missing_fields}")
                    return
                
                # Validate field values
                if (data["title"] == "Test Song Complete" and 
                    data["artist"] == "Test Artist" and
                    data["album"] == "Test Album" and
                    data["genre"] == "Rock" and
                    data["audio_url"] == f"https://cdn.filestackcontent.com/{TEST_AUDIO_HANDLE}" and
                    data["cover_url"] == f"https://cdn.filestackcontent.com/{TEST_COVER_HANDLE}"):
                    
                    self.uploaded_song_ids.append(data["id"])
                    self.log_test(test_name, True, f"Song uploaded successfully with ID: {data['id']}")
                else:
                    self.log_test(test_name, False, f"Response data validation failed: {data}")
            else:
                self.log_test(test_name, False, f"HTTP {response.status_code}: {response.text}")
                
        except Exception as e:
            self.log_test(test_name, False, f"Exception: {str(e)}")
    
    def test_upload_missing_title(self):
        """Test 2: Upload with missing required title field"""
        test_name = "Upload with missing title (should fail)"
        
        try:
            form_data = {
                "artist": "Test Artist",
                "audio_file_handle": TEST_AUDIO_HANDLE
            }
            
            response = requests.post(UPLOAD_ENDPOINT, data=form_data)
            
            if response.status_code == 422:  # FastAPI validation error
                self.log_test(test_name, True, "Correctly rejected missing title field")
            else:
                self.log_test(test_name, False, f"Expected 422 validation error, got {response.status_code}: {response.text}")
                
        except Exception as e:
            self.log_test(test_name, False, f"Exception: {str(e)}")
    
    def test_upload_missing_artist(self):
        """Test 3: Upload with missing required artist field"""
        test_name = "Upload with missing artist (should fail)"
        
        try:
            form_data = {
                "title": "Test Song",
                "audio_file_handle": TEST_AUDIO_HANDLE
            }
            
            response = requests.post(UPLOAD_ENDPOINT, data=form_data)
            
            if response.status_code == 422:  # FastAPI validation error
                self.log_test(test_name, True, "Correctly rejected missing artist field")
            else:
                self.log_test(test_name, False, f"Expected 422 validation error, got {response.status_code}: {response.text}")
                
        except Exception as e:
            self.log_test(test_name, False, f"Exception: {str(e)}")
    
    def test_upload_missing_audio_handle(self):
        """Test 4: Upload with missing required audio_file_handle"""
        test_name = "Upload with missing audio_file_handle (should fail)"
        
        try:
            form_data = {
                "title": "Test Song",
                "artist": "Test Artist"
            }
            
            response = requests.post(UPLOAD_ENDPOINT, data=form_data)
            
            if response.status_code == 422:  # FastAPI validation error
                self.log_test(test_name, True, "Correctly rejected missing audio_file_handle")
            else:
                self.log_test(test_name, False, f"Expected 422 validation error, got {response.status_code}: {response.text}")
                
        except Exception as e:
            self.log_test(test_name, False, f"Exception: {str(e)}")
    
    def test_upload_empty_audio_handle(self):
        """Test 5: Upload with empty audio_file_handle"""
        test_name = "Upload with empty audio_file_handle (should fail)"
        
        try:
            form_data = {
                "title": "Test Song",
                "artist": "Test Artist",
                "audio_file_handle": ""
            }
            
            response = requests.post(UPLOAD_ENDPOINT, data=form_data)
            
            if response.status_code == 422:  # FastAPI validation error for empty string
                self.log_test(test_name, True, "Correctly rejected empty audio_file_handle")
            else:
                self.log_test(test_name, False, f"Expected 422 validation error, got {response.status_code}: {response.text}")
                
        except Exception as e:
            self.log_test(test_name, False, f"Exception: {str(e)}")
    
    def test_upload_without_cover(self):
        """Test 6: Upload with valid audio_file_handle but no cover"""
        test_name = "Upload without cover image"
        
        try:
            form_data = {
                "title": "Test Song No Cover",
                "artist": "Test Artist",
                "album": "Test Album",
                "genre": "Pop",
                "audio_file_handle": TEST_AUDIO_HANDLE
            }
            
            response = requests.post(UPLOAD_ENDPOINT, data=form_data)
            
            if response.status_code == 200:
                data = response.json()
                
                if (data["title"] == "Test Song No Cover" and 
                    data["artist"] == "Test Artist" and
                    data["cover_url"] is None):
                    
                    self.uploaded_song_ids.append(data["id"])
                    self.log_test(test_name, True, f"Song uploaded successfully without cover, ID: {data['id']}")
                else:
                    self.log_test(test_name, False, f"Response validation failed: {data}")
            else:
                self.log_test(test_name, False, f"HTTP {response.status_code}: {response.text}")
                
        except Exception as e:
            self.log_test(test_name, False, f"Exception: {str(e)}")
    
    def test_get_songs_endpoint(self):
        """Test 7: GET /api/songs endpoint to verify uploaded songs"""
        test_name = "GET /api/songs endpoint"
        
        try:
            response = requests.get(SONGS_ENDPOINT)
            
            if response.status_code == 200:
                data = response.json()
                
                if isinstance(data, list):
                    # Check if our uploaded songs are in the list
                    found_songs = 0
                    for song in data:
                        if song.get("id") in self.uploaded_song_ids:
                            found_songs += 1
                    
                    if found_songs > 0:
                        self.log_test(test_name, True, f"Found {found_songs} uploaded songs in GET response. Total songs: {len(data)}")
                    else:
                        self.log_test(test_name, False, f"None of the uploaded songs found in GET response. Total songs: {len(data)}")
                else:
                    self.log_test(test_name, False, f"Expected list response, got: {type(data)}")
            else:
                self.log_test(test_name, False, f"HTTP {response.status_code}: {response.text}")
                
        except Exception as e:
            self.log_test(test_name, False, f"Exception: {str(e)}")
    
    def test_delete_song_regular(self, song_id: str):
        """Test regular delete - should only remove from database, preserve files"""
        test_name = "Regular delete (preserve files)"
        
        try:
            delete_url = f"{SONGS_ENDPOINT}/{song_id}"
            response = requests.delete(delete_url)
            
            if response.status_code == 200:
                data = response.json()
                expected_message = "Song removed from your library successfully"
                
                if data.get("message") == expected_message:
                    self.log_test(test_name, True, f"Song deleted successfully with correct message: {data['message']}")
                    return True
                else:
                    self.log_test(test_name, False, f"Unexpected response message: {data.get('message')}")
                    return False
            else:
                self.log_test(test_name, False, f"HTTP {response.status_code}: {response.text}")
                return False
                
        except Exception as e:
            self.log_test(test_name, False, f"Exception: {str(e)}")
            return False
    
    def test_delete_song_permanent_wrong_key(self, song_id: str):
        """Test permanent delete with wrong admin key - should fail"""
        test_name = "Permanent delete with wrong admin key (should fail)"
        
        try:
            delete_url = f"{SONGS_ENDPOINT}/{song_id}/permanent"
            params = {"admin_key": "wrong-key"}
            response = requests.delete(delete_url, params=params)
            
            if response.status_code == 403:
                self.log_test(test_name, True, "Correctly rejected wrong admin key")
                return True
            else:
                self.log_test(test_name, False, f"Expected 403 Forbidden, got {response.status_code}: {response.text}")
                return False
                
        except Exception as e:
            self.log_test(test_name, False, f"Exception: {str(e)}")
            return False
    
    def test_delete_song_permanent_correct_key(self, song_id: str):
        """Test permanent delete with correct admin key - should work"""
        test_name = "Permanent delete with correct admin key"
        
        try:
            delete_url = f"{SONGS_ENDPOINT}/{song_id}/permanent"
            params = {"admin_key": ADMIN_DELETE_KEY}
            response = requests.delete(delete_url, params=params)
            
            if response.status_code == 200:
                data = response.json()
                expected_message = "Song permanently deleted from both database and Filestack"
                
                if data.get("message") == expected_message:
                    self.log_test(test_name, True, f"Song permanently deleted with correct message: {data['message']}")
                    return True
                else:
                    self.log_test(test_name, False, f"Unexpected response message: {data.get('message')}")
                    return False
            else:
                self.log_test(test_name, False, f"HTTP {response.status_code}: {response.text}")
                return False
                
        except Exception as e:
            self.log_test(test_name, False, f"Exception: {str(e)}")
            return False
    
    def test_delete_nonexistent_song(self):
        """Test delete of non-existent song - should return 404"""
        test_name = "Delete non-existent song (should return 404)"
        
        try:
            fake_song_id = "non-existent-song-id-12345"
            delete_url = f"{SONGS_ENDPOINT}/{fake_song_id}"
            response = requests.delete(delete_url)
            
            if response.status_code == 404:
                self.log_test(test_name, True, "Correctly returned 404 for non-existent song")
                return True
            else:
                self.log_test(test_name, False, f"Expected 404 Not Found, got {response.status_code}: {response.text}")
                return False
                
        except Exception as e:
            self.log_test(test_name, False, f"Exception: {str(e)}")
            return False
    
    def test_verify_song_removed_from_database(self, song_id: str):
        """Verify that a deleted song is no longer in the database"""
        test_name = f"Verify song {song_id[:8]}... removed from database"
        
        try:
            # Try to get the specific song
            response = requests.get(f"{SONGS_ENDPOINT}/{song_id}")
            
            if response.status_code == 404:
                self.log_test(test_name, True, "Song correctly removed from database")
                return True
            else:
                self.log_test(test_name, False, f"Song still exists in database. HTTP {response.status_code}")
                return False
                
        except Exception as e:
            self.log_test(test_name, False, f"Exception: {str(e)}")
            return False
    
    def upload_test_song(self, title_suffix: str = ""):
        """Helper method to upload a test song and return its ID"""
        try:
            form_data = {
                "title": f"Test Song for Deletion{title_suffix}",
                "artist": "Test Artist",
                "album": "Test Album",
                "genre": "Rock",
                "audio_file_handle": f"test-audio-handle-{int(time.time())}{title_suffix}",
                "cover_file_handle": f"test-cover-handle-{int(time.time())}{title_suffix}"
            }
            
            response = requests.post(UPLOAD_ENDPOINT, data=form_data)
            
            if response.status_code == 200:
                data = response.json()
                return data.get("id")
            else:
                print(f"Failed to upload test song: HTTP {response.status_code}: {response.text}")
                return None
                
        except Exception as e:
            print(f"Exception uploading test song: {str(e)}")
            return None
    
    def test_backend_health(self):
        """Test 0: Check if backend is running"""
        test_name = "Backend health check"
        
        try:
            response = requests.get(f"{BACKEND_URL}/", timeout=10)
            
            if response.status_code == 200:
                self.log_test(test_name, True, "Backend is running and accessible")
                return True
            else:
                self.log_test(test_name, False, f"Backend returned {response.status_code}")
                return False
                
        except requests.exceptions.ConnectionError:
            self.log_test(test_name, False, "Cannot connect to backend - service may be down")
            return False
        except Exception as e:
            self.log_test(test_name, False, f"Exception: {str(e)}")
            return False
    
    def run_all_tests(self):
        """Run all tests in sequence"""
        print("=" * 60)
        print("MUSIK APP - MP3 UPLOAD BACKEND API TESTS")
        print("=" * 60)
        print()
        
        # Check backend health first
        if not self.test_backend_health():
            print("❌ Backend is not accessible. Stopping tests.")
            return
        
        print("Running MP3 upload functionality tests...")
        print()
        
        # Run all upload tests
        self.test_upload_valid_complete()
        self.test_upload_missing_title()
        self.test_upload_missing_artist()
        self.test_upload_missing_audio_handle()
        self.test_upload_empty_audio_handle()
        self.test_upload_without_cover()
        
        # Test retrieval endpoints
        self.test_get_songs_endpoint()
        self.test_database_persistence()
        
        # Summary
        self.print_summary()
    
    def print_summary(self):
        """Print test summary"""
        print("=" * 60)
        print("TEST SUMMARY")
        print("=" * 60)
        
        passed = sum(1 for result in self.test_results if result["passed"])
        total = len(self.test_results)
        
        print(f"Total Tests: {total}")
        print(f"Passed: {passed}")
        print(f"Failed: {total - passed}")
        print()
        
        if total - passed > 0:
            print("FAILED TESTS:")
            for result in self.test_results:
                if not result["passed"]:
                    print(f"❌ {result['test']}: {result['details']}")
            print()
        
        print("DETAILED RESULTS:")
        for result in self.test_results:
            print(f"{result['status']}: {result['test']}")
        
        print()
        success_rate = (passed / total) * 100 if total > 0 else 0
        print(f"Success Rate: {success_rate:.1f}%")
        
        if success_rate >= 80:
            print("🎉 MP3 upload functionality is working well!")
        elif success_rate >= 60:
            print("⚠️  MP3 upload functionality has some issues but core features work")
        else:
            print("🚨 MP3 upload functionality has significant issues")

if __name__ == "__main__":
    tester = BackendTester()
    tester.run_all_tests()