#!/bin/bash
# Setup Admin Panel for Alpha Terminal
# Usage: bash backend/scripts/admin_setup.sh

set -e

echo "=========================================="
echo "Alpha Terminal Admin Panel Setup"
echo "=========================================="

# Check if we're in the right directory
if [ ! -f "backend/pyproject.toml" ]; then
    echo "✗ Error: Must run from project root directory"
    exit 1
fi

cd backend

# Check Python
if ! command -v python &> /dev/null; then
    echo "✗ Error: Python not found"
    exit 1
fi

echo "✓ Python found"

# Check database URL
if [ -z "$DATABASE_URL" ]; then
    echo "⚠ Warning: DATABASE_URL not set"
    echo "  Set it before running: export DATABASE_URL='sqlite:///./app.db'"
fi

# Run migrations
echo ""
echo "Running database migrations..."
python -m alembic upgrade head || {
    echo "✗ Alembic migration failed"
    exit 1
}

# Initialize admin panel
echo ""
echo "Initializing admin panel..."
python scripts/admin_init.py || {
    echo "✗ Admin initialization failed"
    exit 1
}

echo ""
echo "=========================================="
echo "Setup Complete!"
echo "=========================================="
echo ""
echo "Next steps:"
echo "1. Start the backend:"
echo "   python -m uvicorn app.main:app --host 127.0.0.1 --port 8000"
echo ""
echo "2. Open in browser:"
echo "   http://localhost:8000/admin"
echo ""
echo "3. Login with the credentials you created"
echo ""
