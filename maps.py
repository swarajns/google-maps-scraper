from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from webdriver_manager.chrome import ChromeDriverManager
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
import time
import pandas as pd
import re
import numpy as np


def init_driver():
    """Initialize Chrome driver with options"""
    options = Options()
    # Remove headless mode to see what's happening (optional)
    # options.add_argument("--headless=new")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--disable-blink-features=AutomationControlled")
    
    service = Service(ChromeDriverManager().install())
    driver = webdriver.Chrome(service=service, options=options)
    return driver


def search_real_estate(driver, location: str, property_type: str = "real estate"):
    """Open Google Maps and search for real estate in a location"""
    driver.get("https://www.google.com/maps")
    time.sleep(3)
    
    # Handle cookies consent if it appears
    try:
        accept_button = driver.find_element(By.XPATH, '//button[contains(., "Accept") or contains(., "accept")]')
        accept_button.click()
        print("Accepted cookies")
        time.sleep(2)
    except:
        print("No cookie consent popup")
    
    # Search for real estate
    search_query = f"{property_type} in {location}"
    search_box = driver.find_element(By.ID, "searchboxinput")
    search_box.send_keys(search_query)
    search_box.send_keys(Keys.ENTER)
    time.sleep(5)


def scroll_results(driver, max_scrolls: int = 15, scroll_pause: int = 2):
    """Scroll through results to load more listings"""
    try:
        scrollable = driver.find_element(By.CSS_SELECTOR, 'div[role="feed"]')
        
        for i in range(max_scrolls):
            driver.execute_script('arguments[0].scrollTop = arguments[0].scrollHeight', scrollable)
            print(f"Scroll {i+1}/{max_scrolls}")
            time.sleep(scroll_pause)
            
            # Check if we've reached the end
            try:
                end_message = driver.find_element(By.XPATH, '//span[contains(text(), "reached the end")]')
                print("Reached end of results")
                break
            except:
                continue
    except Exception as e:
        print(f"Error scrolling: {e}")


def clean_website_url(url):
    """Clean website URL - mark Google ad URLs as N/A since they don't expose real URLs"""
    if not url or url == "N/A":
        return "N/A"
    
    # If it's a Google ad/tracking URL, mark as N/A
    # These are sponsored listings that don't expose the actual website URL
    if any(x in url.lower() for x in ['google.com/aclk', 'google.com/url', 'gclid=', 'googleadservices']):
        return "N/A"
    
    return url.strip()


def extract_email_from_text(text):
    """Extract email address from text using regex"""
    email_pattern = r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'
    emails = re.findall(email_pattern, text)
    return emails[0] if emails else "N/A"


def extract_phone_from_text(text):
    """Extract phone number from text using multiple patterns"""
    phone_patterns = [
        r'\+91[\s\-]?\d{5}[\s\-]?\d{5}',  # +91 12345 67890
        r'\+91[\s\-]?\d{10}',              # +91 1234567890
        r'\+\d{1,3}[\s\-]?\d{6,}',        # International
        r'\d{5}[\s\-]\d{5}',               # 12345 67890
        r'\d{10}',                          # 1234567890
        r'\(\d{3}\)[\s\-]?\d{3}[\s\-]?\d{4}',  # (123) 456-7890
    ]
    
    for pattern in phone_patterns:
        phone = re.search(pattern, text)
        if phone:
            return phone.group(0).strip()
    return "N/A"


def extract_listing_data(driver):
    """Extract real estate data from listings by clicking once"""
    try:
        # Wait for results to load
        time.sleep(3)
        
        # Find all listing links
        links = driver.find_elements(By.CSS_SELECTOR, "a.hfpxzc")
        
        print(f"Found {len(links)} listings to process\n")
        
        data = []
        processed_names = set()
        
        for idx in range(len(links)):
            try:
                # Re-find links to avoid stale elements
                links = driver.find_elements(By.CSS_SELECTOR, "a.hfpxzc")
                if idx >= len(links):
                    break
                
                link = links[idx]
                
                listing = {}
                
                print(f"Processing {idx+1}/{len(links)}")
                
                # Scroll the link into view
                driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", link)
                time.sleep(0.5)
                
                # Click the listing to open detail panel
                try:
                    link.click()
                except:
                    driver.execute_script("arguments[0].click();", link)
                
                # Wait for detail panel to load
                time.sleep(3)
                
                # Extract Business Name
                try:
                    name_el = WebDriverWait(driver, 5).until(
                        EC.presence_of_element_located((By.CSS_SELECTOR, "h1.DUwDvf"))
                    )
                    listing['name'] = name_el.text
                except:
                    try:
                        name_el = driver.find_element(By.XPATH, '//h1[contains(@class, "DUwDvf") or contains(@class, "fontHeadlineLarge")]')
                        listing['name'] = name_el.text
                    except:
                        listing['name'] = "N/A"
                
                # Skip duplicates
                if listing['name'] in processed_names or listing['name'] == "N/A":
                    continue
                
                processed_names.add(listing['name'])
                print(f"  Name: {listing['name']}")
                
                # Extract Rating
                try:
                    rating_el = driver.find_element(By.XPATH, '//div[contains(@class, "F7nice")]//span[@aria-hidden="true"]')
                    listing['rating'] = rating_el.text
                except:
                    listing['rating'] = "N/A"
                
                # Extract Reviews
                try:
                    reviews_el = driver.find_element(By.XPATH, '//div[contains(@class, "F7nice")]//span[contains(text(), "reviews") or contains(text(), "(")]')
                    reviews_text = reviews_el.text
                    match = re.search(r'([\d,]+)', reviews_text)
                    listing['reviews'] = match.group(1).replace(",", "") if match else "N/A"
                except:
                    listing['reviews'] = "N/A"
                
                # Extract Category
                try:
                    category_el = driver.find_element(By.XPATH, '//button[contains(@class, "DkEaL")]')
                    listing['category'] = category_el.text
                except:
                    listing['category'] = "N/A"
                
                # Extract Phone - from overview panel
                listing['phone'] = "N/A"
                try:
                    # Look for phone button in the action buttons
                    phone_button = driver.find_element(By.XPATH, '//button[contains(@data-item-id, "phone") or contains(@aria-label, "Phone")]')
                    phone_aria = phone_button.get_attribute('aria-label')
                    if phone_aria:
                        phone_text = phone_aria.replace('Phone:', '').replace('Copy phone number', '').strip()
                        listing['phone'] = phone_text if phone_text else "N/A"
                    
                    # If still N/A, get text from button
                    if listing['phone'] == "N/A":
                        phone_text = phone_button.text.strip()
                        if phone_text and len(phone_text) > 5:
                            listing['phone'] = phone_text
                except:
                    try:
                        # Alternative: search in the info section
                        info_section = driver.find_element(By.CSS_SELECTOR, 'div[role="main"]')
                        info_text = info_section.text
                        listing['phone'] = extract_phone_from_text(info_text)
                    except:
                        pass
                
                # Extract Website - Check if visible and displayed
                listing['website'] = "N/A"
                try:
                    # Get all website links
                    website_links = driver.find_elements(By.XPATH, '//a[@data-item-id="authority"]')
                    
                    # Find the one that is actually displayed (visible on screen)
                    for wlink in website_links:
                        if wlink.is_displayed():
                            href = wlink.get_attribute('href')
                            if href and href.strip():
                                listing['website'] = clean_website_url(href.strip())
                                break
                except:
                    pass
                
                # Extract Email - from overview panel text
                listing['email'] = "N/A"
                try:
                    overview_panel = driver.find_element(By.CSS_SELECTOR, 'div[role="main"]')
                    panel_text = overview_panel.text
                    listing['email'] = extract_email_from_text(panel_text)
                except:
                    pass
                
                # Extract Address
                listing['address'] = "N/A"
                try:
                    address_button = driver.find_element(By.XPATH, '//button[@data-item-id="address"]')
                    address_aria = address_button.get_attribute('aria-label')
                    if address_aria:
                        listing['address'] = address_aria.replace('Address:', '').replace('Copy address', '').strip()
                    else:
                        listing['address'] = address_button.text.strip()
                except:
                    try:
                        address_div = driver.find_element(By.XPATH, '//div[contains(@class, "rogA2c") or contains(@class, "Io6YTe")]')
                        listing['address'] = address_div.text.strip()
                    except:
                        pass
                
                # Get Google Maps URL
                listing['google_maps_url'] = driver.current_url
                
                # Add to data
                data.append(listing)
                
                print(f"  ✓ Phone: {listing['phone']}")
                print(f"  ✓ Email: {listing['email']}")
                print(f"  ✓ Website: {listing['website']}")
                print(f"  ✓ Category: {listing['category']}\n")
                
            except Exception as e:
                print(f"  ✗ Error processing listing {idx+1}: {e}\n")
                continue
        
        return data
    
    except Exception as e:
        print(f"Error extracting data: {e}")
        return []


def save_to_excel(data, filename="real_estate_listings.xlsx"):
    """Save scraped data to Excel with separate sheets for with/without websites"""
    if data:
        # Create main dataframe
        df = pd.DataFrame(data)
        
        # More robust website filtering
        def has_website(value):
            if pd.isna(value):
                return False
            if not isinstance(value, str):
                return False
            value_clean = str(value).strip()
            if value_clean == "" or value_clean.upper() == "N/A":
                return False
            return True
        
        # Apply the filter
        df['has_website'] = df['website'].apply(has_website)
        
        # Split based on has_website flag
        df_with_website = df[df['has_website'] == True].drop('has_website', axis=1).reset_index(drop=True)
        df_without_website = df[df['has_website'] == False].drop('has_website', axis=1).reset_index(drop=True)
        
        # Create Excel writer object
        with pd.ExcelWriter(filename, engine='openpyxl') as writer:
            # Write to Sheet1 - With Website
            df_with_website.to_excel(writer, sheet_name='With Website', index=False)
            
            # Write to Sheet2 - Without Website
            df_without_website.to_excel(writer, sheet_name='Without Website', index=False)
        
        print(f"\n{'='*60}")
        print(f"✓ Saved to {filename}")
        print(f"{'='*60}")
        print(f"📊 Sheet 1 'With Website': {len(df_with_website)} listings")
        print(f"   - With Phone: {len(df_with_website[df_with_website['phone'] != 'N/A'])}")
        print(f"   - With Email: {len(df_with_website[df_with_website['email'] != 'N/A'])}")
        print(f"\n📊 Sheet 2 'Without Website': {len(df_without_website)} listings")
        print(f"   - With Phone: {len(df_without_website[df_without_website['phone'] != 'N/A'])}")
        print(f"   - With Email: {len(df_without_website[df_without_website['email'] != 'N/A'])}")
        print(f"{'='*60}")
        print(f"Total Listings: {len(df)}")
        print(f"Total with Phone: {len(df[df['phone'] != 'N/A'])}")
        print(f"Total with Email: {len(df[df['email'] != 'N/A'])}")
        print(f"Total with Website: {len(df_with_website)}")
        print(f"Total without Website: {len(df_without_website)}")
    else:
        print("No data to save")


def main():
    # Configuration
    location = "kerala"
    property_type = "cbse schools"
    max_scrolls = 1000  # Adjust as needed
    
    print(f"Starting scraper for: {property_type} {location}")
    print(f"{'='*60}\n")
    
    driver = init_driver()
    
    try:
        # Search for real estate
        search_real_estate(driver, location, property_type)
        
        # Scroll to load more results
        scroll_results(driver, max_scrolls=max_scrolls)
        
        # Extract data
        print("\nExtracting listing data...")
        print(f"{'='*60}\n")
        data = extract_listing_data(driver)
        
        print(f"\n{'='*60}")
        print(f"Extraction Complete! Found {len(data)} listings")
        print(f"{'='*60}\n")
        
        # Save to Excel with separate sheets
        save_to_excel(data, filename=f"{property_type}_{location.lower().replace(' ', '_')}.xlsx")
        
    except Exception as e:
        print(f"Error in main: {e}")
    
    finally:
        driver.quit()
        print("\nBrowser closed")


if __name__ == "__main__":
    main()
