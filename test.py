import os
import json
from pathlib import Path

def find_chrome_extension(extension_id="bbdhfoclddncoaomddgkaaphcnddbpdh"):
    """Tự động tìm extension trong Chrome"""
    
    print(f"🔍 Đang tìm extension: {extension_id}")
    print("="*60)
    
    # Danh sách các đường dẫn có thể
    possible_paths = []
    
    # Windows
    if os.name == 'nt':
        user_home = os.path.expanduser("~")
        base_paths = [
            os.path.join(user_home, "AppData", "Local", "Google", "Chrome", "User Data"),
            os.path.join(user_home, "AppData", "Local", "Chromium", "User Data"),
            os.path.join(user_home, "AppData", "Roaming", "Opera Software", "Opera Stable"),
        ]
    # Mac
    elif os.name == 'posix':
        user_home = os.path.expanduser("~")
        base_paths = [
            os.path.join(user_home, "Library", "Application Support", "Google", "Chrome"),
            os.path.join(user_home, "Library", "Application Support", "Chromium"),
        ]
    
    # Tìm trong tất cả profiles
    found_extensions = []
    
    for base_path in base_paths:
        if not os.path.exists(base_path):
            continue
        
        print(f"📂 Checking: {base_path}")
        
        # Duyệt qua tất cả profiles (Default, Profile 1, Profile 2, ...)
        for item in os.listdir(base_path):
            profile_path = os.path.join(base_path, item)
            
            if not os.path.isdir(profile_path):
                continue
            
            # Kiểm tra folder Extensions
            extensions_path = os.path.join(profile_path, "Extensions", extension_id)
            
            if os.path.exists(extensions_path):
                # Tìm tất cả versions
                versions = [v for v in os.listdir(extensions_path) if os.path.isdir(os.path.join(extensions_path, v))]
                
                for version in versions:
                    full_path = os.path.join(extensions_path, version)
                    
                    # Kiểm tra có manifest.json không
                    manifest_path = os.path.join(full_path, "manifest.json")
                    if os.path.exists(manifest_path):
                        try:
                            with open(manifest_path, 'r', encoding='utf-8') as f:
                                manifest = json.load(f)
                                ext_name = manifest.get('name', 'Unknown')
                                ext_version = manifest.get('version', 'Unknown')
                            
                            found_extensions.append({
                                'path': full_path,
                                'name': ext_name,
                                'version': ext_version,
                                'profile': item
                            })
                        except:
                            pass
    
    # Hiển thị kết quả
    if found_extensions:
        print("\n✅ TÌM THẤY EXTENSION:")
        print("="*60)
        for idx, ext in enumerate(found_extensions, 1):
            print(f"\n[{idx}] {ext['name']}")
            print(f"    Version: {ext['version']}")
            print(f"    Profile: {ext['profile']}")
            print(f"    Path: {ext['path']}")
        
        return found_extensions
    else:
        print("\n❌ KHÔNG TÌM THẤY EXTENSION")
        print("Có thể extension chưa được cài đặt hoặc đang ở profile khác")
        return []


def find_all_chrome_profiles():
    """Tìm tất cả Chrome profiles"""
    
    print("🔍 Đang tìm tất cả Chrome profiles...")
    print("="*60)
    
    if os.name == 'nt':
        user_home = os.path.expanduser("~")
        chrome_data = os.path.join(user_home, "AppData", "Local", "Google", "Chrome", "User Data")
    else:
        user_home = os.path.expanduser("~")
        chrome_data = os.path.join(user_home, "Library", "Application Support", "Google", "Chrome")
    
    if not os.path.exists(chrome_data):
        print("❌ Không tìm thấy Chrome User Data")
        return []
    
    profiles = []
    
    for item in os.listdir(chrome_data):
        profile_path = os.path.join(chrome_data, item)
        
        # Chỉ lấy folders
        if not os.path.isdir(profile_path):
            continue
        
        # Kiểm tra có phải profile không (có folder Extensions)
        if os.path.exists(os.path.join(profile_path, "Extensions")):
            profiles.append({
                'name': item,
                'path': profile_path
            })
    
    if profiles:
        print(f"\n✅ Tìm thấy {len(profiles)} profile(s):")
        for p in profiles:
            print(f"   - {p['name']}")
            print(f"     {p['path']}")
    
    return profiles


def list_all_extensions_in_profile(profile_path):
    """Liệt kê tất cả extensions trong một profile"""
    
    extensions_folder = os.path.join(profile_path, "Extensions")
    
    if not os.path.exists(extensions_folder):
        print(f"❌ Không tìm thấy folder Extensions trong {profile_path}")
        return []
    
    print(f"\n📦 Extensions trong profile:")
    print("="*60)
    
    extensions = []
    
    for ext_id in os.listdir(extensions_folder):
        ext_path = os.path.join(extensions_folder, ext_id)
        
        if not os.path.isdir(ext_path):
            continue
        
        # Lấy version mới nhất
        versions = [v for v in os.listdir(ext_path) if os.path.isdir(os.path.join(ext_path, v))]
        
        if not versions:
            continue
        
        latest_version = sorted(versions)[-1]
        manifest_path = os.path.join(ext_path, latest_version, "manifest.json")
        
        if os.path.exists(manifest_path):
            try:
                with open(manifest_path, 'r', encoding='utf-8') as f:
                    manifest = json.load(f)
                    ext_name = manifest.get('name', 'Unknown')
                    ext_version = manifest.get('version', 'Unknown')
                
                extensions.append({
                    'id': ext_id,
                    'name': ext_name,
                    'version': ext_version,
                    'path': os.path.join(ext_path, latest_version)
                })
                
                print(f"\n📌 {ext_name}")
                print(f"   ID: {ext_id}")
                print(f"   Version: {ext_version}")
                print(f"   Path: {os.path.join(ext_path, latest_version)}")
                
            except Exception as e:
                pass
    
    return extensions


# ======== SỬ DỤNG ========
if __name__ == "__main__":
    print("🔍 CHROME EXTENSION FINDER")
    print("="*60)
    
    # Tìm RektCaptcha
    print("\n1️⃣ TÌM REKTCAPTCHA EXTENSION:")
    rekt_extensions = find_chrome_extension("bbdhfoclddncoaomddgkaaphcnddbpdh")
    
    # Tìm tất cả profiles
    print("\n\n2️⃣ TÌM TẤT CẢ CHROME PROFILES:")
    profiles = find_all_chrome_profiles()
    
    # Nếu muốn xem tất cả extensions trong Default profile
    if profiles:
        print("\n\n3️⃣ LIỆT KÊ TẤT CẢ EXTENSIONS TRONG DEFAULT PROFILE:")
        default_profile = next((p for p in profiles if p['name'] == 'Default'), None)
        
        if default_profile:
            list_all_extensions_in_profile(default_profile['path'])
        else:
            print("❌ Không tìm thấy Default profile")
    
    # Kết luận
    print("\n\n" + "="*60)
    print("📝 KẾT LUẬN:")
    print("="*60)
    
    if rekt_extensions:
        print("✅ RektCaptcha đã được cài đặt!")
        print("\n💡 Để sử dụng với Selenium:")
        print("```python")
        print(f"ext_path = r'{rekt_extensions[0]['path']}'")
        print("chrome_options.add_argument(f'--load-extension={ext_path}')")
        print("```")
    else:
        print("❌ RektCaptcha CHƯA được cài đặt!")
        print("\n📌 Cách khắc phục:")
        print("1. Mở Chrome")
        print("2. Vào: https://chromewebstore.google.com/detail/rektcaptcha-recaptcha-sol/bbdhfoclddncoaomddgkaaphcnddbpdh")
        print("3. Click 'Add to Chrome'")
        print("4. Chạy lại script này")