import json
import asyncio
from typing import Dict, List, Optional, Any, Callable
from functools import wraps
from utils.logger import get_logger
from utils.async_context_managers import ModrinthAPISession, RateLimiter

class ModrinthAPI:
    """Client for the Modrinth API"""
    
    BASE_URL = "https://api.modrinth.com/v2"
    USER_AGENT = "MC-mod-downloader/1.0.0 (github.com/lorenzobiassio/MC-mod-downloader)"
    
    def __init__(self):
        self.headers = {"User-Agent": self.USER_AGENT}
        self.logger = get_logger()
        self.session = None
        self.api_limiter = RateLimiter(limit_per_minute=250, name="modrinth-api")
    
    async def _make_request(self, url: str, params: Optional[Dict] = None) -> Optional[Dict]:
        """Make an API request with rate limit handling"""
        if self.session is None:
            self.session = ModrinthAPISession(self.headers)
            await self.session.__aenter__()
            
        try:
            async with self.api_limiter:
                result = await self.session.get(url, params=params)
                if result is None:
                    # If request failed, retry once after a delay
                    await asyncio.sleep(2)
                    result = await self.session.get(url, params=params)
                return result
        except Exception as e:
            self.logger.error(f"API request failed: {str(e)}")
            return None
    
    async def close(self):
        """Close the API session"""
        if self.session:
            await self.session.__aexit__(None, None, None)
            self.session = None
    
    async def search_project(self, query: str, project_type: str = "mod") -> Optional[Dict[str, Any]]:
        """Search for a project by name and type"""
        valid_types = ["mod", "shader", "resourcepack", "modpack"]
        if project_type not in valid_types:
            project_type = "mod"  # Default to mod if invalid type
            
        params = {
            'query': query,
            'limit': 1,
            'index': 'relevance',
            'facets': json.dumps([[f"project_type:{project_type}"]])
        }
        
        self.logger.debug(f"Searching for project: {query} (type: {project_type})")
        data = await self._make_request(f"{self.BASE_URL}/search", params=params)
        
        if data:
            hits = data.get('hits', [])
            if hits:
                self.logger.debug(f"Found project: {query} ({hits[0].get('title')})")
                return hits[0]
            else:
                self.logger.debug(f"No projects found for: {query}")
                
        return None
    
    async def get_project_versions(self, project_id: str, game_version: str, loader_type: str) -> List[Dict[str, Any]]:
        """Get compatible versions for a project"""
        url = f"{self.BASE_URL}/project/{project_id}/version"
        
        self.logger.debug(f"Fetching versions for project {project_id}")
        versions = await self._make_request(url)
        
        if not versions:
            return []
            
        # Filter versions by game version and loader
        compatible_versions = [
            v for v in versions 
            if game_version in v.get('game_versions', []) and 
               loader_type in v.get('loaders', [])
        ]
        
        # Sort by date (newest first)
        compatible_versions.sort(key=lambda x: x.get('date_published', ''), reverse=True)
        
        if compatible_versions:
            self.logger.debug(f"Found {len(compatible_versions)} compatible version(s) for {project_id}")
        else:
            self.logger.debug(f"No compatible versions found for {project_id}")
            
        return compatible_versions
    
    async def get_latest_compatible_version(self, project_id: str, game_version: str, loader_type: str) -> Optional[Dict[str, Any]]:
        """Get the latest compatible version for a project"""
        versions = await self.get_project_versions(project_id, game_version, loader_type)
        return versions[0] if versions else None
