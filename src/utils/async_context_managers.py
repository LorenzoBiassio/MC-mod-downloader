import os
import time
import asyncio
import aiohttp
from aiofiles.os import makedirs
from utils.logger import get_logger

class ModrinthAPISession:
    """Context manager for Modrinth API sessions with automatic cleanup"""
    
    def __init__(self, headers, max_rate_limit=300):
        self.headers = headers
        self.session = None
        self.rate_limit = max_rate_limit
        self.rate_remaining = max_rate_limit
        self.rate_reset = 0
        self.logger = get_logger()
        
    async def __aenter__(self):
        """Create session once and reuse it for multiple requests"""
        self.session = aiohttp.ClientSession(headers=self.headers)
        return self
        
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Properly close session when done"""
        if self.session and not self.session.closed:
            await self.session.close()
            
    async def get(self, url, params=None):
        """Make API request with rate limit handling"""
        # Check if we need to wait for rate limit reset
        if self.rate_remaining <= 5:  # Keep a small buffer
            wait_time = max(0, self.rate_reset)
            if wait_time > 0:
                self.logger.debug(f"Rate limit almost reached, waiting {wait_time:.1f} seconds...")
                await asyncio.sleep(wait_time)
        
        async with self.session.get(url, params=params) as response:
            # Update rate limit information from headers
            self._update_rate_limits(response)
            
            if response.status == 429:  # Too Many Requests
                reset_time = int(response.headers.get('X-Ratelimit-Reset', 60))
                self.logger.warning(f"Rate limit exceeded. Waiting {reset_time} seconds...")
                await asyncio.sleep(reset_time)
                # Re-attempt the request
                return await self.get(url, params)
                
            if response.status == 200:
                return await response.json()
                
            # Other error status codes
            error_msg = f"API request failed: {response.status} {response.reason}"
            self.logger.error(error_msg)
            return None
            
    def _update_rate_limits(self, response):
        """Update rate limit information from response headers"""
        self.rate_limit = int(response.headers.get('X-Ratelimit-Limit', 300))
        self.rate_remaining = int(response.headers.get('X-Ratelimit-Remaining', 300))
        self.rate_reset = float(response.headers.get('X-Ratelimit-Reset', 0))
        
        # Log rate limit info at debug level
        self.logger.debug(f"Rate limits: {self.rate_remaining}/{self.rate_limit} remaining, reset in {self.rate_reset:.1f}s")


class DownloadContext:
    """Context manager for downloads with cleanup of partial files on failure"""
    
    def __init__(self, url, destination, filename=None, headers=None):
        self.url = url
        self.destination = destination
        self.filename = filename or url.split('/')[-1]
        self.filepath = os.path.join(destination, self.filename)
        self.headers = headers or {}
        self.session = None
        self.response = None
        self.logger = get_logger()
        
    async def __aenter__(self):
        """Create session, prepare file"""
        # Ensure the destination directory exists
        await makedirs(self.destination, exist_ok=True)
        
        # Configure connector for this specific download
        connector = aiohttp.TCPConnector(
            limit=2,  # Limit connections per host
            force_close=False,
            enable_cleanup_closed=True
        )
        
        timeout = aiohttp.ClientTimeout(total=300, connect=60)
        self.session = aiohttp.ClientSession(
            connector=connector,
            timeout=timeout,
            headers=self.headers
        )
        
        return self
        
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Clean up resources"""
        # Close the session if it exists and isn't already closed
        if self.session and not self.session.closed:
            await self.session.close()
            
        # Clean up partial file if there was an error
        if exc_type and os.path.exists(self.filepath):
            self.logger.debug(f"Cleaning up partial download: {self.filepath}")
            os.remove(self.filepath)
            
    async def start_download(self):
        """Start the download and return the response"""
        self.response = await self.session.get(self.url)
        
        # Check for rate limiting
        if self.response.status == 429:
            reset_time = int(self.response.headers.get('X-Ratelimit-Reset', 60))
            self.logger.warning(f"Rate limit hit. Waiting {reset_time} seconds...")
            await asyncio.sleep(reset_time)
            # Let the caller retry using the decorator
            self.response.close()
            raise Exception("Rate limited, will retry")
        
        if not self.response.ok:
            self.response.close()
            raise Exception(f"HTTP Error {self.response.status}: {self.response.reason}")
            
        return self.response


class RateLimiter:
    """Context manager for rate-limited operations"""
    
    def __init__(self, limit_per_minute, name="operation"):
        self.limit = limit_per_minute
        self.name = name
        self.tokens = limit_per_minute  # Start with full bucket
        self.updated_at = time.monotonic()
        self.logger = get_logger()
        
    async def __aenter__(self):
        """Check if we need to wait for rate limit and consume a token"""
        await self._wait_if_needed()
        # Mark one token as used
        self.tokens -= 1
        return self
        
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Nothing special needed on exit"""
        pass
        
    async def _wait_if_needed(self):
        """Token bucket algorithm implementation"""
        now = time.monotonic()
        elapsed = now - self.updated_at
        
        # Add tokens based on elapsed time
        self.tokens = min(
            self.limit,
            self.tokens + elapsed * (self.limit / 60.0)
        )
        self.updated_at = now
        
        # If no tokens available, wait
        if self.tokens < 1:
            wait_time = (1 - self.tokens) * (60.0 / self.limit)
            self.logger.debug(f"Rate limit for {self.name} reached, waiting {wait_time:.1f}s")
            await asyncio.sleep(wait_time)
            self.tokens = 1
