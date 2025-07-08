import os
import asyncio
from typing import List, Dict, Any, Tuple, Optional, Callable
import time
from utils.async_context_managers import RateLimiter

from modrinth_api import ModrinthAPI
from download_manager import DownloadManager
from utils.config import Config
from utils.logger import get_logger

class ModDownloader:
    """Main class for downloading mods from Modrinth"""
    
    def __init__(self, config: Config):
        """Initialize the mod downloader with configuration
        
        Args:
            config: Application configuration
        """
        self.config = config
        self.logger = get_logger()
        self.api = ModrinthAPI()
        self.downloader = DownloadManager(max_concurrent_downloads=config.concurrent_downloads)
        self.mod_names = []
        self.failed_mods = []
        self.search_limiter = RateLimiter(limit_per_minute=30, name="search-ops")
        
    async def run(self):
        """Main execution flow"""
        try:
            self.logger.info(f"Starting MC-mod-downloader with {self.config.concurrent_downloads} concurrent downloads")
            
            # Create output directory
            os.makedirs(self.config.output_dir, exist_ok=True)
            
            # Load mod list
            self.mod_names = self.config.load_mod_list()
            total_mods = len(self.mod_names)
            self.logger.info(f"Found {total_mods} {self.config.project_type}s to process")
            
            # Search for mods
            search_results = await self.search_mods()
            
            # Process search results
            download_queue = self.process_search_results(search_results)
            
            # Download files
            await self.download_files(download_queue)
            
            # Print summary
            self.print_summary()
        finally:
            # Always close the API client to clean up resources
            await self.api.close()
        
    async def search_mods(self) -> List[Tuple[str, Dict, Optional[Dict]]]:
        """Search for all mods in the mod list"""
        start = time.time()
        self.logger.info(f"Searching for compatible {self.config.project_type}s...")
        
        search_tasks = []
        for mod_name in self.mod_names:
            task = self.create_search_task(mod_name)
            search_tasks.append(task)
            
        results = await asyncio.gather(*search_tasks, return_exceptions=True)
        end = time.time()
        self.logger.debug(f"search_mods completed in {end - start:.2f} seconds")
        return results

    async def create_search_task(self, mod_name: str) -> Tuple[str, Dict, Optional[Dict]]:
        """Create a search task for a mod"""
        try:
            async with self.search_limiter:
                return await self.search_project(mod_name)
        except Exception as e:
            self.logger.error(f"Error searching for {mod_name}: {e}")
            return mod_name, None, None
    
    async def search_project(self, mod_name: str) -> Tuple[str, Dict, Optional[Dict]]: 
        """Search for a project and its latest version"""
        project = await self.api.search_project(mod_name, self.config.project_type)
        version = None
        
        if project:
            project_id = project['project_id']
            version = await self.api.get_latest_compatible_version(
                project_id, 
                self.config.game_version, 
                self.config.loader
            )
            
        return mod_name, project, version
    
    def process_search_results(self, search_results: List) -> List[Dict[str, Any]]:
        """Process search results and prepare download queue"""
        successful_searches = 0
        failed_searches = 0
        download_queue = []
        
        self.logger.info("\nProcessing search results:")
        
        for item in search_results:
            # Handle exceptions in search results
            if isinstance(item, Exception):
                self.logger.error(f"Search error: {str(item)}")
                failed_searches += 1
                continue
                
            mod_name, project, version = item
            
            # Show progress
            self.logger.debug(f"Processing: {mod_name}")
            
            if not project:
                failed_searches += 1
                self.failed_mods.append((mod_name, "Not found"))
                continue
            
            if not version:
                failed_searches += 1
                self.failed_mods.append(
                    (mod_name, f"No compatible version for {self.config.game_version} with {self.config.loader}")
                )
                continue
            
            # Add to download queue
            download_url = version['files'][0]['url']
            filename = version['files'][0]['filename']
            download_queue.append({
                'url': download_url,
                'destination': self.config.output_dir,
                'filename': filename,
                'mod_name': mod_name,
                'version': version['version_number']
            })
            successful_searches += 1
        
        # Search summary
        self.logger.info(f"\n✓ Found {successful_searches} compatible {self.config.project_type}s")
        if failed_searches > 0:
            self.logger.info(f"✗ Could not find {failed_searches} {self.config.project_type}s")
            
        return download_queue
    
    async def download_files(self, download_queue: List[Dict[str, Any]]) -> None:
        """Download files from the queue"""
        if not download_queue:
            self.logger.info("No files to download")
            return
            
        self.logger.info(f"\nDownloading {len(download_queue)} files with {self.config.concurrent_downloads} "
                         f"concurrent downloads:")
        
        # First, print what we're going to download
        for item in download_queue:
            self.logger.info(f"  • {item['mod_name']} ({item['version']})")
        
        # Then start downloads
        self.logger.info("\nStarting downloads:")
        results = await self.downloader.download_files(download_queue)
        
        # Process results
        for file_info, (filename, success) in zip(download_queue, results):
            mod_name = file_info['mod_name']
            if not success:
                self.failed_mods.append((mod_name, "Download failed"))
    
    def print_summary(self) -> None:
        """Print download summary"""
        total_mods = len(self.mod_names)
        successful = total_mods - len(self.failed_mods)
        
        self.logger.info("\n=== Download Summary ===")
        self.logger.info(f"Successfully downloaded: {successful}/{total_mods}")
        
        if self.failed_mods:
            self.logger.info("\nThe following items failed:")
            for mod_name, reason in self.failed_mods:
                self.logger.info(f"  ✗ {mod_name}: {reason}")
        
        self.logger.info(f"\nFiles saved to: {self.config.output_dir}")
