import requests
import zipfile
import os
import shutil

def download_chrome_extension(extension_id, output_folder="downloaded_extension"):
    """
    Tải Chrome Extension từ Chrome Web Store không cần login
    
    Args:
        extension_id: ID của extension (ví dụ: bbdhfoclddncoaomddgkaaphcnddbpdh)
        output_folder: Thư mục lưu extension
    """
    
    print(f"📥 Đang tải extension: {extension_id}")
    
    # URL để tải extension từ Chrome Web Store
    # Chrome Web Store không cho phép tải trực tiếp, dùng trick này
    crx_url = f"https://clients2.google.com/service/update2/crx?response=redirect&prodversion=98.0&acceptformat=crx2,crx3&x=id%3D{extension_id}%26uc"
    
    try:
        # Tải file CRX
        print("🌐 Đang kết nối đến Chrome Web Store...")
        response = requests.get(crx_url, stream=True, timeout=30)
        
        if response.status_code == 200:
            # Lưu file CRX tạm
            crx_file = f"{extension_id}.crx"
            with open(crx_file, 'wb') as f:
                for chunk in response.iter_content(chunk_size=8192):
                    f.write(chunk)
            
            print(f"✅ Đã tải xong: {crx_file}")
            
            # Giải nén CRX (CRX về cơ bản là ZIP file)
            print(f"📦 Đang giải nén extension...")
            
            # Tạo thư mục output
            if os.path.exists(output_folder):
                shutil.rmtree(output_folder)
            os.makedirs(output_folder)
            
            # CRX file có header đặc biệt, cần bỏ qua
            # Đọc file và tìm magic number của ZIP (PK)
            with open(crx_file, 'rb') as f:
                data = f.read()
                
            # Tìm vị trí bắt đầu của ZIP (magic number: 50 4B 03 04)
            zip_start = data.find(b'PK\x03\x04')
            
            if zip_start != -1:
                # Lưu phần ZIP
                zip_data = data[zip_start:]
                temp_zip = f"{extension_id}.zip"
                
                with open(temp_zip, 'wb') as f:
                    f.write(zip_data)
                
                # Giải nén ZIP
                with zipfile.ZipFile(temp_zip, 'r') as zip_ref:
                    zip_ref.extractall(output_folder)
                
                # Xóa file tạm
                os.remove(temp_zip)
                os.remove(crx_file)
                
                print(f"✅ Giải nén thành công!")
                print(f"📁 Extension đã lưu tại: {os.path.abspath(output_folder)}")
                print(f"\n🎯 Cách sử dụng:")
                print(f"1. Mở Chrome → chrome://extensions/")
                print(f"2. Bật 'Developer mode'")
                print(f"3. Click 'Load unpacked'")
                print(f"4. Chọn folder: {os.path.abspath(output_folder)}")
                
                return output_folder
            else:
                print("❌ Không tìm thấy ZIP data trong CRX file")
                return None
                
        else:
            print(f"❌ Lỗi tải extension: HTTP {response.status_code}")
            return None
            
    except Exception as e:
        print(f"❌ Lỗi: {e}")
        return None


def download_rektcaptcha():
    """Tải RektCaptcha extension"""
    print("="*60)
    print("🤖 TẢI REKTCAPTCHA EXTENSION")
    print("="*60)
    
    extension_id = "bbdhfoclddncoaomddgkaaphcnddbpdh"
    output_folder = "RektCaptcha_Extension"
    
    result = download_chrome_extension(extension_id, output_folder)
    
    if result:
        print("\n" + "="*60)
        print("🎉 HOÀN TẤT!")
        print("="*60)
        
        # Tạo code Python để sử dụng
        print("\n📝 Code để sử dụng trong Python:")
        print(f"""
from selenium import webdriver
from selenium.webdriver.chrome.options import Options

chrome_options = Options()
extension_path = r"{os.path.abspath(result)}"
chrome_options.add_argument(f"--load-extension={{extension_path}}")
chrome_options.add_argument(f"--disable-extensions-except={{extension_path}}")

driver = webdriver.Chrome(options=chrome_options)
driver.get("https://www.google.com")
        """)


# ======== CÁCH SỬ DỤNG NÂNG CAO ========

def download_multiple_extensions():
    """Tải nhiều extension cùng lúc"""
    
    extensions = {
        "RektCaptcha": "bbdhfoclddncoaomddgkaaphcnddbpdh",
        "uBlock Origin": "cjpalhdlnbpafiamejdnhcphjbkeiagm",
        "AdBlock": "gighmmpiobklfepjocnamgkkbiglidom",
    }
    
    print("📥 Tải nhiều extensions...")
    
    for name, ext_id in extensions.items():
        print(f"\n{'='*60}")
        print(f"Đang tải: {name}")
        print(f"{'='*60}")
        download_chrome_extension(ext_id, f"{name}_Extension")


def get_extension_id_from_url(url):
    """Lấy Extension ID từ Chrome Web Store URL"""
    
    # Format: https://chromewebstore.google.com/detail/extension-name/EXTENSION_ID
    
    if "/detail/" in url:
        parts = url.split("/")
        # Tìm phần ID (32 ký tự)
        for part in parts:
            if len(part) == 32 and part.isalnum():
                return part
    
    return None


def download_from_url(url):
    """Tải extension từ Chrome Web Store URL"""
    
    print(f"🔗 URL: {url}")
    
    ext_id = get_extension_id_from_url(url)
    
    if ext_id:
        print(f"✅ Extension ID: {ext_id}")
        return download_chrome_extension(ext_id)
    else:
        print("❌ Không tìm thấy Extension ID trong URL")
        return None


# ======== CHẠY ========
if __name__ == "__main__":
    import sys
    
    print("🔧 CHROME EXTENSION DOWNLOADER")
    print("="*60)
    
    if len(sys.argv) > 1:
        # Nếu có argument, coi như là URL hoặc ID
        input_str = sys.argv[1]
        
        if "chromewebstore.google.com" in input_str:
            # Là URL
            download_from_url(input_str)
        elif len(input_str) == 32:
            # Là Extension ID
            download_chrome_extension(input_str)
        else:
            print("❌ Input không hợp lệ!")
            print("Sử dụng: python script.py <Extension_ID hoặc URL>")
    else:
        # Mặc định tải RektCaptcha
        download_rektcaptcha()
    
    print("\n" + "="*60)
    print("📌 LƯU Ý:")
    print("- Extension đã được giải nén và sẵn sàng sử dụng")
    print("- Không cần cài vào Chrome để dùng với Selenium")
    print("- Chỉ cần load folder vào code Python là xong!")
    print("="*60)