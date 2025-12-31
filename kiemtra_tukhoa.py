import time
import random
import threading
from datetime import datetime
from urllib.parse import urlparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import json
import os
import sys
import webbrowser
import shutil

import tkinter as tk
from tkinter import scrolledtext, messagebox, ttk

# Google Sheets
import gspread
from google.oauth2.service_account import Credentials

# Selenium
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException

def resource_path(relative_path):
    """Lấy đường dẫn chính xác khi chạy exe"""
    try:
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.abspath(".")
    return os.path.join(base_path, relative_path)

SERVICE_ACCOUNT_FILE = resource_path("credentials.json")
CONFIG_FILE = "config.json"

# ======== LƯU VÀ TẢI CẤU HÌNH ========
def save_config(data):
    """Lưu cấu hình vào file"""
    try:
        with open(CONFIG_FILE, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        return True
    except Exception as e:
        print(f"Lỗi lưu config: {e}")
        return False

def load_config():
    """Tải cấu hình từ file"""
    try:
        if os.path.exists(CONFIG_FILE):
            with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
    except Exception as e:
        print(f"Lỗi tải config: {e}")
    return {}

# ======== TÌM REKTCAPTCHA EXTENSION ========
def find_rektcaptcha_extension():
    """Tự động tìm RektCaptcha extension"""
    
    # 1. Tìm trong thư mục dự án (ưu tiên cao nhất)
    project_paths = [
        os.path.join(os.getcwd(), "RektCaptcha_Extension"),
        os.path.join(os.path.dirname(os.path.abspath(__file__)), "RektCaptcha_Extension"),
    ]
    
    for path in project_paths:
        if os.path.exists(path):
            manifest = os.path.join(path, "manifest.json")
            if os.path.exists(manifest):
                print(f"✅ Tìm thấy RektCaptcha trong dự án: {path}")
                return path
    
    # 2. Tìm trong thư mục exe (khi build bằng PyInstaller)
    try:
        exe_ext_path = resource_path("RektCaptcha_Extension")
        if os.path.exists(exe_ext_path):
            manifest = os.path.join(exe_ext_path, "manifest.json")
            if os.path.exists(manifest):
                print(f"✅ Tìm thấy RektCaptcha trong exe: {exe_ext_path}")
                return exe_ext_path
    except:
        pass
    
    # 3. Tìm trong Chrome Extensions folder
    user_home = os.path.expanduser("~")
    chrome_paths = [
        os.path.join(user_home, "AppData", "Local", "Google", "Chrome", "User Data", "Default", "Extensions", "bbdhfoclddncoaomddgkaaphcnddbpdh"),
        os.path.join(user_home, "AppData", "Local", "Google", "Chrome", "User Data", "Profile 1", "Extensions", "bbdhfoclddncoaomddgkaaphcnddbpdh"),
        os.path.join(user_home, "AppData", "Local", "Google", "Chrome", "User Data", "Profile 2", "Extensions", "bbdhfoclddncoaomddgkaaphcnddbpdh"),
    ]
    
    for base_path in chrome_paths:
        if os.path.exists(base_path):
            try:
                versions = [v for v in os.listdir(base_path) if os.path.isdir(os.path.join(base_path, v))]
                if versions:
                    latest_version = sorted(versions)[-1]
                    ext_path = os.path.join(base_path, latest_version)
                    manifest = os.path.join(ext_path, "manifest.json")
                    if os.path.exists(manifest):
                        print(f"✅ Tìm thấy RektCaptcha trong Chrome: {ext_path}")
                        return ext_path
            except:
                continue
    
    print("⚠️ Không tìm thấy RektCaptcha extension")
    return None

# ======== KẾT NỐI GOOGLE SHEET ========
def connect_google_sheet(spreadsheet_id):
    """Kết nối đến Google Sheet"""
    try:
        scopes = ["https://www.googleapis.com/auth/spreadsheets"]
        creds = Credentials.from_service_account_file(SERVICE_ACCOUNT_FILE, scopes=scopes)
        client = gspread.authorize(creds)
        sheet = client.open_by_key(spreadsheet_id).sheet1
        if not sheet.get_all_values():
            sheet.append_row(["Từ khóa", "Trang", "Vị trí", "URL", "Trạng thái", "Thời gian"])
        return sheet
    except Exception as e:
        print(f"Connection error: {e}")
        raise

# ======== GHI KẾT QUẢ LÊN GOOGLE SHEET ========
write_lock = threading.Lock()

def write_single_result(sheet, result, log_func):
    """Ghi kết quả ngay lập tức lên Google Sheet"""
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    keyword = result.get("keyword", "Unknown")
    try:
        row_data = [
            result["keyword"],
            result["page"],
            result["position"],
            result["url"],
            result["status"],
            now,
        ]
        with write_lock:
            sheet.append_row(row_data)
        log_func(f"📤 Đã lưu '{keyword}' lên Sheet")
    except Exception as e:
        log_func(f"❌ Lỗi ghi Sheet '{keyword}': {e}")

# ======== CÀI ĐẶT EXTENSION VÀO PROFILE ========
def install_extension_to_profile(extension_path, user_data_dir, log_func):
    """Cài đặt extension vào Chrome profile để nó xuất hiện trong chrome://extensions/"""
    if not extension_path or not os.path.exists(extension_path):
        return False

    # Import cần thiết
    import base64
    import hashlib

    try:
        # Đọc manifest để lấy extension ID
        manifest_path = os.path.join(extension_path, "manifest.json")
        if not os.path.exists(manifest_path):
            log_func("❌ Không tìm thấy manifest.json")
            return False

        with open(manifest_path, 'r', encoding='utf-8') as f:
            manifest = json.load(f)

        # Tạo extension ID từ manifest key hoặc name
        if 'key' in manifest:
            # Nếu có key, tính toán ID từ key
            key_bytes = base64.b64decode(manifest['key'])
            ext_id = hashlib.sha256(key_bytes).hexdigest()[:32]
        else:
            # Nếu không có key, tạo ID từ name
            name = manifest.get('name', 'rektcaptcha')
            ext_id = hashlib.md5(name.encode()).hexdigest()[:32]

        # Tạo thư mục extensions trong profile
        extensions_dir = os.path.join(user_data_dir, "Default", "Extensions", ext_id)
        version_dir = os.path.join(extensions_dir, "1.0.0_0")  # Version folder

        # Xóa thư mục cũ nếu tồn tại
        if os.path.exists(version_dir):
            shutil.rmtree(version_dir)
        os.makedirs(version_dir, exist_ok=True)

        # Copy toàn bộ extension vào profile
        for item in os.listdir(extension_path):
            src = os.path.join(extension_path, item)
            dst = os.path.join(version_dir, item)
            if os.path.isdir(src):
                shutil.copytree(src, dst, dirs_exist_ok=True)
            else:
                shutil.copy2(src, dst)

        log_func(f"✅ Đã cài đặt RektCaptcha vào profile: {ext_id}")
        log_func("   💡 Extension sẽ xuất hiện trong chrome://extensions/")

        # Tạo file preferences để enable extension
        preferences_dir = os.path.join(user_data_dir, "Default", "Preferences")
        os.makedirs(os.path.dirname(preferences_dir), exist_ok=True)

        # Đọc preferences hiện tại nếu có
        preferences = {}
        if os.path.exists(preferences_dir):
            try:
                with open(preferences_dir, 'r', encoding='utf-8') as f:
                    preferences = json.load(f)
            except:
                pass

        # Enable extension trong preferences
        if 'extensions' not in preferences:
            preferences['extensions'] = {}

        if 'settings' not in preferences['extensions']:
            preferences['extensions']['settings'] = {}

        preferences['extensions']['settings'][ext_id] = {
            "active_permissions": {
                "api": ["activeTab", "storage", "scripting"],
                "manifest_permissions": ["activeTab", "storage", "scripting"]
            },
            "creation_flags": 1,
            "events": [],
            "from_webstore": False,
            "granted_permissions": {
                "api": ["activeTab", "storage", "scripting"],
                "manifest_permissions": ["activeTab", "storage", "scripting"]
            },
            "install_time": str(int(time.time() * 1000)),
            "location": 4,  # Unpacked extension
            "manifest": manifest,
            "path": version_dir,
            "state": 1,  # Enabled
            "was_installed_by_default": False,
            "was_installed_by_oem": False
        }

        # Lưu preferences
        with open(preferences_dir, 'w', encoding='utf-8') as f:
            json.dump(preferences, f, indent=2, ensure_ascii=False)

        return True

    except Exception as e:
        log_func(f"❌ Lỗi cài đặt extension: {e}")
        return False

# ======== TẠO DRIVER VỚI REKTCAPTCHA ========
def create_driver_with_rektcaptcha(extension_path, log_func, headless=False):
    """Tạo Chrome driver với RektCaptcha extension được load trực tiếp"""
    chrome_options = Options()

    # Đường dẫn profile - Tạo unique profile cho mỗi thread để tránh conflict
    user_data_dir = os.path.join(os.getcwd(), "chrome_profile")
    # import uuid
    # profile_id = uuid.uuid4().hex[:8]
    # user_data_dir = os.path.join(os.getcwd(), f"chrome_profile_{profile_id}")
    chrome_options.add_argument(f"--user-data-dir={user_data_dir}")

    # Load extension trực tiếp nếu có
    extension_loaded = False
    if extension_path and os.path.exists(extension_path):
        manifest_path = os.path.join(extension_path, "manifest.json")

        if os.path.exists(manifest_path):
            # Kiểm tra các file quan trọng
            required_files = ['background.js', 'recaptcha.js', 'manifest.json']
            missing_files = [f for f in required_files if not os.path.exists(os.path.join(extension_path, f))]

            if missing_files:
                log_func(f"⚠️ Thiếu files: {', '.join(missing_files)}")
            else:
                # Load extension trực tiếp
                chrome_options.add_argument(f"--load-extension={extension_path}")
                extension_loaded = True
                log_func(f"🤖 RektCaptcha sẽ được load trực tiếp")

                # Kiểm tra models folder
                models_path = os.path.join(extension_path, "models")
                if os.path.exists(models_path):
                    model_files = os.listdir(models_path)
                    log_func(f"   ✓ AI Models: {len(model_files)} files")
        else:
            log_func(f"❌ Không tìm thấy manifest.json: {manifest_path}")
    else:
        log_func("⚠️ RektCaptcha không có - chạy không extension")

    # Cấu hình Chrome options - MỞ TRÌNH DUYỆT BÌNH THƯỜNG
    # KHÔNG dùng headless mode - Extension cần cửa sổ hiển thị
    chrome_options.add_argument("--start-maximized")  # Mở toàn màn hình

    # Tắt các cờ automation để giống Chrome thường
    chrome_options.add_argument("--disable-blink-features=AutomationControlled")
    chrome_options.add_experimental_option("excludeSwitches", ["enable-automation", "enable-logging"])
    chrome_options.add_experimental_option('useAutomationExtension', False)

    user_agents = [
        # ===== Windows Desktop =====
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36",
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
        "Mozilla/5.0 (Windows NT 11.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36",

        # ===== Edge Windows =====
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36 Edg/123.0.0.0",
        "Mozilla/5.0 (Windows NT 11.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36 Edg/124.0.0.0",

        # ===== Firefox Windows =====
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:123.0) Gecko/20100101 Firefox/123.0",
        "Mozilla/5.0 (Windows NT 11.0; Win64; x64; rv:124.0) Gecko/20100101 Firefox/124.0",

        # ===== macOS =====
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 13_5) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36",
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_0) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Safari/605.1.15",

        # ===== Linux =====
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36",
        "Mozilla/5.0 (X11; Ubuntu; Linux x86_64; rv:123.0) Gecko/20100101 Firefox/123.0",

        # ===== Android =====
        "Mozilla/5.0 (Linux; Android 9; Redmi Note 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Mobile Safari/537.36",
        "Mozilla/5.0 (Linux; Android 10; Mi 9T) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Mobile Safari/537.36",
        "Mozilla/5.0 (Linux; Android 11; Samsung Galaxy S21) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Mobile Safari/537.36",
        "Mozilla/5.0 (Linux; Android 13; Xiaomi 13) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Mobile Safari/537.36",

        # ===== iOS =====
        "Mozilla/5.0 (iPhone; CPU iPhone OS 15_6 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/15.6 Mobile/15E148 Safari/604.1",
        "Mozilla/5.0 (iPhone; CPU iPhone OS 16_6 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.6 Mobile/15E148 Safari/604.1",
        "Mozilla/5.0 (iPhone; CPU iPhone OS 17_3 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.3 Mobile/15E148 Safari/604.1",
        "Mozilla/5.0 (iPad; CPU OS 17_3 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.3 Mobile/15E148 Safari/604.1",
    ]


    selected_ua = random.choice(user_agents)
    chrome_options.add_argument(f"user-agent={selected_ua}")

    # Mobile emulation for mobile user agents
    if "Android" in selected_ua or "iPhone" in selected_ua or "iPad" in selected_ua:
        # Set device-specific window sizes and metrics (even smaller sizes)
        if "iPad" in selected_ua:
            window_size = "600,800"
            device_metrics = {"width": 600, "height": 800, "pixelRatio": 2.0}
        elif "iPhone" in selected_ua:
            window_size = "300,533"
            device_metrics = {"width": 300, "height": 533, "pixelRatio": 2.0}
        else:  # Android
            window_size = "300,533"
            device_metrics = {"width": 300, "height": 533, "pixelRatio": 2.0}

        mobile_emulation = {
            "deviceMetrics": device_metrics,
            "userAgent": selected_ua
        }
        chrome_options.add_experimental_option("mobileEmulation", mobile_emulation)
        chrome_options.add_argument(f"--window-size={window_size}")
    else:
        # Desktop window size - smaller resolution
        chrome_options.add_argument("--window-size=540,450")

    prefs = {
        "profile.default_content_setting_values.notifications": 2,
        "profile.default_content_settings.popups": 0,
        "profile.password_manager_enabled": False,
        "credentials_enable_service": False,
        "extensions.ui.developer_mode": True
    }
    chrome_options.add_experimental_option("prefs", prefs)

    try:
        log_func("🌐 Đang khởi động Chrome (có thể mất vài giây)...")
        driver = webdriver.Chrome(options=chrome_options)

        stealth_js = """
        Object.defineProperty(navigator, 'webdriver', {get: () => undefined});
        Object.defineProperty(navigator, 'plugins', {get: () => [1, 2, 3, 4, 5]});
        Object.defineProperty(navigator, 'languages', {get: () => ['vi-VN', 'vi', 'en-US', 'en']});
        window.chrome = {runtime: {}};
        """
        driver.execute_cdp_cmd('Page.addScriptToEvaluateOnNewDocument', {'source': stealth_js})

        log_func("✅ Chrome đã sẵn sàng! Bạn có thể thấy cửa sổ trình duyệt")
        log_func("💡 Extension sẽ tự động hoạt động khi gặp CAPTCHA")

        # Nếu có extension, kiểm tra xem nó đã load chưa
        if extension_loaded:
            try:
                time.sleep(3)  # Đợi extension load
                log_func("🔍 Kiểm tra extension...")

                # Thử vào trang extensions để kiểm tra
                driver.get("chrome://extensions/")
                time.sleep(2)

                # Thử click vào developer mode nếu cần
                try:
                    dev_mode_toggle = driver.find_element(By.ID, "devMode")
                    if not dev_mode_toggle.is_selected():
                        dev_mode_toggle.click()
                        time.sleep(1)
                except:
                    pass

                page_source = driver.page_source.lower()
                if "rektcaptcha" in page_source or "captcha" in page_source:
                    log_func("✅ Extension đã được load và hiển thị!")
                else:
                    log_func("⚠️ Extension có thể đã load nhưng không thấy trong danh sách")
            except Exception as e:
                log_func(f"⚠️ Không thể kiểm tra extension: {str(e)[:50]}")

        return driver
    except Exception as e:
        log_func(f"❌ Lỗi tạo driver: {e}")
        raise

# ======== MÔ PHỎNG HÀNH VI ========
def natural_scroll(driver):
    """Cuộn trang tự nhiên"""
    try:
        for _ in range(random.randint(3, 8)):
            scroll_amount = random.randint(200, 500)
            driver.execute_script(f"window.scrollBy(0, {scroll_amount});")
            time.sleep(random.uniform(0.5, 1.2))
    except:
        pass

def simulate_reading(driver):
    """Giả lập đọc trang"""
    try:
        for _ in range(random.randint(2, 4)):
            x = random.randint(100, 1000)
            y = random.randint(100, 800)
            driver.execute_script(f"""
                var event = new MouseEvent('mousemove', {{
                    'clientX': {x},
                    'clientY': {y},
                    'bubbles': true
                }});
                document.dispatchEvent(event);
            """)
            time.sleep(random.uniform(0.1, 0.3))
    except:
        pass

# ======== KIỂM TRA TỪ KHÓA ========
def check_keyword_position(keyword, domain, num_pages, log_func, pause_checker, extension_path, first_run=False):
    """Kiểm tra vị trí từ khóa trên Google với RektCaptcha"""

    domain = domain.lower().replace("https://", "").replace("http://", "").replace("www.", "").strip()
    driver = create_driver_with_rektcaptcha(extension_path, log_func)
    
    try:
        if first_run:
            log_func("   🌐 Đang thiết lập session...")
            driver.get("https://www.google.com")
            time.sleep(random.uniform(3, 5))
            log_func("   ✅ Session sẵn sàng")
        
        for page in range(num_pages):
            while pause_checker():
                time.sleep(0.5)

            if page > 0:
                delay = random.uniform(4, 8)
                log_func(f"⏳ Chờ {delay:.1f}s trước trang {page + 1}...")
                time.sleep(delay)

            start = page * 10
            search_url = f"https://www.google.com/search?q={keyword}&num=10&start={start}&hl=vi&gl=vn"

            log_func(f"🔎 Trang {page + 1}/{num_pages}: '{keyword}'")

            # Simulate human search behavior
            if page == 0:
                # First page: go to google.com and type search
                driver.get("https://www.google.com")
                time.sleep(random.uniform(2, 4))

                # Find search box and type keyword character by character
                try:
                    search_box = WebDriverWait(driver, 10).until(
                        EC.presence_of_element_located((By.NAME, "q"))
                    )
                    search_box.clear()

                    # Type each character with random delay
                    for char in keyword:
                        search_box.send_keys(char)
                        time.sleep(random.uniform(0.1, 0.3))

                    # Submit search
                    search_box.send_keys(Keys.RETURN)
                    time.sleep(random.uniform(3, 5))

                except Exception as e:
                    log_func(f"❌ Lỗi tìm search box: {str(e)[:50]}")
                    # Fallback to direct URL
                    driver.get(search_url)
                    time.sleep(random.uniform(3, 5))
            else:
                # Subsequent pages: direct URL navigation
                driver.get(search_url)
                time.sleep(random.uniform(3, 5))
            
            page_source = driver.page_source.lower()
            if any(x in page_source for x in ["recaptcha", "captcha", "unusual traffic"]):
                log_func("🤖 Phát hiện CAPTCHA - RektCaptcha đang xử lý...")
                log_func("⏳ Đợi extension giải CAPTCHA (tối đa 60s)...")
                
                captcha_solved = False
                for wait_time in range(30):
                    time.sleep(2)
                    current_source = driver.page_source.lower()
                    
                    if not any(x in current_source for x in ["recaptcha", "captcha"]):
                        log_func("✅ RektCaptcha đã giải thành công!")
                        captcha_solved = True
                        break
                    
                    if wait_time % 5 == 0 and wait_time > 0:
                        log_func(f"   ⏳ Vẫn đang chờ... ({wait_time * 2}s)")
                
                if not captcha_solved:
                    log_func("⚠️ RektCaptcha không giải được - Thử lại sau")
                    driver.quit()
                    return {
                        "keyword": keyword,
                        "page": "-",
                        "position": "-",
                        "url": "-",
                        "status": "CAPTCHA timeout",
                    }
                
                time.sleep(2)
                driver.get(search_url)
                time.sleep(3)
            
            simulate_reading(driver)
            time.sleep(random.uniform(1, 2))
            natural_scroll(driver)
            time.sleep(random.uniform(1, 2))
            
            try:
                WebDriverWait(driver, 10).until(
                    lambda d: len(d.find_elements(By.CSS_SELECTOR, "div.g, div.MjjYud, h3")) > 0
                )
            except TimeoutException:
                log_func(f"⏱️ Timeout trang {page + 1}")
                continue

            time.sleep(random.uniform(1, 2))

            selectors = [
                "div.g a[href^='http']",
                "div.MjjYud a[href^='http']",
                "h3 a[href^='http']",
                "a[data-ved][href^='http']",
                "a[href^='http']:not([href*='google.com']):not([href*='youtube.com']):not([href*='javascript:'])"
            ]

            results = []
            for selector in selectors:
                try:
                    elements = driver.find_elements(By.CSS_SELECTOR, selector)
                    if len(elements) >= 5:
                        results = elements
                        break
                except:
                    continue
            
            if not results:
                log_func(f"❌ Không tìm thấy kết quả trang {page + 1}")
                continue
            
            log_func(f"   ✓ Tìm thấy {len(results)} kết quả")
            
            position = 0
            found_urls = set()
            
            for link in results:
                try:
                    href = link.get_attribute("href")
                    if not href or href in found_urls:
                        continue
                    
                    if any(x in href.lower() for x in ["google.com", "youtube.com", "javascript:", "webcache"]):
                        continue
                    
                    found_urls.add(href)
                    position += 1
                    
                    parsed = urlparse(href)
                    netloc = parsed.netloc.replace("www.", "").lower()
                    domain_check = domain

                    if position <= 5:
                        log_func(f"   [{position}] {netloc}")

                    if domain_check in netloc or netloc in domain_check:
                        driver.quit()
                        log_func(f"🎯 TÌM THẤY! Trang {page + 1}, TOP {position}")
                        return {
                            "keyword": keyword,
                            "page": page + 1,
                            "position": position,
                            "url": href,
                            "status": "Có top",
                        }
                except:
                    continue
            
            time.sleep(random.uniform(2, 4))
                    
    except Exception as e:
        log_func(f"❌ Lỗi '{keyword}': {str(e)[:100]}")
    finally:
        try:
            driver.quit()
        except:
            pass
    
    log_func(f"❌ Không tìm thấy '{domain}' trong {num_pages} trang")
    return {
        "keyword": keyword,
        "page": "-",
        "position": "-",
        "url": "-",
        "status": "Chưa top"
    }

# ======== GIAO DIỆN GUI ========
class KeywordCheckerGUI:
    def __init__(self, master):
        self.master = master
        master.title("🔍 Google Rank Checker + RektCaptcha")
        master.geometry("1400x900")
        master.config(bg="#0F172A")
        
        self.is_loading = False
        self.is_paused = False
        self.is_stopped = False
        self.spinner_chars = ["⠋", "⠙", "⠹", "⠸", "⠼", "⠴", "⠦", "⠧", "⠇", "⠏"]
        self.completed_count = 0
        self.total_count = 0
        self.executor = None
        self.rektcaptcha_path = None
        
        self.headless_var = tk.BooleanVar(value=False)
        self.saved_config = load_config()
        self.build_ui()
        self.load_saved_data()
        
        self.find_extension_on_startup()

    def find_extension_on_startup(self):
        """Tìm RektCaptcha khi khởi động app"""
        self.log("🔍 Đang tìm RektCaptcha extension...")
        
        # Thử các đường dẫn có thể
        possible_paths = [
            # Trong thư mục dự án
            os.path.join(os.getcwd(), "RektCaptcha_Extension"),
            os.path.join(os.path.dirname(os.path.abspath(__file__)), "RektCaptcha_Extension"),
            
            # Trong Chrome (nếu đã cài)
            r'C:\Users\pc\AppData\Local\Google\Chrome\User Data\Default\Extensions\bbdhfoclddncoaomddgkaaphcnddbpdh\0.1.0_0',
        ]
        
        for path in possible_paths:
            if os.path.exists(path):
                manifest = os.path.join(path, "manifest.json")
                if os.path.exists(manifest):
                    self.rektcaptcha_path = path
                    self.log(f"✅ Tìm thấy RektCaptcha: {path}")
                    self.extension_status.config(text="✅ RektCaptcha: Đã tìm thấy", fg="#10B981")
                    
                    # Kiểm tra các files quan trọng
                    models_path = os.path.join(path, "models")
                    if os.path.exists(models_path):
                        model_count = len([f for f in os.listdir(models_path) if f.endswith('.ort')])
                        self.log(f"   ✓ AI Models: {model_count} files")
                    return
        
        # Nếu không tìm thấy, thử tìm tự động
        auto_path = find_rektcaptcha_extension()
        if auto_path:
            self.rektcaptcha_path = auto_path
            self.log(f"✅ Tìm thấy tự động: {auto_path}")
            self.extension_status.config(text="✅ RektCaptcha: Đã tìm thấy", fg="#10B981")
        else:
            self.log("⚠️ Không tìm thấy RektCaptcha - Tool sẽ chạy không có extension")
            self.log("💡 Hãy đặt thư mục 'RektCaptcha_Extension' vào thư mục dự án")
            self.extension_status.config(text="⚠️ RektCaptcha: Chưa tìm thấy", fg="#F59E0B")

    def build_ui(self):
        """Xây dựng giao diện"""
        self.create_header()
        
        content_frame = tk.Frame(self.master, bg="#0F172A")
        content_frame.pack(fill="both", expand=True, padx=20, pady=20)
        
        left_canvas = tk.Canvas(content_frame, bg="#0F172A", highlightthickness=0)
        left_scrollbar = ttk.Scrollbar(content_frame, orient="vertical", command=left_canvas.yview)
        left_scrollable_frame = tk.Frame(left_canvas, bg="#0F172A")
        
        left_scrollable_frame.bind(
            "<Configure>",
            lambda e: left_canvas.configure(scrollregion=left_canvas.bbox("all"))
        )
        
        left_canvas.create_window((0, 0), window=left_scrollable_frame, anchor="nw")
        left_canvas.configure(yscrollcommand=left_scrollbar.set)
        
        left_canvas.pack(side="left", fill="both", padx=(0, 10))
        left_scrollbar.pack(side="left", fill="y")
        left_canvas.configure(width=600)
        
        def _on_mousewheel(event):
            left_canvas.yview_scroll(int(-1*(event.delta/120)), "units")
        left_canvas.bind_all("<MouseWheel>", _on_mousewheel)
        
        self.create_config_cards(left_scrollable_frame)
        
        right_column = tk.Frame(content_frame, bg="#0F172A")
        right_column.pack(side="left", fill="both", expand=True)
        
        self.create_status_cards(right_column)
        self.create_footer()

    def create_header(self):
        """Tạo header"""
        header = tk.Frame(self.master, bg="#1E293B", height=80)
        header.pack(fill="x")
        header.pack_propagate(False)
        
        inner = tk.Frame(header, bg="#1E293B")
        inner.place(relx=0.5, rely=0.5, anchor="center")
        
        tk.Label(inner, text="🤖", font=("Segoe UI", 32), bg="#1E293B").pack(side="left", padx=10)
        
        title_frame = tk.Frame(inner, bg="#1E293B")
        title_frame.pack(side="left")
        
        tk.Label(title_frame, text="Google Rank Checker + RektCaptcha", 
                 font=("Segoe UI", 20, "bold"), bg="#1E293B", fg="#F1F5F9").pack(anchor="w")
        tk.Label(title_frame, text="Tự động giải CAPTCHA | Kiểm tra thứ hạng dễ dàng", 
                 font=("Segoe UI", 11), bg="#1E293B", fg="#10B981").pack(anchor="w")

    def create_config_cards(self, parent):
        """Tạo các card cấu hình"""
        ext_card = self.create_card(parent, "🤖 RektCaptcha Extension")
        
        ext_inner = tk.Frame(ext_card, bg="#1E293B")
        ext_inner.pack(fill="x", padx=15, pady=(0, 12))
        
        self.extension_status = tk.Label(ext_inner, text="🔍 Đang tìm...", 
                                         font=("Segoe UI", 10, "bold"), bg="#1E293B", fg="#64748B")
        self.extension_status.pack(anchor="w", pady=5)
        
        tk.Label(ext_inner, text="💡 Extension sẽ TỰ ĐỘNG giải CAPTCHA khi phát hiện",
                font=("Segoe UI", 9), bg="#1E293B", fg="#10B981", wraplength=550).pack(anchor="w")
        
        sheet_card = self.create_card(parent, "📊 Google Sheet")
        self.sheet_id_entry = self.create_input(sheet_card, "Mã Google Sheet", "1EzrgQ-nfVX8wYREcKS8ic9yS4IQs-z90Wj0Uu2aMHGk")
        
        config_card = self.create_card(parent, "⚙️ Cấu Hình")
        self.domain_entry = self.create_input(config_card, "Tên Miền", "huyenhocviet.com")
        self.page_entry = self.create_input(config_card, "Số Trang (Max: 20)", "10")
        
        thread_frame = tk.Frame(config_card, bg="#1E293B")
        thread_frame.pack(fill="x", padx=15, pady=(0, 12))

        tk.Label(thread_frame, text="Số Luồng (Với RektCaptcha: 3-5 luồng)",
                 font=("Segoe UI", 9), bg="#1E293B", fg="#94A3B8").pack(anchor="w", pady=(0, 5))

        self.thread_entry = tk.Entry(thread_frame, font=("Segoe UI", 10), bd=0, relief="flat",
                                     bg="#0F172A", fg="#F1F5F9", insertbackground="#3B82F6", width=10)
        self.thread_entry.pack(side="left", ipady=8, ipadx=10)
        self.thread_entry.insert(0, "3")

        tk.Label(thread_frame, text="✅ RektCaptcha giúp chạy nhiều luồng an toàn hơn",
                 font=("Segoe UI", 8), bg="#1E293B", fg="#10B981").pack(side="left", padx=10)

        headless_frame = tk.Frame(config_card, bg="#1E293B")
        headless_frame.pack(fill="x", padx=15, pady=(0, 12))

        self.headless_checkbox = tk.Checkbutton(headless_frame, text="Chạy Chrome ẩn (Headless Mode)",
                                                variable=self.headless_var, bg="#1E293B", fg="#F1F5F9",
                                                selectcolor="#0F172A", font=("Segoe UI", 9))
        self.headless_checkbox.pack(anchor="w")

        tk.Label(headless_frame, text="⚠️ Headless có thể ảnh hưởng đến extension",
                 font=("Segoe UI", 8), bg="#1E293B", fg="#F59E0B").pack(anchor="w", pady=(2, 0))

        keywords_card = self.create_card(parent, "📝 Từ Khóa")
        
        header = tk.Frame(keywords_card, bg="#1E293B")
        header.pack(fill="x", padx=15, pady=(0, 8))
        
        self.keyword_count_label = tk.Label(header, text="0 từ khóa", 
                                           font=("Segoe UI", 9), bg="#1E293B", fg="#64748B")
        self.keyword_count_label.pack(side="right")
        
        self.keywords_box = scrolledtext.ScrolledText(keywords_card, font=("Segoe UI", 10), 
                                                     bd=0, relief="flat", bg="#0F172A", 
                                                     fg="#F1F5F9", insertbackground="#3B82F6", height=8)
        self.keywords_box.pack(padx=15, pady=(0, 12), fill="x")
        self.keywords_box.bind("<KeyRelease>", self.count_keywords)
        
        self.create_control_buttons(parent)

    def create_status_cards(self, parent):
        """Tạo các card hiển thị trạng thái"""
        status_card = tk.Frame(parent, bg="#1E293B", bd=0, relief="flat", 
                              highlightthickness=1, highlightbackground="#334155")
        status_card.pack(fill="x", pady=(0, 15))
        
        inner = tk.Frame(status_card, bg="#1E293B")
        inner.pack(fill="x", padx=15, pady=12)
        
        self.spinner_label = tk.Label(inner, text="", font=("Segoe UI", 16), 
                                     bg="#1E293B", fg="#3B82F6")
        self.spinner_label.pack(side="left", padx=(0, 10))
        
        text_frame = tk.Frame(inner, bg="#1E293B")
        text_frame.pack(side="left", fill="x", expand=True)
        
        tk.Label(text_frame, text="Trạng Thái", font=("Segoe UI", 9), 
                 bg="#1E293B", fg="#64748B").pack(anchor="w")
        
        self.status_label = tk.Label(text_frame, text="Sẵn sàng", 
                                    font=("Segoe UI", 11, "bold"), bg="#1E293B", fg="#94A3B8")
        self.status_label.pack(anchor="w")
        
        self.progress_info = tk.Label(inner, text="0/0", font=("Segoe UI", 10, "bold"),
                                     bg="#1E293B", fg="#3B82F6")
        self.progress_info.pack(side="right")
        
        progress_card = tk.Frame(parent, bg="#1E293B", bd=0, relief="flat",
                                highlightthickness=1, highlightbackground="#334155")
        progress_card.pack(fill="x", pady=(0, 15))
        
        style = ttk.Style()
        style.theme_use('default')
        style.configure("Custom.Horizontal.TProgressbar",
                       troughcolor='#0F172A', background='#10B981',
                       bordercolor='#1E293B', thickness=8)
        
        self.progress = ttk.Progressbar(progress_card, mode="determinate", 
                                       style="Custom.Horizontal.TProgressbar")
        self.progress.pack(fill="x", padx=15, pady=12)
        
        results_card = tk.Frame(parent, bg="#1E293B", bd=0, relief="flat",
                               highlightthickness=1, highlightbackground="#334155")
        results_card.pack(fill="both", expand=True)
        
        tk.Label(results_card, text="📊 Nhật Ký Chi Tiết", 
                 font=("Segoe UI", 11, "bold"), bg="#1E293B", fg="#F1F5F9").pack(anchor="w", padx=15, pady=(12, 8))
        
        self.result_box = scrolledtext.ScrolledText(results_card, bd=0, relief="flat",
                                                   font=("Consolas", 9), 
                                                   bg="#0F172A", fg="#E2E8F0")
        self.result_box.pack(padx=15, pady=(0, 12), fill="both", expand=True)

    def create_card(self, parent, title):
        """Tạo card container"""
        card = tk.Frame(parent, bg="#1E293B", bd=0, relief="flat",
                       highlightthickness=1, highlightbackground="#334155")
        card.pack(fill="x", pady=(0, 15))
        
        tk.Label(card, text=title, font=("Segoe UI", 11, "bold"), 
                bg="#1E293B", fg="#F1F5F9").pack(anchor="w", padx=15, pady=(12, 8))
        
        return card

    def create_input(self, parent, label, default=""):
        """Tạo input field"""
        inner = tk.Frame(parent, bg="#1E293B")
        inner.pack(fill="x", padx=15, pady=(0, 12))
        
        tk.Label(inner, text=label, font=("Segoe UI", 9), 
                bg="#1E293B", fg="#94A3B8").pack(anchor="w", pady=(0, 5))
        
        entry = tk.Entry(inner, font=("Segoe UI", 10), bd=0, relief="flat",
                        bg="#0F172A", fg="#F1F5F9", insertbackground="#3B82F6")
        entry.pack(fill="x", ipady=8, ipadx=10)
        if default:
            entry.insert(0, default)
        
        return entry

    def create_control_buttons(self, parent):
        """Tạo các nút điều khiển"""
        card = tk.Frame(parent, bg="#1E293B", bd=0, relief="flat",
                       highlightthickness=1, highlightbackground="#334155")
        card.pack(fill="x", pady=(0, 15))
        
        inner = tk.Frame(card, bg="#1E293B")
        inner.pack(pady=15)
        
        self.start_button = tk.Button(inner, text="▶ BẮT ĐẦU", font=("Segoe UI", 10, "bold"),
                                     bg="#10B981", fg="white", width=12, height=2, relief="flat",
                                     cursor="hand2", command=self.start_check, bd=0)
        self.start_button.pack(side="left", padx=3)
        
        self.pause_button = tk.Button(inner, text="⏸ TẠM DỪNG", font=("Segoe UI", 10, "bold"),
                                     bg="#F59E0B", fg="white", width=12, height=2, relief="flat",
                                     cursor="hand2", command=self.toggle_pause,
                                     state=tk.DISABLED, bd=0)
        self.pause_button.pack(side="left", padx=3)
        
        self.stop_button = tk.Button(inner, text="⏹ DỪNG", font=("Segoe UI", 10, "bold"),
                                    bg="#EF4444", fg="white", width=12, height=2, relief="flat",
                                    cursor="hand2", command=self.stop_check,
                                    state=tk.DISABLED, bd=0)
        self.stop_button.pack(side="left", padx=3)
        
        inner2 = tk.Frame(card, bg="#1E293B")
        inner2.pack(pady=(0, 10))
        
        self.save_config_button = tk.Button(inner2, text="💾 LƯU CẤU HÌNH", 
                                           font=("Segoe UI", 9, "bold"),
                                           bg="#3B82F6", fg="white", width=40, height=1, 
                                           relief="flat", cursor="hand2", 
                                           command=self.save_current_config, bd=0)
        self.save_config_button.pack()
        
        # Nút mở Google Sheet và Chrome
        inner3 = tk.Frame(card, bg="#1E293B")
        inner3.pack(pady=(0, 15))
        
        self.open_sheet_button = tk.Button(inner3, text="📊 MỞ GOOGLE SHEET", 
                                          font=("Segoe UI", 9, "bold"),
                                          bg="#8B5CF6", fg="white", width=19, height=1, 
                                          relief="flat", cursor="hand2", 
                                          command=self.open_google_sheet, bd=0)
        self.open_sheet_button.pack(side="left", padx=3)
        
        self.open_chrome_button = tk.Button(inner3, text="🌐 MỞ CHROME", 
                                           font=("Segoe UI", 9, "bold"),
                                           bg="#EC4899", fg="white", width=19, height=1, 
                                           relief="flat", cursor="hand2", 
                                           command=self.open_chrome, bd=0)
        self.open_chrome_button.pack(side="left", padx=3)

    def create_footer(self):
        """Tạo footer"""
        footer = tk.Frame(self.master, bg="#1E293B", height=35)
        footer.pack(fill="x", side="bottom")
        footer.pack_propagate(False)
        
        tk.Label(footer, text="🤖 RektCaptcha Auto Solver | Google Rank Checker", 
                 font=("Segoe UI", 9), bg="#1E293B", fg="#10B981").pack(pady=8)

    def animate_spinner(self):
        """Animation spinner"""
        def spin():
            while self.is_loading:
                self.spinner_label.config(text=random.choice(self.spinner_chars))
                time.sleep(0.1)
            self.spinner_label.config(text="")
        threading.Thread(target=spin, daemon=True).start()

    def log(self, message):
        """Ghi log"""
        def _log():
            ts = datetime.now().strftime("%H:%M:%S")
            self.result_box.insert(tk.END, f"[{ts}] {message}\n")
            self.result_box.see(tk.END)
        self.master.after(0, _log)

    def count_keywords(self, event=None):
        """Đếm số từ khóa"""
        text = self.keywords_box.get("1.0", tk.END).strip()
        count = len([kw for kw in text.splitlines() if kw.strip()])
        self.keyword_count_label.config(text=f"{count} từ khóa")
    
    def load_saved_data(self):
        """Load dữ liệu đã lưu"""
        if not self.saved_config:
            return
        
        if 'sheet_id' in self.saved_config:
            self.sheet_id_entry.delete(0, tk.END)
            self.sheet_id_entry.insert(0, self.saved_config['sheet_id'])
        
        if 'domain' in self.saved_config:
            self.domain_entry.delete(0, tk.END)
            self.domain_entry.insert(0, self.saved_config['domain'])
        
        if 'num_pages' in self.saved_config:
            self.page_entry.delete(0, tk.END)
            self.page_entry.insert(0, str(self.saved_config['num_pages']))
        
        if 'num_threads' in self.saved_config:
            self.thread_entry.delete(0, tk.END)
            self.thread_entry.insert(0, str(self.saved_config['num_threads']))
        
        self.log("✅ Đã tải cấu hình đã lưu")
    
    def save_current_config(self):
        """Lưu cấu hình hiện tại"""
        keywords_text = self.keywords_box.get("1.0", tk.END).strip()
        config = {
            'sheet_id': self.sheet_id_entry.get().strip(),
            'domain': self.domain_entry.get().strip(),
            'num_pages': self.page_entry.get().strip(),
            'num_threads': self.thread_entry.get().strip(),
            'keywords': keywords_text
        }

        if save_config(config):
            self.log("💾 Đã lưu cấu hình thành công")

    def is_paused_checker(self):
        return self.is_paused
    
    def open_google_sheet(self):
        """Mở Google Sheet trong trình duyệt"""
        sheet_id = self.sheet_id_entry.get().strip()
        if not sheet_id:
            messagebox.showwarning("Thiếu thông tin", "Vui lòng nhập mã Google Sheet!")
            return
        
        url = f"https://docs.google.com/spreadsheets/d/{sheet_id}/edit"
        try:
            webbrowser.open(url)
            self.log(f"📊 Đã mở Google Sheet: {sheet_id}")
        except Exception as e:
            self.log(f"❌ Lỗi mở Sheet: {e}")
            messagebox.showerror("Lỗi", f"Không thể mở Google Sheet: {e}")
    
    def open_chrome(self):
        """Mở Chrome với RektCaptcha extension"""
        if not self.rektcaptcha_path:
            messagebox.showwarning("Thiếu Extension", 
                                 "Không tìm thấy RektCaptcha extension!\n"
                                 "Tool sẽ mở Chrome thường.")
        
        try:
            chrome_options = Options()
            
            if self.rektcaptcha_path and os.path.exists(self.rektcaptcha_path):
                chrome_options.add_argument(f"--load-extension={self.rektcaptcha_path}")
                self.log(f"🤖 Đang mở Chrome với RektCaptcha...")
            else:
                self.log(f"🌐 Đang mở Chrome thường...")
            
            chrome_options.add_argument("--start-maximized")
            chrome_options.add_argument("--disable-blink-features=AutomationControlled")
            chrome_options.add_experimental_option("excludeSwitches", ["enable-automation"])
            
            user_data_dir = os.path.join(os.getcwd(), "chrome_profile")
            chrome_options.add_argument(f"--user-data-dir={user_data_dir}")
            
            driver = webdriver.Chrome(options=chrome_options)
            driver.get("https://www.google.com")
            
            self.log("✅ Chrome đã được mở!")
            self.log("💡 Bạn có thể sử dụng Chrome này để kiểm tra extension")
            messagebox.showinfo("Thành công", 
                              "Chrome đã được mở!\n\n"
                              "💡 Cửa sổ này sẽ tự đóng khi bạn đóng Chrome.")
        except Exception as e:
            self.log(f"❌ Lỗi mở Chrome: {e}")
            messagebox.showerror("Lỗi", f"Không thể mở Chrome: {e}")

    def toggle_pause(self):
        """Chuyển đổi trạng thái tạm dừng"""
        self.is_paused = not self.is_paused
        if self.is_paused:
            self.pause_button.config(text="▶ TIẾP TỤC", bg="#10B981")
            self.status_label.config(text="⏸ Tạm dừng", fg="#F59E0B")
            self.log("⏸️ Đã tạm dừng")
        else:
            self.pause_button.config(text="⏸ TẠM DỪNG", bg="#F59E0B")
            self.status_label.config(text="Đang chạy...", fg="#10B981")
            self.log("▶️ Tiếp tục")

    def stop_check(self):
        """Dừng hoàn toàn"""
        if messagebox.askyesno("Xác Nhận", "Dừng toàn bộ tiến trình?"):
            self.is_stopped = True
            self.is_paused = False
            self.log("⏹️ Đang dừng...")
            
            if self.executor:
                self.executor.shutdown(wait=False, cancel_futures=True)
            
            self.is_loading = False
            self.status_label.config(text="⏹ Đã dừng", fg="#EF4444")
            self.start_button.config(state=tk.NORMAL)
            self.pause_button.config(state=tk.DISABLED)
            self.stop_button.config(state=tk.DISABLED)

    def update_progress(self):
        """Cập nhật thanh tiến trình"""
        def _update():
            self.progress["value"] = self.completed_count
            self.progress_info.config(text=f"{self.completed_count}/{self.total_count}")
        self.master.after(0, _update)

    def start_check(self):
        """Bắt đầu kiểm tra"""
        domain = self.domain_entry.get().strip()
        sheet_id = self.sheet_id_entry.get().strip()
        keywords_text = self.keywords_box.get("1.0", tk.END).strip()
        
        try:
            num_pages = min(int(self.page_entry.get().strip()), 20)
            num_threads = min(int(self.thread_entry.get().strip()), 10)
        except ValueError:
            messagebox.showerror("Lỗi", "Số trang và luồng phải là số nguyên!")
            return

        if not all([domain, sheet_id, keywords_text]):
            messagebox.showwarning("Thiếu Thông Tin", "Vui lòng điền đầy đủ!")
            return

        keywords = [kw.strip() for kw in keywords_text.splitlines() if kw.strip()]
        if not keywords:
            messagebox.showwarning("Lỗi", "Chưa có từ khóa!")
            return
        
        config = {
            'sheet_id': sheet_id,
            'domain': domain,
            'num_pages': num_pages,
            'num_threads': num_threads
        }
        save_config(config)

        estimated_time = (len(keywords) * num_pages * 8) // num_threads
        minutes = estimated_time // 60
        
        rekt_status = "✅ RektCaptcha Active" if self.rektcaptcha_path else "⚠️ Không có RektCaptcha"
        
        if not messagebox.askyesno("Xác Nhận Bắt Đầu", 
            f"🤖 GOOGLE RANK CHECKER + REKTCAPTCHA\n\n"
            f"✓ Từ khóa: {len(keywords)}\n"
            f"✓ Trang/từ khóa: {num_pages}\n"
            f"✓ Số luồng: {num_threads}\n"
            f"✓ {rekt_status}\n"
            f"⏱️ Ước tính: ~{minutes} phút\n\n"
            f"💡 RektCaptcha sẽ TỰ ĐỘNG giải CAPTCHA!\n\n"
            f"Bắt đầu?"):
            return

        self.start_button.config(state=tk.DISABLED)
        self.pause_button.config(state=tk.NORMAL)
        self.stop_button.config(state=tk.NORMAL)
        self.result_box.delete("1.0", tk.END)
        
        self.completed_count = 0
        self.total_count = len(keywords)
        self.progress["value"] = 0
        self.progress["maximum"] = len(keywords)
        self.is_loading = True
        self.is_paused = False
        self.is_stopped = False
        self.status_label.config(text="🤖 RektCaptcha Active", fg="#10B981")
        self.progress_info.config(text=f"0/{self.total_count}")
        
        self.log(f"\n{'='*60}")
        self.log(f"🚀 BẮT ĐẦU - REKTCAPTCHA MODE")
        self.log(f"{'='*60}")
        self.log(f"📊 {len(keywords)} từ khóa | {num_threads} luồng | {num_pages} trang")
        if self.rektcaptcha_path:
            self.log(f"🤖 RektCaptcha: {self.rektcaptcha_path}")
        else:
            self.log(f"⚠️ RektCaptcha: Không có")
        self.log(f"💡 Extension sẽ TỰ ĐỘNG giải CAPTCHA khi phát hiện")
        self.log(f"{'='*60}\n")
        
        self.animate_spinner()

        def run_check():
            try:
                self.log("📊 Kết nối Google Sheet...")
                sheet = connect_google_sheet(sheet_id)
                self.log("✅ Kết nối thành công!\n")
                
                self.executor = ThreadPoolExecutor(max_workers=num_threads)
                
                future_to_keyword = {}
                for idx, kw in enumerate(keywords):
                    is_first = (idx == 0)
                    future = self.executor.submit(
                        check_keyword_position, 
                        kw, domain, num_pages, self.log, self.is_paused_checker,
                        self.rektcaptcha_path, is_first
                    )
                    future_to_keyword[future] = kw
                
                for future in as_completed(future_to_keyword):
                    if self.is_stopped:
                        self.log("⏹️ Hủy các tác vụ còn lại...")
                        break
                    
                    keyword = future_to_keyword[future]
                    try:
                        res = future.result()
                        
                        write_single_result(sheet, res, self.log)
                        
                        if res['status'] == 'Có top':
                            self.log(f"✅ {keyword} → TOP {res['position']} (Trang {res['page']})")
                        elif 'CAPTCHA' in res['status']:
                            self.log(f"🤖 {keyword} → {res['status']}")
                        else:
                            self.log(f"❌ {keyword} → Không tìm thấy")
                        
                        self.completed_count += 1
                        self.update_progress()
                        
                    except Exception as e:
                        if not self.is_stopped:
                            self.log(f"❌ Lỗi '{keyword}': {str(e)[:100]}")
                            self.completed_count += 1
                            self.update_progress()
                
                if not self.is_stopped:
                    self.status_label.config(text="✅ Hoàn thành!", fg="#10B981")
                    self.log(f"\n{'='*60}")
                    self.log(f"🎉 HOÀN TẤT!")
                    self.log(f"📊 Đã kiểm tra: {len(keywords)} từ khóa")
                    self.log(f"💾 Kết quả đã lưu vào Google Sheet")
                    self.log(f"{'='*60}")
                    
            except Exception as e:
                if not self.is_stopped:
                    self.status_label.config(text="❌ Lỗi", fg="#EF4444")
                    self.log(f"❌ Lỗi hệ thống: {e}")
            finally:
                self.is_loading = False
                if self.executor:
                    self.executor.shutdown(wait=False)
                    self.executor = None
                self.start_button.config(state=tk.NORMAL)
                self.pause_button.config(state=tk.DISABLED)
                self.stop_button.config(state=tk.DISABLED)

        threading.Thread(target=run_check, daemon=True).start()

# ======== CHẠY ỨNG DỤNG ========
if __name__ == "__main__":
    root = tk.Tk()
    try:
        root.iconbitmap("icon.ico")
    except:
        pass
    app = KeywordCheckerGUI(root)
    root.mainloop()