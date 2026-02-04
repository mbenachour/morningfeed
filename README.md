# 🌅 Morning Feed

![Morning Feed Banner](banner.png)

AI-powered developer news aggregator with NotebookLM audio briefings and automatic podcast publishing.

## Features

- 📰 **RSS Feed Extraction** – Pulls latest articles from AI/ML developer blogs
- 📁 **Article Storage** – Saves full article content as markdown files
- 📚 **Combined Report** – Merges all articles into a single file
- 🎙️ **Audio Briefings** – Auto-uploads to NotebookLM and generates podcast-style audio
- 📡 **Podcast Publishing** – Converts to MP3 and publishes to Podbean

## Quick Start

```bash
# Clone and install
git clone https://github.com/yourusername/morningfeed.git
cd morningfeed
pip install -r requirements.txt
playwright install chromium

# Configure credentials
cp .env.example .env
# Edit .env with your tokens

# One-time browser setup (Google login)
python setup_browser.py

# Run the full pipeline
python feed_extractor.py --days 3
python upload_to_notebooklm.py --short --download
python upload_to_podbean.py
```

## Setup

### 1. Install Dependencies

```bash
pip install -r requirements.txt
playwright install chromium
brew install ffmpeg  # For MP3 conversion
```

### 2. Configure Environment

Create a `.env` file with your credentials:

```bash
# Required for NotebookLM upload
GITHUB_TOKEN=your_github_token_here

# Optional for Podbean publishing
PODBEAN_CLIENT_ID=your_client_id
PODBEAN_SECRET_ID=your_secret_id
```

**GitHub Token:** Get at [github.com/settings/tokens](https://github.com/settings/tokens) with `gist` scope.

**Podbean Credentials:** Get at [developers.podbean.com](https://developers.podbean.com/)

### 3. Browser Authentication

Save your Google login for NotebookLM automation:

```bash
python setup_browser.py
```

Log into Google in the browser window, then close it.

## Usage

### Extract Articles

```bash
python feed_extractor.py --days 7    # Last 7 days (default)
python feed_extractor.py --days 3    # Last 3 days
```

**Output:**
- `articles/` – Individual markdown files
- `combined_articles.md` – All articles merged

### Generate Audio Briefing

```bash
# Generate audio only
python upload_to_notebooklm.py

# With length options
python upload_to_notebooklm.py --short      # ~5 min
python upload_to_notebooklm.py --default    # ~10 min
python upload_to_notebooklm.py --long       # ~20 min

# Auto-download when ready
python upload_to_notebooklm.py --short --download
```

**Output:** `downloads/morning_feed_YYYYMMDD_HHMM.wav`

### Publish to Podcast

```bash
python upload_to_podbean.py                    # Upload latest
python upload_to_podbean.py --file path.wav    # Upload specific file
```

Automatically converts WAV → MP3 and publishes to Podbean.

## Configured Feeds

| Source | Feed |
|--------|------|
| Google DeepMind | Research news |
| Google Research | Latest research |
| Hugging Face | Blog posts |
| NVIDIA | Technical blog |
| OpenAI | News & announcements |
| Anthropic | Research & engineering |

Edit `blogs.txt` to add/remove RSS feeds.

## Files

| File | Description |
|------|-------------|
| `feed_extractor.py` | Article extraction from RSS feeds |
| `upload_to_notebooklm.py` | NotebookLM automation |
| `upload_to_podbean.py` | Podbean podcast publishing |
| `setup_browser.py` | One-time browser auth setup |
| `blogs.txt` | RSS feed URLs |

## Requirements

- Python 3.8+
- FFmpeg (for MP3 conversion)
- GitHub account (for Gist hosting)
- Google account (for NotebookLM)
- Podbean account (optional, for publishing)

## License

MIT License – see [LICENSE](LICENSE) for details.
