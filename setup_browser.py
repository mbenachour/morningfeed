#!/usr/bin/env python3
"""
Browser Setup - Save persistent browser state for NotebookLM automation.

Run this once to log into Google and save the browser state.
The saved state will be reused by upload_to_notebooklm.py.
"""

import asyncio
import os
from pathlib import Path

try:
    from playwright.async_api import async_playwright
except ImportError:
    print("❌ Playwright not installed. Run: pip install playwright && playwright install chromium")
    exit(1)

BROWSER_STATE_DIR = ".browser_state"


async def setup_browser():
    """Open browser for manual Google login and save state."""
    print("=" * 60)
    print("🔐 Browser Setup - NotebookLM Authentication")
    print("=" * 60)
    
    # Create state directory
    state_dir = Path(BROWSER_STATE_DIR)
    state_dir.mkdir(exist_ok=True)
    
    async with async_playwright() as p:
        # Launch browser with persistent context
        context = await p.chromium.launch_persistent_context(
            user_data_dir=str(state_dir),
            headless=False,
            viewport={"width": 1280, "height": 800},
            args=["--disable-blink-features=AutomationControlled"]
        )
        
        page = context.pages[0] if context.pages else await context.new_page()
        
        # Navigate to NotebookLM
        print("\n📍 Opening NotebookLM...")
        await page.goto("https://notebooklm.google.com/")
        
        print("\n" + "=" * 60)
        print("👆 MANUAL STEP REQUIRED:")
        print("   1. Log into your Google account in the browser")
        print("   2. Make sure you can see the NotebookLM interface")
        print("   3. Close the browser window when done")
        print("=" * 60)
        
        # Wait for user to close the browser
        try:
            await page.wait_for_event("close", timeout=300000)  # 5 min timeout
        except:
            pass
        
        await context.close()
    
    print("\n✅ Browser state saved to .browser_state/")
    print("   You can now run: python upload_to_notebooklm.py")


if __name__ == "__main__":
    asyncio.run(setup_browser())
