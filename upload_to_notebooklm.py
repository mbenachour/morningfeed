#!/usr/bin/env python3
"""
Upload to NotebookLM via GitHub Gist URL.

1. Creates/updates a GitHub Gist with the combined articles
2. Opens NotebookLM and pastes the Gist raw URL

Prerequisites:
1. Run setup_browser.py first to save your Google login
2. Set GITHUB_TOKEN environment variable (with gist scope)
3. Ensure combined_articles.md exists
"""

import argparse
import asyncio
import os
import sys
import json
from datetime import datetime
from pathlib import Path
import requests

# Load .env file
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass  # dotenv not installed, will use environment variables

try:
    from playwright.async_api import async_playwright, TimeoutError as PlaywrightTimeout
except ImportError:
    print("❌ Playwright not installed. Run: pip install playwright && playwright install chromium")
    exit(1)

BROWSER_STATE_DIR = ".browser_state"
COMBINED_FILE = "combined_articles.md"
NOTEBOOKLM_URL = "https://notebooklm.google.com/"
GIST_FILENAME = "morning_feed_articles.md"
GIST_DESCRIPTION = "Morning Feed - AI Developer Articles"
DOWNLOADS_DIR = "downloads"


def create_or_update_gist(content: str, token: str) -> str:
    """Create or update a GitHub Gist and return the raw URL."""
    headers = {
        "Authorization": f"token {token}",
        "Accept": "application/vnd.github.v3+json"
    }
    
    # Check for existing gist with same description
    print("   🔍 Checking for existing gist...")
    response = requests.get(
        "https://api.github.com/gists",
        headers=headers
    )
    
    existing_gist_id = None
    if response.status_code == 200:
        for gist in response.json():
            if gist.get("description") == GIST_DESCRIPTION:
                existing_gist_id = gist["id"]
                break
    
    gist_data = {
        "description": GIST_DESCRIPTION,
        "public": True,
        "files": {
            GIST_FILENAME: {
                "content": content
            }
        }
    }
    
    if existing_gist_id:
        print(f"   📝 Updating existing gist: {existing_gist_id}")
        response = requests.patch(
            f"https://api.github.com/gists/{existing_gist_id}",
            headers=headers,
            json=gist_data
        )
    else:
        print("   📝 Creating new gist...")
        response = requests.post(
            "https://api.github.com/gists",
            headers=headers,
            json=gist_data
        )
    
    if response.status_code in [200, 201]:
        gist = response.json()
        raw_url = gist["files"][GIST_FILENAME]["raw_url"]
        print(f"   ✅ Gist URL: {raw_url}")
        return raw_url
    else:
        print(f"   ❌ GitHub API error: {response.status_code}")
        print(f"   {response.text}")
        return None


async def wait_for_notebooklm_load(page):
    """Wait for NotebookLM to fully load."""
    try:
        await page.wait_for_selector('button, [role="button"]', timeout=30000)
        await asyncio.sleep(3)
        return True
    except PlaywrightTimeout:
        return False


async def create_notebook_with_url(page, url: str):
    """Create a new notebook and add a URL source."""
    print("   📓 Creating new notebook...")
    
    # Click "Create new" button
    try:
        create_btn = page.locator('button[aria-label="Create new notebook"]')
        if await create_btn.count() > 0:
            await create_btn.first.click()
            await asyncio.sleep(3)
            print("   ✅ New notebook created")
    except Exception as e:
        print(f"   ⚠️  Could not create notebook: {e}")
        return False
    
    # After creating, a modal appears with source options
    print("   🔗 Adding URL source...")
    
    try:
        # Click "Websites" button in the modal
        await asyncio.sleep(2)
        websites_btn = page.locator('button:has-text("Websites")').first
        if await websites_btn.is_visible(timeout=5000):
            await websites_btn.click()
            await asyncio.sleep(2)
            print("   ✅ Clicked 'Websites' button")
        else:
            print("   ⚠️  Could not find 'Websites' button")
            return False
        
        # Find the URL textarea (NOT input!)
        # Selector: textarea[aria-label="Enter URLs"] or textarea[placeholder="Paste any links"]
        url_textarea = page.locator('textarea[aria-label="Enter URLs"]').first
        if not await url_textarea.is_visible(timeout=3000):
            url_textarea = page.locator('textarea[placeholder="Paste any links"]').first
        
        if await url_textarea.is_visible(timeout=3000):
            await url_textarea.fill(url)
            print(f"   ✅ Pasted URL")
            await asyncio.sleep(1)
            
            # Click the "Insert" button
            insert_btn = page.locator('button:has-text("Insert")').first
            if await insert_btn.is_visible(timeout=3000):
                # Wait for button to be enabled
                await asyncio.sleep(1)
                await insert_btn.click()
                print("   ✅ Clicked Insert button")
                await asyncio.sleep(5)  # Wait for processing
                return True
            else:
                print("   ⚠️  Could not find 'Insert' button")
                return False
        else:
            print("   ⚠️  Could not find URL textarea")
            return False
        
    except Exception as e:
        print(f"   ❌ Error: {e}")
        return False


# Prompt for the AI hosts
AUDIO_PROMPT = """Create a morning briefing podcast episode about the latest AI news and developments. 
Focus on:
- Key announcements from major AI labs (OpenAI, Google DeepMind, Anthropic, etc.)
- New model releases and their capabilities
- Important research papers and breakthroughs
- Practical applications and tools for developers
Keep the tone informative but conversational, like a tech news podcast."""


async def generate_audio_overview(page, length: str = "default"):
    """Click Customize Audio Overview, enter prompt, and generate.
    
    Args:
        page: Playwright page object
        length: Audio length - 'short', 'default', or 'long'
    """
    print("\n🎙️  Setting up Audio Overview...")
    
    try:
        # Wait for the page to settle after source upload
        await asyncio.sleep(5)
        
        # Click the "Customize Audio Overview" button
        customize_btn = page.locator('button[aria-label="Customize Audio Overview"]')
        if await customize_btn.count() > 0:
            await customize_btn.first.click()
            await asyncio.sleep(2)
            print("   ✅ Opened Audio Overview customization")
        else:
            print("   ⚠️  Could not find 'Customize Audio Overview' button")
            return False
        
        # Click the appropriate length button (Short, Default, or Long)
        length_label = length.capitalize()  # "short" -> "Short"
        length_btn = page.locator(f'button.mat-button-toggle-button:has-text("{length_label}")').first
        if await length_btn.is_visible(timeout=3000):
            await length_btn.click()
            await asyncio.sleep(1)
            print(f"   ✅ Selected '{length_label}' audio format")
        else:
            print(f"   ⚠️  Could not find '{length_label}' button, using default")
        
        # Find and fill the prompt textarea
        prompt_textarea = page.locator('textarea[aria-label="What should the AI hosts focus on in this episode?"]')
        if await prompt_textarea.is_visible(timeout=5000):
            await prompt_textarea.fill(AUDIO_PROMPT)
            print("   ✅ Entered custom prompt")
            await asyncio.sleep(1)
        else:
            print("   ⚠️  Could not find prompt textarea")
            return False
        
        # Click the "Generate" button - need to scroll into view and use robust selector
        await asyncio.sleep(1)
        
        # The Generate button is in the dialog footer
        generate_btn = page.locator('button.mdc-button--unelevated:has-text("Generate")').first
        if not await generate_btn.is_visible(timeout=2000):
            # Fallback to any button with Generate text
            generate_btn = page.locator('button:has-text("Generate")').last
        
        if await generate_btn.is_visible(timeout=3000):
            # Scroll into view and click
            await generate_btn.scroll_into_view_if_needed()
            await asyncio.sleep(0.5)
            await generate_btn.click()
            await asyncio.sleep(2)  # Wait for click to register
            print("   ✅ Clicked Generate button!")
            print("   ⏳ Audio generation takes several minutes...")
            return True
        else:
            print("   ⚠️  Could not find 'Generate' button")
            return False
            
    except Exception as e:
        print(f"   ❌ Error: {e}")
        return False


async def download_audio(page):
    """Wait for audio generation to complete and download it."""
    
    # Audio generation takes 5-15 minutes
    # Save the URL and poll every 5 minutes
    notebook_url = page.url
    print(f"   📝 Notebook URL: {notebook_url}")
    print("   🔄 Will check every minute for completion...")
    
    max_wait = 30 * 60  # 30 minutes max
    poll_interval = 60  # 1 minute
    elapsed = 0
    
    while elapsed < max_wait:
        # Check if there's a "More" button on an audio artifact (indicates audio exists)
        more_btn = page.locator('button.artifact-more-button[aria-label="More"]')
        if await more_btn.count() > 0:
            print("   ✅ Audio generation complete!")
            break
        
        remaining = (max_wait - elapsed) // 60
        print(f"   ⏳ Still generating... (checked at {elapsed//60}m, {remaining}m remaining)")
        print(f"      Closing browser, will check again in 5 minutes...")
        
        # Close browser context and wait
        await page.context.close()
        
        # Wait 5 minutes
        await asyncio.sleep(poll_interval)
        elapsed += poll_interval
        
        # Reopen browser and navigate to notebook
        print(f"   🔄 Checking again...")
        p = await async_playwright().start()
        context = await p.chromium.launch_persistent_context(
            user_data_dir=BROWSER_STATE_DIR,
            headless=False,
            viewport={"width": 1280, "height": 900},
            args=["--disable-blink-features=AutomationControlled"]
        )
        page = context.pages[0] if context.pages else await context.new_page()
        await page.goto(notebook_url)
        await asyncio.sleep(5)  # Wait for page to load
    else:
        print("   ⚠️  Timed out waiting for audio. Check NotebookLM manually.")
        print(f"   📝 Notebook: {notebook_url}")
        return None
    
    # Create downloads directory
    os.makedirs(DOWNLOADS_DIR, exist_ok=True)
    
    try:
        # Refresh page to ensure we have latest state
        await page.reload()
        await asyncio.sleep(3)
        
        more_btn = page.locator('button.artifact-more-button[aria-label="More"]')
        
        # Click the "More" button to open menu
        await more_btn.first.click()
        await asyncio.sleep(1)
        print("   ✅ Opened audio menu")
        
        # Click "Download" in the menu
        download_btn = page.locator('button[role="menuitem"]:has-text("Download")')
        if await download_btn.is_visible(timeout=3000):
            # Set up download handler
            async with page.expect_download() as download_info:
                await download_btn.click()
            
            download = await download_info.value
            
            # Save to downloads folder with timestamp
            timestamp = datetime.now().strftime("%Y%m%d_%H%M")
            filename = f"morning_feed_{timestamp}.wav"
            filepath = os.path.join(DOWNLOADS_DIR, filename)
            await download.save_as(filepath)
            
            print(f"   ✅ Downloaded: {filepath}")
            return filepath
        else:
            print("   ⚠️  Could not find Download button")
            return None
            
    except Exception as e:
        print(f"   ❌ Download error: {e}")
        return None
    finally:
        try:
            await page.context.close()
        except:
            pass


async def upload_to_notebooklm(args):
    """Main function to upload via Gist URL and generate audio."""
    print("=" * 60)
    print("📚 NotebookLM Upload & Audio Generation")
    print("=" * 60)
    
    # Check GitHub token
    github_token = os.environ.get("GITHUB_TOKEN")
    if not github_token:
        print("\n❌ GITHUB_TOKEN not set!")
        print("   Set it with: export GITHUB_TOKEN=your_token")
        print("   Create token at: https://github.com/settings/tokens")
        print("   Required scope: 'gist'")
        return False
    
    # Check prerequisites
    state_dir = Path(BROWSER_STATE_DIR)
    if not state_dir.exists():
        print("\n❌ Browser state not found!")
        print("   Run 'python setup_browser.py' first.")
        return False
    
    combined_file = Path(COMBINED_FILE)
    if not combined_file.exists():
        print(f"\n❌ {COMBINED_FILE} not found!")
        print("   Run 'python feed_extractor.py' first.")
        return False
    
    # Read content
    content = combined_file.read_text(encoding='utf-8')
    print(f"\n📄 File: {combined_file.name} ({len(content)/1024:.1f} KB)")
    
    # Create/update GitHub Gist
    print("\n📤 Uploading to GitHub Gist...")
    gist_url = create_or_update_gist(content, github_token)
    
    if not gist_url:
        print("\n❌ Failed to create Gist")
        return False
    
    # Open NotebookLM and add the URL
    async with async_playwright() as p:
        print("\n🌐 Launching browser...")
        context = await p.chromium.launch_persistent_context(
            user_data_dir=str(state_dir),
            headless=False,
            viewport={"width": 1280, "height": 900},
            args=["--disable-blink-features=AutomationControlled"]
        )
        
        page = context.pages[0] if context.pages else await context.new_page()
        
        try:
            print("   📍 Navigating to NotebookLM...")
            await page.goto(NOTEBOOKLM_URL)
            
            if not await wait_for_notebooklm_load(page):
                print("\n❌ NotebookLM failed to load")
                await context.close()
                return False
            
            print("   ✅ NotebookLM loaded")
            
            # Create notebook with URL
            if await create_notebook_with_url(page, gist_url):
                print("\n   ⏳ Waiting for NotebookLM to process source...")
                await asyncio.sleep(15)  # Wait for source to be processed
                
                # Generate audio overview
                audio_started = await generate_audio_overview(page, args.length)
                
                # Download if flag is set
                if audio_started and args.download:
                    downloaded_file = await download_audio(page)
                    if downloaded_file:
                        print(f"\n🎧 Audio saved to: {downloaded_file}")
                elif not args.download:
                    print("\n" + "=" * 60)
                    print("✅ Audio generation started!")
                    print("   Use --download flag to auto-download when ready.")
                    print("=" * 60)
                    await asyncio.sleep(30)
            else:
                print(f"\n   📋 Paste this URL manually: {gist_url}")
            
        except Exception as e:
            print(f"\n❌ Error: {e}")
            return False
        finally:
            try:
                await context.close()
            except:
                pass
    
    return True


def main():
    parser = argparse.ArgumentParser(description="Upload articles to NotebookLM and generate audio briefing")
    parser.add_argument("--download", action="store_true", 
                        help="Wait for audio generation and download the file")
    
    # Audio length options (mutually exclusive)
    length_group = parser.add_mutually_exclusive_group()
    length_group.add_argument("--short", action="store_const", const="short", dest="length",
                              help="Generate short audio (~5 min)")
    length_group.add_argument("--default", action="store_const", const="default", dest="length",
                              help="Generate default length audio (~10 min)")
    length_group.add_argument("--long", action="store_const", const="long", dest="length",
                              help="Generate long audio (~20 min)")
    parser.set_defaults(length="default")
    
    args = parser.parse_args()
    
    success = asyncio.run(upload_to_notebooklm(args))
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
