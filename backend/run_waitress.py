"""
Waitress WSGI Server Runner for Windows
Production-ready server for AURA Backend
"""
import os
import sys
from waitress import serve
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from src.app import create_app

def main():
    """Start the Waitress WSGI server"""
    app = create_app()

    # Get configuration from environment
    host = os.getenv('WAITRESS_HOST', '0.0.0.0')
    port = int(os.getenv('WAITRESS_PORT', 5000))
    threads = int(os.getenv('WAITRESS_THREADS', 4))

    print(f"""
    ============================================================
                      AURA Backend API
                Audit Intelligence Platform
    ============================================================

    Server: Waitress WSGI Server
    Host: {host}
    Port: {port}
    Threads: {threads}
    Environment: {os.getenv('FLASK_ENV', 'production')}

    Server is starting...
    """)

    # Start Waitress server
    serve(
        app,
        host=host,
        port=port,
        threads=threads,
        url_scheme='http',
        channel_timeout=60,
        cleanup_interval=30,
        asyncore_use_poll=True
    )

if __name__ == '__main__':
    main()
