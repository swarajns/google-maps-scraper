import asyncio
from playwright.async_api import async_playwright
import pandas as pd
import re
from urllib.parse import urlparse


EMAIL_REGEX = r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}'

# Priority pages to check for emails
PRIORITY_KEYWORDS = [
    'contact', 'about', 'team', 'careers', 'jobs',
    'over-ons', 'contacteer', 'werk', 'vacature'
]


def extract_emails_from_text(text):
    """Extract valid email addresses from text"""
    emails = set()
    found_emails = re.findall(EMAIL_REGEX, text)
    
    for email in found_emails:
        email_lower = email.lower()
        # Filter out common false positives
        if not any(bad in email_lower for bad in [
            '.png', '.jpg', '.jpeg', '.gif', '.css', '.js',
            '.svg', '.woff', '.ttf', '.pdf', '.ico',
            'example.com', 'test.com', 'domain.com',
            'sentry.io', 'wixpress.com', 'schema.org'
        ]):
            emails.add(email_lower)
    
    return list(emails)


async def get_priority_links(page, base_url):
    """Get priority pages (contact, about, etc.)"""
    priority_links = []
    
    try:
        parsed_base = urlparse(base_url)
        base_domain = parsed_base.netloc
        
        all_links = await page.locator('a[href]').all()
        
        for link in all_links[:100]:
            try:
                href = await link.get_attribute('href')
                
                if not href or href.startswith('#') or href.startswith('javascript:'):
                    continue
                
                # Convert relative to absolute
                if href.startswith('/'):
                    href = f"{parsed_base.scheme}://{base_domain}{href}"
                elif not href.startswith('http'):
                    continue
                
                # Check if same domain
                link_domain = urlparse(href).netloc
                if link_domain != base_domain:
                    continue
                
                # Check if priority page
                if any(keyword in href.lower() for keyword in PRIORITY_KEYWORDS):
                    if href not in priority_links:
                        priority_links.append(href)
                        
            except:
                continue
        
        return priority_links[:5]  # Return max 5 priority pages
        
    except:
        return []


async def scrape_emails_from_website(page, url):
    """Scrape email addresses from a website"""
    emails_found = set()
    visited_urls = set()
    
    try:
        print(f"  → Checking: {url}")
        
        # Visit homepage
        response = await page.goto(url, wait_until='domcontentloaded', timeout=20000)
        
        if response is None or response.status >= 400:
            print(f"  ✗ Failed to load (Status: {response.status if response else 'None'})")
            return []
        
        await asyncio.sleep(1)
        
        # Extract emails from homepage
        content = await page.content()
        emails_found.update(extract_emails_from_text(content))
        
        if emails_found:
            print(f"  ✓ Found {len(emails_found)} email(s) on homepage")
            return list(emails_found)
        
        visited_urls.add(url)
        
        # Get priority pages
        priority_links = await get_priority_links(page, url)
        
        if priority_links:
            print(f"  → Checking {len(priority_links)} priority pages...")
        
        # Check priority pages
        for priority_url in priority_links:
            if priority_url in visited_urls or emails_found:
                continue
            
            try:
                response = await page.goto(priority_url, wait_until='domcontentloaded', timeout=15000)
                
                if response and response.status < 400:
                    await asyncio.sleep(1)
                    content = await page.content()
                    emails_found.update(extract_emails_from_text(content))
                    
                    visited_urls.add(priority_url)
                    
                    if emails_found:
                        print(f"  ✓ Found {len(emails_found)} email(s)")
                        return list(emails_found)
                        
            except:
                continue
        
        if not emails_found:
            print(f"  ✗ No emails found")
        
        return list(emails_found)
        
    except Exception as e:
        print(f"  ✗ Error: {str(e)[:100]}")
        return []


def clean_url(url):
    """Clean and validate URL"""
    if pd.isna(url) or not url or url.strip() == '':
        return None
    
    url = str(url).strip()
    
    # Add protocol if missing
    if not url.startswith('http'):
        url = 'https://' + url
    
    return url


async def process_row(context, row_data):
    """Process a single row"""
    index = row_data['index']
    website = row_data['website']
    
    print(f"\n[{index}] Processing...")
    
    if not website:
        print(f"  ✗ No website URL")
        return {'index': index, 'emails': ''}
    
    page = await context.new_page()
    
    try:
        emails = await scrape_emails_from_website(page, website)
        
        if emails:
            email_str = ', '.join(emails)
            print(f"  ✅ Emails: {email_str}")
            return {'index': index, 'emails': email_str}
        else:
            return {'index': index, 'emails': ''}
            
    except Exception as e:
        print(f"  ✗ Error: {str(e)[:100]}")
        return {'index': index, 'emails': ''}
        
    finally:
        await page.close()
        await asyncio.sleep(1)


async def main():
    # File paths
    input_file = 'gitex.csv'  # Change to your Excel file name
    output_file = 'output.csv'
    
    print(f"\n{'='*60}")
    print(f"📧 EMAIL SCRAPER - Column F to Column G")
    print(f"{'='*60}\n")
    
    # Read Excel file
    print(f"📖 Reading {input_file}...")
    df = pd.read_csv(input_file)
    
    # Check if column F exists (index 5, since 0-indexed)
    if len(df.columns) < 6:
        print(f"❌ Error: Excel file doesn't have column F")
        return
    
    # Get column F (websites)
    website_column_index = 5  # Column F is index 5
    websites = df.iloc[:, website_column_index]
    
    print(f"✓ Found {len(websites)} rows\n")
    
    # Prepare data for processing
    rows_to_process = []
    for idx, website in enumerate(websites):
        cleaned_url = clean_url(website)
        if cleaned_url:
            rows_to_process.append({
                'index': idx,
                'website': cleaned_url
            })
    
    print(f"✓ {len(rows_to_process)} valid websites to process\n")
    
    # Initialize column G if it doesn't exist
    if len(df.columns) < 7:
        df['Email'] = ''
    
    # Process with Playwright
    results = []
    sem = asyncio.Semaphore(2)  # Process 2 at a time
    
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(
            viewport={'width': 1920, 'height': 1080},
            user_agent='Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36',
            locale='en-US'
        )
        
        async def sem_task(row_data):
            async with sem:
                return await process_row(context, row_data)
        
        tasks = [asyncio.create_task(sem_task(row)) for row in rows_to_process]
        
        for i, task in enumerate(asyncio.as_completed(tasks), 1):
            result = await task
            results.append(result)
            
            # Save progress every 10 rows
            if i % 10 == 0:
                print(f"\n💾 Saving progress... ({i}/{len(rows_to_process)})")
                
                for res in results:
                    df.iloc[res['index'], 6] = res['emails']  # Column G
                
                df.to_csv(output_file, index=False)
        
        await browser.close()
    
    # Final save
    print(f"\n{'='*60}")
    print(f"💾 Saving final results...")
    
    for result in results:
        df.iloc[result['index'], 6] = result['emails']  # Column G
    
    df.to_csv(output_file, index=False)
    
    # Stats
    emails_found = sum(1 for r in results if r['emails'])
    
    print(f"✅ COMPLETE!")
    print(f"📧 Emails found: {emails_found}/{len(results)}")
    print(f"📄 Saved to: {output_file}")
    print(f"{'='*60}\n")


if __name__ == "__main__":
    asyncio.run(main())
