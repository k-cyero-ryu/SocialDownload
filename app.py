import os
import yt_dlp
import yaml
from flask import Flask, render_template, request, jsonify, send_file, after_this_request
from urllib.parse import urlparse

app = Flask(__name__)

# Configure upload folder
DOWNLOAD_FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'downloads')
os.makedirs(DOWNLOAD_FOLDER, exist_ok=True)

app.config['DOWNLOAD_FOLDER'] = DOWNLOAD_FOLDER

# Load configuration
CONFIG_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'config.yaml')

def load_config():
    """Load configuration from YAML file"""
    try:
        with open(CONFIG_FILE, 'r') as f:
            return yaml.safe_load(f)
    except Exception:
        return {}

config = load_config()

def get_platform(url):
    """Detect the platform from the URL"""
    parsed_url = urlparse(url)
    domain = parsed_url.netloc.lower()
    
    if 'youtube.com' in domain or 'youtu.be' in domain:
        return 'youtube'
    elif 'facebook.com' in domain or 'fb.watch' in domain:
        return 'facebook'
    elif 'twitter.com' in domain or 'x.com' in domain:
        return 'twitter'
    elif 'instagram.com' in domain:
        return 'instagram'
    else:
        return 'unknown'

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/download', methods=['POST'])
def download():
    data = request.get_json()
    url = data.get('url', '').strip()
    
    if not url:
        return jsonify({'success': False, 'error': 'Please enter a URL'})
    
    platform = get_platform(url)
    
    if platform == 'unknown':
        return jsonify({'success': False, 'error': 'Unsupported platform. Supported: YouTube, Facebook, Twitter, Instagram'})
    
    # Get platform-specific credentials from config
    platform_creds = config.get(platform, {})
    username = platform_creds.get('username', '')
    password = platform_creds.get('password', '')
    
    # Get general settings
    settings = config.get('settings', {})
    quality = settings.get('quality', 'best')
    output_template = settings.get('output_template', '%(title)s.%(ext)s')
    browser_cookies = settings.get('browser_cookies', '')
    
    # Configure yt-dlp options
    ydl_opts = {
        'format': quality,
        'outtmpl': os.path.join(DOWNLOAD_FOLDER, output_template),
        'quiet': True,
        'no_warnings': True,
    }
    
    # Add browser cookies if configured (recommended for Instagram/Facebook)
    if browser_cookies:
        ydl_opts['cookies_from_browser'] = browser_cookies
    elif username and password:
        # Fallback to username/password if no browser cookies
        ydl_opts['username'] = username
        ydl_opts['password'] = password
    
    try:
        # Get video info first
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)
            video_title = info.get('title', 'video')
            ext = info.get('ext', 'mp4')
            
            # Download the video
            ydl.download([url])
        
        # Find the downloaded file
        filename = f"{video_title}.{ext}"
        filepath = os.path.join(DOWNLOAD_FOLDER, filename)
        
        # Handle filename with special characters
        if not os.path.exists(filepath):
            # Try to find any matching file
            for f in os.listdir(DOWNLOAD_FOLDER):
                if f.startswith(video_title[:20]) or video_title.startswith(f[:20]):
                    filepath = os.path.join(DOWNLOAD_FOLDER, f)
                    filename = f
                    break
        
        return jsonify({
            'success': True, 
            'message': f'Downloaded successfully from {platform}!',
            'filename': filename,
            'platform': platform
        })
        
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})

@app.route('/get-file/<filename>')
def get_file(filename):
    """Serve the downloaded file"""
    filepath = os.path.join(DOWNLOAD_FOLDER, filename)
    if os.path.exists(filepath):
        @after_this_request
        def remove_file(response):
            try:
                # Optionally delete file after sending
                # os.remove(filepath)
                pass
            except Exception:
                pass
            return response
        return send_file(filepath, as_attachment=True)
    return "File not found", 404

@app.route('/files')
def list_files():
    """List all downloaded files"""
    files = []
    for f in os.listdir(DOWNLOAD_FOLDER):
        filepath = os.path.join(DOWNLOAD_FOLDER, f)
        if os.path.isfile(filepath):
            files.append({
                'name': f,
                'size': os.path.getsize(filepath),
                'path': f
            })
    return jsonify(files)

@app.route('/delete/<filename>', methods=['DELETE'])
def delete_file(filename):
    """Delete a downloaded file"""
    filepath = os.path.join(DOWNLOAD_FOLDER, filename)
    if os.path.exists(filepath):
        os.remove(filepath)
        return jsonify({'success': True})
    return jsonify({'success': False, 'error': 'File not found'})

if __name__ == '__main__':
    app.run(debug=True, port=5000)
