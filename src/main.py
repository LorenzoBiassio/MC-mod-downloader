#!/usr/bin/env python3
import asyncio
import sys
import click
from mod_downloader import ModDownloader
from utils.config import Config
from utils.logger import setup_logger

@click.command()
@click.argument('mod_list', type=click.Path(exists=True))
@click.option('--game-version', '-g', required=True, help='Minecraft game version')
@click.option('--loader', '-l', required=True, help='Mod loader (fabric, forge, quilt, etc.)')
@click.option('--output-dir', '-o', default='./mods', help='Directory to save mods to')
@click.option('--project-type', '-t', default='mod', 
              type=click.Choice(['mod', 'shader', 'resourcepack', 'modpack']),
              help='Type of project to download (default: mod)')
@click.option('--concurrent', '-c', default=None, type=int, 
              help='Number of concurrent downloads (default: auto-detected based on CPU)')
@click.option('--verbose', '-v', is_flag=True, help='Enable verbose output')
@click.version_option(version='1.0.0', prog_name='MC-mod-downloader')

def main(mod_list, game_version, loader, output_dir, project_type, concurrent, verbose):
    """Download Minecraft mods from Modrinth.
    
    MOD_LIST: Path to a text file with one mod name per line.
    """
    # Set up logging based on verbosity
    log_level = "DEBUG" if verbose else "INFO"
    logger = setup_logger(log_level)
    
    try:
        # Create configuration
        config = Config(
            mod_list_path=mod_list,
            game_version=game_version,
            loader=loader,
            output_dir=output_dir,
            project_type=project_type,
            concurrent_downloads=concurrent
        )
        
        # Create and run the downloader
        downloader = ModDownloader(config)
        asyncio.run(downloader.run())
        
        return 0
    except Exception as e:
        logger.error(f"Error: {str(e)}")
        return 1

if __name__ == '__main__':
    sys.exit(main())
