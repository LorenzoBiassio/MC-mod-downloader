import os
import asyncio
from typing import Optional, List, Dict, Any, Tuple, Callable
from functools import wraps
from tqdm import tqdm
import aiofiles
from utils.logger import get_logger
from utils.async_context_managers import DownloadContext, RateLimiter

class DownloadManager:
    """Manager for concurrent downloads with progress tracking"""
    
    # Define the User-Agent string according to Modrinth guidelines
    USER_AGENT = "MC-mod-downloader/1.0.0 (github.com/lorenzobiassio/MC-mod-downloader)"
    
    def __init__(self, max_concurrent_downloads: int = 5):
        """Initialize with a limit on concurrent downloads"""
        self.semaphore = asyncio.Semaphore(max_concurrent_downloads)
        self.max_concurrent_downloads = max_concurrent_downloads
        self.logger = get_logger()
        # Create a rate limiter for downloads (more generous than API calls)
        self.download_limiter = RateLimiter(limit_per_minute=150, name="downloads")
    
    async def download_file(self, url: str, destination: str, filename: Optional[str] = None) -> str:
        """Download a file asynchronously with progress bar"""
        if filename is None:
            filename = url.split('/')[-1]

        async with self.semaphore:
            async with self.download_limiter:
                for attempt in range(5):  # Max 5 retries
                    try:
                        async with DownloadContext(url, destination, filename, 
                                                headers={"User-Agent": self.USER_AGENT}) as download_ctx:
                            response = await download_ctx.start_download()
                            total_size = int(response.headers.get('content-length', 0))
                            
                            # Configure progress bar
                            progress = tqdm(
                                desc=filename,
                                total=total_size,
                                unit='B',
                                unit_scale=True,
                                unit_divisor=1024,
                            )
                            
                            filepath = os.path.join(destination, filename)
                            async with aiofiles.open(filepath, 'wb') as file:
                                chunk_size = 1024 * 16
                                downloaded = 0
                                
                                async for chunk in response.content.iter_chunked(chunk_size):
                                    if chunk:
                                        await file.write(chunk)
                                        downloaded += len(chunk)
                                        progress.update(len(chunk))
                            
                            progress.close()
                            
                            if total_size > 0 and downloaded < total_size:
                                raise Exception(f"Incomplete download: got {downloaded} of {total_size} bytes")
                            
                            return filepath
                            
                    except Exception as e:
                        if attempt < 4:  # Don't sleep on last attempt
                            delay = 2 * (2 ** attempt)  # Exponential backoff
                            self.logger.warning(f"Retrying download of {filename} in {delay}s... ({str(e)})")
                            await asyncio.sleep(delay)
                        else:
                            raise  # Re-raise on last attempt

    async def download_files(self, files_info: List[Dict[str, Any]]) -> List[Tuple[str, bool]]:
        """Download multiple files concurrently"""
        # Split downloads into batches to avoid overwhelming connections
        batch_size = min(self.max_concurrent_downloads, 4)  # Limit batch size
        all_results = []
        
        # Process files in batches
        for i in range(0, len(files_info), batch_size):
            batch = files_info[i:i+batch_size]
            tasks = []
            
            for info in batch:
                task = asyncio.create_task(
                    self.download_file_safe(
                        info['url'], 
                        info['destination'], 
                        info.get('filename')
                    )
                )
                tasks.append(task)
            
            # Wait for this batch to complete
            batch_results = await asyncio.gather(*tasks, return_exceptions=True)
            
            # Process results
            for j, result in enumerate(batch_results):
                info = batch[j]
                filename = info.get('filename', info['url'].split('/')[-1])
                if isinstance(result, Exception):
                    self.logger.error(f"Error downloading {filename}: {result}")
                    all_results.append((filename, False))
                else:
                    all_results.append((filename, True))
            
            # Add a small delay between batches to avoid overwhelming servers
            if i + batch_size < len(files_info):
                await asyncio.sleep(1)
        
        return all_results
    
    async def download_file_safe(self, url: str, destination: str, filename: Optional[str] = None) -> str:
        """Download file with error handling"""
        try:
            return await self.download_file(url, destination, filename)
        except Exception as e:
            filename = filename or url.split('/')[-1]
            raise Exception(f"Failed to download {filename}: {str(e)}")