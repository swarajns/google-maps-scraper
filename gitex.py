import time
import json
import csv
import re
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException, WebDriverException, InvalidSessionIdException
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from webdriver_manager.chrome import ChromeDriverManager
import pandas as pd


class GitexExhibitorScraper:
    def __init__(self, headless=True, wait_time=10):
        """
        Complete Gitex Global 2025 Exhibitor Scraper - Single File Version
        Features: Session recovery, automatic ChromeDriver setup, CSV export
        """
        self.wait_time = wait_time
        self.base_url = "https://exhibitors.gitex.com/gitex-global-2025/Exhibitor"
        self.scraped_data = []
        self.headless = headless
        self.setup_driver()
        
    def setup_driver(self):
        """Setup Chrome WebDriver with automatic ChromeDriver management"""
        print("🔧 Setting up Chrome WebDriver...")
        
        chrome_options = Options()
        if self.headless:
            chrome_options.add_argument("--headless")
            print("   Running in headless mode")
        else:
            print("   Running with visible browser")
        
        # Essential Chrome options for stability
        chrome_options.add_argument("--no-sandbox")
        chrome_options.add_argument("--disable-dev-shm-usage")
        chrome_options.add_argument("--disable-blink-features=AutomationControlled")
        chrome_options.add_argument("--disable-extensions")
        chrome_options.add_argument("--disable-gpu")
        chrome_options.add_argument("--disable-web-security")
        chrome_options.add_argument("--allow-running-insecure-content")
        chrome_options.add_argument("--disable-features=VizDisplayCompositor")
        chrome_options.add_experimental_option("excludeSwitches", ["enable-automation"])
        chrome_options.add_experimental_option('useAutomationExtension', False)
        chrome_options.add_argument("--window-size=1920,1080")
        chrome_options.add_argument("--user-agent=Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36")
        
        # Memory and performance optimizations
        chrome_options.add_argument("--max_old_space_size=4096")
        chrome_options.add_argument("--disable-logging")
        chrome_options.add_argument("--disable-background-timer-throttling")
        chrome_options.add_argument("--disable-renderer-backgrounding")
        
        try:
            # Automatically download and setup ChromeDriver
            service = Service(ChromeDriverManager().install())
            self.driver = webdriver.Chrome(service=service, options=chrome_options)
            self.driver.execute_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
            self.wait = WebDriverWait(self.driver, self.wait_time)
            print("✅ ChromeDriver setup successful")
        except Exception as e:
            print(f"❌ ChromeDriver setup failed: {e}")
            raise
    
    def is_session_valid(self):
        """Check if the current browser session is still valid"""
        try:
            self.driver.current_url
            return True
        except (InvalidSessionIdException, WebDriverException):
            return False
        except Exception:
            return False
    
    def recover_session(self):
        """Recover from a crashed browser session"""
        print("🔄 Recovering browser session...")
        try:
            self.driver.quit()
        except:
            pass
        
        time.sleep(2)
        self.setup_driver()
        print("✅ Session recovered successfully")
    
    def safe_get(self, url, max_retries=3):
        """Safely navigate to URL with session recovery"""
        for attempt in range(max_retries):
            try:
                if not self.is_session_valid():
                    print(f"   Session invalid, recovering... (attempt {attempt + 1})")
                    self.recover_session()
                
                self.driver.get(url)
                return True
                
            except (InvalidSessionIdException, WebDriverException) as e:
                print(f"   Session/WebDriver error, recovering... (attempt {attempt + 1})")
                self.recover_session()
                if attempt < max_retries - 1:
                    time.sleep(2)
                    continue
                else:
                    return False
            except Exception as e:
                print(f"   Unexpected error: {str(e)[:100]}... (attempt {attempt + 1})")
                if attempt < max_retries - 1:
                    time.sleep(2)
                    continue
                else:
                    return False
        
        return False
    
    def find_all_exhibitor_links(self, max_scrolls=100):
        """Find all exhibitor profile links with session recovery"""
        print(f"🔍 Loading Gitex exhibitor listing: {self.base_url}")
        
        if not self.safe_get(self.base_url):
            print("❌ Failed to load main page")
            return []
        
        time.sleep(5)
        
        # Handle popups/cookie notices
        try:
            popup_selectors = [
                ".modal-close", ".popup-close", ".close-btn", 
                "[data-dismiss='modal']", ".cookie-accept", ".accept-cookies"
            ]
            for selector in popup_selectors:
                try:
                    close_btn = self.driver.find_element(By.CSS_SELECTOR, selector)
                    close_btn.click()
                    time.sleep(1)
                    print("   Closed popup/cookie notice")
                    break
                except:
                    continue
        except:
            pass
        
        exhibitor_links = set()
        scroll_count = 0
        consecutive_no_change = 0
        
        print("🔄 Scrolling to find all exhibitor profiles...")
        
        while scroll_count < max_scrolls and consecutive_no_change < 5:
            try:
                # Check session validity before each operation
                if not self.is_session_valid():
                    print("   Session lost during scrolling, recovering...")
                    self.recover_session()
                    if not self.safe_get(self.base_url):
                        break
                    time.sleep(3)
                
                # Get current height
                try:
                    current_height = self.driver.execute_script("return document.body.scrollHeight")
                except:
                    print("   Error getting page height, recovering session...")
                    self.recover_session()
                    continue
                
                # Find exhibitor profile links
                profile_link_selectors = [
                    "a[href*='/ExbDetails/']",
                    "a[href*='ExbDetails']"
                ]
                
                new_links_count = 0
                for selector in profile_link_selectors:
                    try:
                        links = self.driver.find_elements(By.CSS_SELECTOR, selector)
                        for link in links:
                            href = link.get_attribute('href')
                            if href and '/ExbDetails/' in href and href not in exhibitor_links:
                                exhibitor_links.add(href)
                                new_links_count += 1
                    except:
                        continue
                
                # Also try XPath approach
                try:
                    xpath_links = self.driver.find_elements(By.XPATH, "//a[contains(@href, '/ExbDetails/')]")
                    for link in xpath_links:
                        href = link.get_attribute('href')
                        if href and href not in exhibitor_links:
                            exhibitor_links.add(href)
                            new_links_count += 1
                except:
                    pass
                
                print(f"   Scroll {scroll_count + 1:2d} - New: {new_links_count:3d} | Total: {len(exhibitor_links):4d}")
                
                if new_links_count == 0:
                    consecutive_no_change += 1
                else:
                    consecutive_no_change = 0
                
                # Scroll down to load more content
                try:
                    self.driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
                    time.sleep(2)
                except:
                    print("   Error scrolling, recovering session...")
                    self.recover_session()
                    continue
                
                # Check if height changed
                try:
                    new_height = self.driver.execute_script("return document.body.scrollHeight")
                    if new_height == current_height:
                        consecutive_no_change += 1
                    else:
                        consecutive_no_change = 0
                except:
                    pass
                
                scroll_count += 1
                
            except Exception as e:
                print(f"   Error during scrolling: {str(e)[:100]}...")
                self.recover_session()
                if not self.safe_get(self.base_url):
                    break
                time.sleep(3)
                continue
        
        print(f"✅ Found {len(exhibitor_links)} total exhibitor profiles")
        return list(exhibitor_links)
    
    def scrape_exhibitor_profile(self, profile_url, max_retries=3):
        """Scrape individual exhibitor profile with session recovery"""
        company_slug = profile_url.split('/')[-1]
        print(f"📄 Scraping: {company_slug}")
        
        for attempt in range(max_retries):
            try:
                if not self.safe_get(profile_url):
                    print(f"   Failed to load profile (attempt {attempt + 1})")
                    continue
                
                time.sleep(3)
                
                # Initialize data structure with all required fields
                exhibitor_data = {
                    'company_name': '',
                    'stand_number': '',
                    'hall_number': '',
                    'country': '',
                    'address': '',
                    'website': '',
                    'description': '',
                    'social_media_links': {},
                    'product_sectors': [],
                    'contact_info': {},
                    'profile_url': profile_url,
                    'company_slug': company_slug
                }
                
                # Extract data from .head_discription div (stand, hall, country)
                try:
                    head_desc = self.driver.find_element(By.CSS_SELECTOR, ".head_discription")
                    head_text = head_desc.text
                    
                    # Extract stand and hall info using regex
                    stand_hall_pattern = r"Stand No - ([^,]+),\s*Hall No - (.+)"
                    stand_match = re.search(stand_hall_pattern, head_text)
                    if stand_match:
                        exhibitor_data['stand_number'] = stand_match.group(1).strip()
                        exhibitor_data['hall_number'] = stand_match.group(2).strip()
                    
                    # Extract country from span with float:left style
                    country_spans = head_desc.find_elements(By.CSS_SELECTOR, "span[style*='float:left']")
                    for span in country_spans:
                        country_text = span.text.strip()
                        if country_text and len(country_text) > 2:
                            exhibitor_data['country'] = country_text
                            break
                except:
                    pass
                
                # Extract social media and website from .social_media_block
                try:
                    social_block = self.driver.find_element(By.CSS_SELECTOR, ".social_media_block")
                    
                    # Extract website from .social_website class
                    try:
                        website_link = social_block.find_element(By.CSS_SELECTOR, ".social_website a")
                        exhibitor_data['website'] = website_link.get_attribute('href')
                    except:
                        pass
                    
                    # Extract social media links using specific CSS classes
                    social_mapping = {
                        '.fb_link': 'facebook',
                        '.twitter_link': 'twitter', 
                        '.linkdin_link': 'linkedin',
                        '.insta_link': 'instagram',
                        '.youtube_link': 'youtube'
                    }
                    
                    for css_class, platform in social_mapping.items():
                        try:
                            social_link = social_block.find_element(By.CSS_SELECTOR, css_class)
                            href = social_link.get_attribute('href')
                            if href:
                                exhibitor_data['social_media_links'][platform] = href
                        except:
                            continue
                except:
                    pass
                
                # Extract company name from page title or heading
                try:
                    title = self.driver.title
                    if title and "Exhibitor List" not in title:
                        exhibitor_data['company_name'] = title.replace(" | Gitex Global 2025", "").strip()
                    
                    # Fallback to h1 tag
                    if not exhibitor_data['company_name']:
                        try:
                            h1_element = self.driver.find_element(By.TAG_NAME, "h1")
                            h1_text = h1_element.text.strip()
                            if h1_text and "Exhibitor" not in h1_text:
                                exhibitor_data['company_name'] = h1_text
                        except:
                            pass
                    
                    # Final fallback: clean up company slug
                    if not exhibitor_data['company_name']:
                        exhibitor_data['company_name'] = self.clean_company_name(company_slug)
                except:
                    exhibitor_data['company_name'] = self.clean_company_name(company_slug)
                
                # Extract company description
                try:
                    body_text = self.driver.find_element(By.TAG_NAME, "body").text
                    lines = body_text.split('\n')
                    
                    # Filter out header/navigation content and extract description
                    description_lines = []
                    skip_keywords = ["Stand No", "Hall No", "Find us on", "VISIT WEBSITE", "Exhibitor List", "Country"]
                    
                    collecting_description = False
                    for line in lines:
                        line = line.strip()
                        if not line or len(line) < 10:
                            continue
                            
                        # Skip header/navigation content
                        if any(keyword in line for keyword in skip_keywords):
                            continue
                            
                        # Start collecting after country line
                        if line == exhibitor_data.get('country', ''):
                            collecting_description = True
                            continue
                        
                        # Collect description content
                        if collecting_description and len(line) > 20:
                            description_lines.append(line)
                            
                        # Stop at contact info or after 3 lines
                        if "Contact" in line or len(description_lines) >= 3:
                            break
                    
                    description_text = ' '.join(description_lines[:3])
                    exhibitor_data['description'] = description_text[:1000] if description_text else ""
                except:
                    pass
                
                # Extract contact information (email and phone)
                try:
                    page_text = self.driver.find_element(By.TAG_NAME, "body").text
                    
                    # Extract email addresses
                    email_pattern = r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'
                    emails = re.findall(email_pattern, page_text)
                    if emails:
                        for email in emails:
                            if 'gitex.com' not in email.lower():
                                exhibitor_data['contact_info']['email'] = email
                                break
                    
                    # Extract phone numbers
                    phone_links = self.driver.find_elements(By.CSS_SELECTOR, "a[href^='tel:']")
                    if phone_links:
                        phone = phone_links[0].get_attribute('href').replace('tel:', '')
                        exhibitor_data['contact_info']['phone'] = phone
                    else:
                        # Look for phone patterns in text
                        phone_pattern = r'[\+]?[\d\s\-\(\)]{10,20}'
                        phones = re.findall(phone_pattern, page_text)
                        for phone in phones:
                            clean_phone = re.sub(r'[^\d\+]', '', phone)
                            if 7 <= len(clean_phone) <= 15:
                                exhibitor_data['contact_info']['phone'] = phone.strip()
                                break
                except:
                    pass
                
                # Determine product sectors using keyword analysis
                try:
                    text_to_analyze = f"{exhibitor_data.get('description', '')} {exhibitor_data.get('company_name', '')}".lower()
                    
                    # Technology sector keywords
                    sector_keywords = {
                        'Software Development': ['software', 'application', 'platform', 'development', 'app', 'programming'],
                        'Cloud Computing': ['cloud', 'saas', 'infrastructure', 'aws', 'azure', 'hosting', 'server'],
                        'Cybersecurity': ['security', 'cybersecurity', 'protection', 'firewall', 'antivirus', 'encryption'],
                        'Artificial Intelligence': ['ai', 'artificial intelligence', 'machine learning', 'ml', 'neural', 'deep learning'],
                        'IoT': ['iot', 'internet of things', 'sensors', 'connected devices', 'smart devices'],
                        'Telecommunications': ['telecom', 'network', 'connectivity', '5g', 'communication', 'wireless'],
                        'Fintech': ['fintech', 'payment', 'banking', 'finance', 'cryptocurrency', 'blockchain'],
                        'EdTech': ['education', 'learning', 'training', 'classroom', 'e-learning', 'educational'],
                        'Healthcare Tech': ['healthcare', 'medical', 'health', 'hospital', 'patient', 'clinic'],
                        'E-commerce': ['ecommerce', 'e-commerce', 'retail', 'shopping', 'marketplace', 'online store'],
                        'Data Analytics': ['analytics', 'data', 'business intelligence', 'reporting', 'insights'],
                        'Mobile Technology': ['mobile', 'android', 'ios', 'smartphone', 'tablet', 'mobile app']
                    }
                    
                    detected_sectors = []
                    for sector, keywords in sector_keywords.items():
                        if any(keyword in text_to_analyze for keyword in keywords):
                            detected_sectors.append(sector)
                    
                    exhibitor_data['product_sectors'] = detected_sectors[:5]  # Limit to top 5 sectors
                except:
                    pass
                
                return exhibitor_data
                
            except (InvalidSessionIdException, WebDriverException) as e:
                print(f"   Session/WebDriver error during scraping (attempt {attempt + 1})")
                self.recover_session()
                continue
            except Exception as e:
                print(f"   Error during scraping (attempt {attempt + 1}): {str(e)[:100]}...")
                if attempt < max_retries - 1:
                    time.sleep(2)
                    continue
                else:
                    break
        
        print(f"❌ Failed to scrape {profile_url} after {max_retries} attempts")
        return None
    
    def clean_company_name(self, slug):
        """Convert URL slug to proper company name"""
        name = slug.replace('-', ' ')
        
        # Handle numbers at the beginning
        if re.match(r'^\d+', name):
            name = re.sub(r'^(\d+)', r'\1 ', name)
        
        # Title case each word, but handle common small words
        words = []
        for word in name.split():
            if word.lower() in ['by', 'and', 'or', 'the', 'a', 'an', 'of', 'in', 'on', 'at', 'to', 'for']:
                words.append(word.lower())
            else:
                words.append(word.capitalize())
        
        return ' '.join(words)
    
    def save_data_to_csv(self, filename_base="gitex_global_2025_exhibitors"):
        """Save scraped data to CSV file with proper formatting"""
        if not self.scraped_data:
            print("❌ No data to save")
            return None
        
        timestamp = time.strftime("%Y%m%d_%H%M%S")
        csv_filename = f"{filename_base}_{timestamp}.csv"
        
        try:
            # Prepare CSV data with clean formatting
            csv_data = []
            for item in self.scraped_data:
                csv_row = {
                    'Company_Name': str(item.get('company_name', '')).strip(),
                    'Stand_Number': str(item.get('stand_number', '')).strip(),
                    'Hall_Number': str(item.get('hall_number', '')).strip(),
                    'Country': str(item.get('country', '')).strip(),
                    'Address': str(item.get('address', '')).strip(),
                    'Website': str(item.get('website', '')).strip(),
                    'Description': str(item.get('description', '')).strip(),
                    'Product_Sectors': ' | '.join(item.get('product_sectors', [])),
                    'Facebook': item.get('social_media_links', {}).get('facebook', ''),
                    'Twitter': item.get('social_media_links', {}).get('twitter', ''),
                    'LinkedIn': item.get('social_media_links', {}).get('linkedin', ''),
                    'Instagram': item.get('social_media_links', {}).get('instagram', ''),
                    'YouTube': item.get('social_media_links', {}).get('youtube', ''),
                    'Email': item.get('contact_info', {}).get('email', ''),
                    'Phone': item.get('contact_info', {}).get('phone', ''),
                    'Profile_URL': str(item.get('profile_url', '')).strip(),
                    'Company_Slug': str(item.get('company_slug', '')).strip()
                }
                csv_data.append(csv_row)
            
            # Save using pandas for better CSV handling
            df = pd.DataFrame(csv_data)
            df.to_csv(csv_filename, index=False, encoding='utf-8')
            
            print(f"💾 CSV saved: {csv_filename}")
            print(f"   📊 {len(csv_data)} rows × {len(csv_data[0])} columns")
            
            return csv_filename
            
        except Exception as e:
            print(f"❌ Error saving CSV: {e}")
            return None
    
    def save_data_to_json(self, filename_base="gitex_global_2025_exhibitors"):
        """Save scraped data to JSON file"""
        if not self.scraped_data:
            return None
        
        timestamp = time.strftime("%Y%m%d_%H%M%S")
        json_filename = f"{filename_base}_{timestamp}.json"
        
        try:
            with open(json_filename, 'w', encoding='utf-8') as f:
                json.dump(self.scraped_data, f, ensure_ascii=False, indent=2)
            print(f"💾 JSON saved: {json_filename}")
            return json_filename
        except Exception as e:
            print(f"❌ Error saving JSON: {e}")
            return None
    
    def save_data_to_files(self, filename_base="gitex_global_2025_exhibitors"):
        """Save data to both CSV and JSON with comprehensive summary"""
        if not self.scraped_data:
            print("❌ No data to save")
            return
        
        print("\n💾 Saving scraped data...")
        
        # Save CSV (main export format)
        csv_file = self.save_data_to_csv(filename_base)
        
        # Save JSON (backup with full structure)
        json_file = self.save_data_to_json(filename_base)
        
        # Print detailed summary statistics
        print(f"\n📊 DETAILED SCRAPING SUMMARY:")
        print("=" * 50)
        print(f"Total Companies Scraped: {len(self.scraped_data):,}")
        print(f"With Company Names: {sum(1 for item in self.scraped_data if item.get('company_name')):,}")
        print(f"With Websites: {sum(1 for item in self.scraped_data if item.get('website')):,}")
        print(f"With Social Media: {sum(1 for item in self.scraped_data if item.get('social_media_links')):,}")
        print(f"With Stand Numbers: {sum(1 for item in self.scraped_data if item.get('stand_number')):,}")
        print(f"With Descriptions: {sum(1 for item in self.scraped_data if item.get('description')):,}")
        print(f"With Product Sectors: {sum(1 for item in self.scraped_data if item.get('product_sectors')):,}")
        print(f"With Contact Info: {sum(1 for item in self.scraped_data if item.get('contact_info')):,}")
        
        # Show top countries
        countries = [item.get('country', 'Unknown') for item in self.scraped_data if item.get('country')]
        if countries:
            from collections import Counter
            top_countries = Counter(countries).most_common(5)
            print(f"\nTop 5 Countries:")
            for country, count in top_countries:
                print(f"  {country}: {count:,}")
        
        # Show top product sectors
        all_sectors = []
        for item in self.scraped_data:
            all_sectors.extend(item.get('product_sectors', []))
        if all_sectors:
            from collections import Counter
            top_sectors = Counter(all_sectors).most_common(5)
            print(f"\nTop 5 Product Sectors:")
            for sector, count in top_sectors:
                print(f"  {sector}: {count:,}")
        
        print("\n✅ Data export completed successfully!")
    
    def run_scraper(self, max_profiles=None, start_from=0, save_interval=25):
        """Run the complete scraping process"""
        try:
            print("🎪 GITEX GLOBAL 2025 EXHIBITOR SCRAPER")
            print("🛡️  Complete single-file version with session recovery")
            print("=" * 60)
            
            # Phase 1: Find all exhibitor profile URLs
            print("\n🔍 Phase 1: Finding all exhibitor profiles...")
            profile_urls = self.find_all_exhibitor_links()
            
            if not profile_urls:
                print("❌ No exhibitor profiles found!")
                print("💡 Check your internet connection and try again")
                return
                
            print(f"✅ Found {len(profile_urls):,} exhibitor profiles")
            
            # Apply user filters
            original_count = len(profile_urls)
            if start_from > 0:
                profile_urls = profile_urls[start_from:]
                print(f"⏭️  Starting from profile #{start_from + 1:,}")
            
            if max_profiles:
                profile_urls = profile_urls[:max_profiles]
                print(f"🎯 Limited to {max_profiles:,} profiles")
            
            print(f"📋 Total profiles to process: {len(profile_urls):,}")
            
            # Phase 2: Scrape each individual profile
            print(f"\n🔄 Phase 2: Scraping individual profiles...")
            successful_scrapes = 0
            failed_scrapes = 0
            
            for i, profile_url in enumerate(profile_urls, 1):
                try:
                    print(f"\n[{i:3d}/{len(profile_urls)}] Processing profile...")
                    
                    exhibitor_data = self.scrape_exhibitor_profile(profile_url)
                    
                    if exhibitor_data and exhibitor_data.get('company_name'):
                        self.scraped_data.append(exhibitor_data)
                        successful_scrapes += 1
                        
                        # Show success with key information
                        company = exhibitor_data['company_name'][:35]
                        country = exhibitor_data.get('country', 'Unknown')[:15]
                        stand = exhibitor_data.get('stand_number', 'No Stand')[:10]
                        print(f"✅ {company:<35} | {country:<15} | {stand}")
                        
                    else:
                        failed_scrapes += 1
                        print(f"⚠️  Failed to extract data")
                    
                    # Respectful delay between requests
                    time.sleep(2)
                    
                    # Save progress periodically
                    if i % save_interval == 0:
                        temp_filename = f"gitex_progress_{successful_scrapes}_profiles"
                        self.save_data_to_files(temp_filename)
                        print(f"💾 Progress saved at {i} profiles")
                        
                except KeyboardInterrupt:
                    print("\n⏸️  Scraping interrupted by user")
                    break
                except Exception as e:
                    failed_scrapes += 1
                    print(f"❌ Unexpected error: {str(e)[:50]}...")
                    continue
            
            # Final save and summary
            if self.scraped_data:
                self.save_data_to_files()
                print(f"\n🎉 SCRAPING COMPLETED SUCCESSFULLY!")
                print(f"✅ Successful: {successful_scrapes:,}")
                print(f"❌ Failed: {failed_scrapes:,}")
                if successful_scrapes + failed_scrapes > 0:
                    success_rate = successful_scrapes/(successful_scrapes+failed_scrapes)*100
                    print(f"📊 Success Rate: {success_rate:.1f}%")
            else:
                print("\n❌ No data was successfully scraped")
                print("💡 Check your internet connection and try with headless=False")
            
        except Exception as e:
            print(f"💥 Critical error in main process: {str(e)}")
        finally:
            print("\n🔚 Cleaning up...")
            try:
                self.driver.quit()
                print("✅ Browser closed successfully")
            except:
                pass
            print("Done!")


def main():
    """Main function - Configure your scraping settings here"""
    print("🚀 GITEX GLOBAL 2025 EXHIBITOR SCRAPER")
    print("📁 Complete single-file solution")
    print("=" * 50)
    
    # ========== CONFIGURATION SETTINGS ==========
    HEADLESS_MODE = False       # False = watch browser, True = hidden/faster
    MAX_PROFILES = None          # None = scrape ALL profiles, number = limit
    START_FROM = 0              # Resume from specific profile number
    SAVE_EVERY = 25             # Save progress every N profiles
    # ==========================================
    
    print(f"⚙️  Configuration:")
    print(f"   Headless Mode: {HEADLESS_MODE}")
    print(f"   Max Profiles: {MAX_PROFILES if MAX_PROFILES else 'ALL'}")
    print(f"   Start From: {START_FROM:,}")
    print(f"   Save Interval: {SAVE_EVERY}")
    print()
    
    # Initialize and run the scraper
    scraper = GitexExhibitorScraper(headless=HEADLESS_MODE)
    scraper.run_scraper(
        max_profiles=MAX_PROFILES, 
        start_from=START_FROM,
        save_interval=SAVE_EVERY
    )


if __name__ == "__main__":
    main()
