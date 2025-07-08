import multiprocessing
import os
from dataclasses import dataclass
from typing import Optional, List

@dataclass
class Config:
    mod_list_path: str
    game_version: str
    loader: str
    output_dir: str
    project_type: str
    concurrent_downloads: Optional[int] = None
    
    def __post_init__(self):
        """Validate and set default values after initialization"""
        # Ensure output directory is absolute and exists
        self.output_dir = os.path.abspath(self.output_dir)
        
        # Auto-configure concurrency if not specified
        if self.concurrent_downloads is None:
            self.concurrent_downloads = self.get_optimal_concurrency()
        
        # Ensure project type is valid
        valid_types = ["mod", "shader", "resourcepack", "modpack"]
        if self.project_type not in valid_types:
            self.project_type = "mod"  # Default to mod if invalid type
            
    def get_optimal_concurrency(self) -> int:
        """Calculate optimal concurrency based on system resources"""
        try:
            cpu_count = multiprocessing.cpu_count()
            # More conservative approach - use half the CPU count but at least 2 and at most 8
            return max(2, min(8, cpu_count // 2))
        except:
            # Fall back to a reasonable default if CPU count can't be determined
            return 2
    
    def load_mod_list(self) -> List[str]:
        """Load and parse the mod list file"""
        with open(self.mod_list_path, 'r') as f:
            return [line.strip() for line in f if line.strip()]
