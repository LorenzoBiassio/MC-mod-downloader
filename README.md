# Minecraft Mod Downloader

A CLI tool to download Minecraft mods from Modrinth based on a list of mod names, game version, and launcher.

## Web Version (Frontend)

This repository also includes a frontend-only web version of the tool. It allows you to download mods, shaders, and resource packs through a graphical interface in your browser.

### Usage

1.  Navigate to the `frontend` directory.
2.  Open the `index.html` file in your web browser.

## CLI Version

### Installation

1. Clone this repository
2. Install dependencies:
   ```
   pip install -r requirements.txt
   ```

## Usage

Create a text file with one mod name per line. For example `mods.txt`:
```
sodium
lithium
c2me-fabric
iris
```

Then run the tool:

```
python src/modrinth_downloader.py mods.txt --game-version 1.19.2 --loader fabric --output-dir ./my-mods
```

### Options

- `mod_list`: Path to a text file with one mod name per line
- `--game-version`, `-g`: Minecraft game version (required)
- `--loader`, `-l`: Mod loader type (fabric, forge, quilt, etc.) (required)
- `--output-dir`, `-o`: Directory to save mods to (default: ./mods)
- `--project-type`, `-t`: Type of project to download (mod, shader, resourcepack, modpack) (default: mod)
- `--concurrent`, `-c`: Number of concurrent downloads (default: auto-detected based on CPU)

## Performance

The tool automatically configures concurrency settings based on your system:
- By default, uses half your CPU cores (minimum 2, maximum 8)
- This conservative approach works well for most systems
- All searches are executed in parallel for maximum performance
- Properly handles Modrinth API rate limits to avoid being blocked

### Tuning Concurrency

If downloads are slow or using too much bandwidth:
- For slow connections: Use `-c 2` to reduce concurrency
- For fast connections: Try higher values like `-c 8` or `-c 12`
- For unstable connections: Lower values like `-c 1` may be more reliable

## Examples

```bash
# Download mods for Fabric 1.19.2 with auto-configured concurrency
python src/modrinth_downloader.py mods.txt -g 1.19.2 -l fabric

# Download shaders with reduced concurrency (better for slow connections)
python src/modrinth_downloader.py shaders.txt -g 1.19.2 -l fabric -t shader -c 2

# Download resourcepacks with increased concurrency
python src/modrinth_downloader.py packs.txt -g 1.18.2 -l forge -t resourcepack -c 8
```

## Features

- Asynchronous searches and downloads for maximum performance
- Terminal-friendly output with clean progress indicators
- Project type filtering (mods, shaders, resourcepacks, modpacks)
- Automatic concurrency optimization based on system resources
- Proper API rate limit handling to prevent being blocked
- Automatic retries with exponential backoff for failed downloads
- Concurrent download support with progress bars
- Compatible version detection based on game version and loader
