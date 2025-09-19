import axios from 'axios';

const API_BASE_URL = process.env.REACT_APP_BACKEND_URL || 'http://localhost:8001/api';

// Create axios instance with default config
const api = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    'Content-Type': 'application/json',
  },
});

// Add auth token to requests
api.interceptors.request.use((config) => {
  const token = localStorage.getItem('authToken');
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

// Handle auth errors
api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401) {
      localStorage.removeItem('authToken');
      localStorage.removeItem('userData');
      window.location.href = '/auth/login';
    }
    return Promise.reject(error);
  }
);

// Songs API
export const songsAPI = {
  // Get all songs with optional search
  getSongs: async (params = {}) => {
    const response = await api.get('/songs', { params });
    return response.data;
  },

  // Get a specific song
  getSong: async (songId) => {
    const response = await api.get(`/songs/${songId}`);
    return response.data;
  },

  // Upload a new song
  uploadSong: async (formData) => {
    const response = await api.post('/songs/upload', formData, {
      headers: {
        'Content-Type': 'multipart/form-data',
      },
    });
    return response.data;
  },

  // Like/unlike a song
  likeSong: async (songId) => {
    const response = await api.post(`/songs/${songId}/like`);
    return response.data;
  },

  // Get liked songs
  getLikedSongs: async () => {
    const response = await api.get('/songs/liked');
    return response.data;
  },

  // Delete a song
  deleteSong: async (songId) => {
    const response = await api.delete(`/songs/${songId}`);
    return response.data;
  },

  // Search songs
  searchSongs: async (query) => {
    const response = await api.get('/songs', { 
      params: { search: query } 
    });
    return response.data;
  },
};

// Playlists API
export const playlistsAPI = {
  // Get all playlists
  getPlaylists: async (params = {}) => {
    const response = await api.get('/playlists', { params });
    return response.data;
  },

  // Get a specific playlist with songs
  getPlaylist: async (playlistId) => {
    const response = await api.get(`/playlists/${playlistId}`);
    return response.data;
  },

  // Create a new playlist
  createPlaylist: async (playlistData) => {
    const response = await api.post('/playlists', playlistData);
    return response.data;
  },

  // Update a playlist
  updatePlaylist: async (playlistId, playlistData) => {
    const response = await api.put(`/playlists/${playlistId}`, playlistData);
    return response.data;
  },

  // Delete a playlist
  deletePlaylist: async (playlistId) => {
    const response = await api.delete(`/playlists/${playlistId}`);
    return response.data;
  },

  // Add song to playlist
  addSongToPlaylist: async (playlistId, songId) => {
    const response = await api.post(`/playlists/${playlistId}/songs/${songId}`);
    return response.data;
  },

  // Remove song from playlist
  removeSongFromPlaylist: async (playlistId, songId) => {
    const response = await api.delete(`/playlists/${playlistId}/songs/${songId}`);
    return response.data;
  },

  // Upload playlist cover
  uploadPlaylistCover: async (playlistId, formData) => {
    const response = await api.post(`/playlists/${playlistId}/cover`, formData, {
      headers: {
        'Content-Type': 'multipart/form-data',
      },
    });
    return response.data;
  },
};

// Auth API (placeholder for future implementation)
export const authAPI = {
  login: async (credentials) => {
    // Mock implementation - replace with actual API call
    return {
      user: { id: 'user-1', name: 'Test User', email: credentials.email },
      token: 'mock-token-123'
    };
  },

  register: async (userData) => {
    // Mock implementation - replace with actual API call
    return {
      user: { id: 'user-new', name: userData.name, email: userData.email },
      token: 'mock-token-new-123'
    };
  },

  logout: async () => {
    // Mock implementation
    return { message: 'Logged out successfully' };
  },
};

export default api;