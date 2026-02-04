#!/usr/bin/env python3
"""
Upload audio to Podbean.

Uploads the latest audio file from downloads/ to Podbean as a new episode.

Prerequisites:
1. Set PODBEAN_CLIENT_ID and PODBEAN_SECRET_ID in .env
2. Have audio files in downloads/ folder (from upload_to_notebooklm.py --download)
"""

import argparse
import os
import sys
import json
import subprocess
from datetime import datetime
from pathlib import Path
import requests

# Load .env file
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

DOWNLOADS_DIR = "downloads"
PODBEAN_API_BASE = "https://api.podbean.com/v1"


def convert_to_mp3(wav_path: str) -> str:
    """Convert WAV file to MP3 using ffmpeg. Returns path to MP3 file."""
    mp3_path = wav_path.replace('.wav', '.mp3')
    
    if os.path.exists(mp3_path):
        print(f"   📁 MP3 already exists: {os.path.basename(mp3_path)}")
        return mp3_path
    
    print(f"   🔄 Converting WAV to MP3...")
    try:
        result = subprocess.run([
            'ffmpeg', '-i', wav_path,
            '-codec:a', 'libmp3lame',
            '-qscale:a', '2',  # High quality
            '-y',  # Overwrite
            mp3_path
        ], capture_output=True, text=True)
        
        if result.returncode == 0:
            print(f"   ✅ Converted to MP3")
            return mp3_path
        else:
            print(f"   ❌ FFmpeg error: {result.stderr}")
            return None
    except FileNotFoundError:
        print("   ❌ FFmpeg not found! Install with: brew install ffmpeg")
        return None


def get_access_token(client_id: str, client_secret: str) -> str:
    """Get OAuth2 access token using client credentials."""
    print("   🔑 Authenticating with Podbean...")
    
    response = requests.post(
        f"{PODBEAN_API_BASE}/oauth/token",
        data={
            "grant_type": "client_credentials"
        },
        auth=(client_id, client_secret)
    )
    
    if response.status_code == 200:
        token = response.json().get("access_token")
        print("   ✅ Authenticated successfully")
        return token
    else:
        print(f"   ❌ Auth failed: {response.status_code}")
        print(f"   {response.text}")
        return None


def get_upload_authorization(access_token: str, filename: str, filesize: int) -> dict:
    """Get presigned URL for file upload."""
    print("   📝 Getting upload authorization...")
    
    response = requests.get(
        f"{PODBEAN_API_BASE}/files/uploadAuthorize",
        params={
            "access_token": access_token,
            "filename": filename,
            "filesize": filesize,
            "content_type": "audio/mpeg"
        }
    )
    
    if response.status_code == 200:
        data = response.json()
        print("   ✅ Upload authorized")
        return data
    else:
        print(f"   ❌ Upload auth failed: {response.status_code}")
        print(f"   {response.text}")
        return None


def upload_file(presigned_url: str, filepath: str) -> bool:
    """Upload file to presigned URL."""
    print(f"   📤 Uploading {os.path.basename(filepath)}...")
    
    filesize = os.path.getsize(filepath)
    print(f"   📁 File size: {filesize / (1024*1024):.2f} MB")
    
    with open(filepath, "rb") as f:
        response = requests.put(
            presigned_url,
            data=f,
            headers={"Content-Type": "audio/mpeg"}
        )
    
    if response.status_code in [200, 201]:
        print("   ✅ File uploaded successfully")
        return True
    else:
        print(f"   ❌ Upload failed: {response.status_code}")
        print(f"   {response.text}")
        return False


def publish_episode(access_token: str, file_key: str, title: str, content: str) -> dict:
    """Publish a new episode with the uploaded file."""
    print("   📢 Publishing episode...")
    
    response = requests.post(
        f"{PODBEAN_API_BASE}/episodes",
        data={
            "access_token": access_token,
            "title": title,
            "content": content,
            "status": "publish",
            "type": "public",
            "media_key": file_key
        }
    )
    
    if response.status_code == 200:
        data = response.json()
        print("   ✅ Episode published!")
        return data
    else:
        print(f"   ❌ Publish failed: {response.status_code}")
        print(f"   {response.text}")
        return None


def find_latest_audio() -> str:
    """Find the most recent audio file in downloads folder."""
    downloads = Path(DOWNLOADS_DIR)
    if not downloads.exists():
        return None
    
    audio_files = list(downloads.glob("morning_feed_*.wav"))
    if not audio_files:
        return None
    
    # Sort by modification time, get newest
    latest = max(audio_files, key=lambda p: p.stat().st_mtime)
    return str(latest)


def upload_to_podbean(audio_file: str = None):
    """Main function to upload audio to Podbean."""
    print("=" * 60)
    print("🎙️  Podbean Episode Upload")
    print("=" * 60)
    
    # Check credentials
    client_id = os.environ.get("PODBEAN_CLIENT_ID")
    client_secret = os.environ.get("PODBEAN_SECRET_ID")
    
    if not client_id or not client_secret:
        print("\n❌ Podbean credentials not set!")
        print("   Add to .env:")
        print("   PODBEAN_CLIENT_ID=your_client_id")
        print("   PODBEAN_SECRET_ID=your_secret_id")
        return False
    
    # Find audio file
    if not audio_file:
        audio_file = find_latest_audio()
    
    if not audio_file or not os.path.exists(audio_file):
        print(f"\n❌ No audio file found!")
        print(f"   Run 'python upload_to_notebooklm.py --download' first")
        return False
    
    # Convert WAV to MP3 if needed
    if audio_file.endswith('.wav'):
        print(f"\n📄 Source file: {os.path.basename(audio_file)}")
        audio_file = convert_to_mp3(audio_file)
        if not audio_file:
            return False
    
    filesize = os.path.getsize(audio_file)
    filename = os.path.basename(audio_file)
    print(f"📄 Upload file: {filename} ({filesize / (1024*1024):.2f} MB)")
    
    # Generate episode metadata
    today = datetime.now().strftime("%B %d, %Y")
    title = f"Morning Feed - AI News Briefing ({today})"
    content = f"""<p>Your daily AI news briefing for {today}.</p>
<p>This episode covers the latest developments from major AI labs including OpenAI, Google DeepMind, Anthropic, NVIDIA, and Hugging Face.</p>
<p>Generated automatically by Morning Feed.</p>"""
    
    print(f"   📝 Title: {title}")
    
    # Authenticate
    access_token = get_access_token(client_id, client_secret)
    if not access_token:
        return False
    
    # Get upload authorization
    auth_data = get_upload_authorization(access_token, filename, filesize)
    if not auth_data:
        return False
    
    presigned_url = auth_data.get("presigned_url")
    file_key = auth_data.get("file_key")
    
    if not presigned_url or not file_key:
        print("   ❌ Invalid upload authorization response")
        return False
    
    # Upload the file
    if not upload_file(presigned_url, audio_file):
        return False
    
    # Publish episode
    result = publish_episode(access_token, file_key, title, content)
    if not result:
        return False
    
    episode_url = result.get("episode", {}).get("permalink_url", "")
    media_url = result.get("episode", {}).get("media_url", "")
    
    print("\n" + "=" * 60)
    print("✅ Episode Published Successfully!")
    print("=" * 60)
    if episode_url:
        print(f"   🔗 Episode: {episode_url}")
    if media_url:
        print(f"   🎵 Media: {media_url}")
    
    return True


def main():
    parser = argparse.ArgumentParser(description="Upload audio to Podbean")
    parser.add_argument("--file", type=str, help="Path to audio file (default: latest in downloads/)")
    args = parser.parse_args()
    
    success = upload_to_podbean(args.file)
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
