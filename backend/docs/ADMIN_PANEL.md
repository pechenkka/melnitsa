"""Admin Panel Implementation Guide.

This document describes the new admin panel for Alpha Terminal.

OVERVIEW
========
The admin panel provides:
- Secure authentication with rate limiting and account lockout
- Role-based access control (RBAC) with granular permissions
- Comprehensive audit logging of all admin actions
- Session management with secure httponly cookies
- TOTP 2FA support (to be enabled after core auth is stable)
- Localhost-only access enforcement
- No external dependencies or cloud services

SECURITY ARCHITECTURE
====================

1. Access Control:
   - Admin panel is LOCALHOST ONLY - requests from non-loopback IPs are rejected
   - Use SSH tunnels for remote administration
   - No exceptions, no whitelisting of remote IPs

2. Authentication:
   - Email + Password login
   - Passwords hashed with Argon2id (default) or bcrypt (migration)
   - Password policy enforced:
     * Minimum 12 characters
     * Uppercase, lowercase, digits, special characters required
     * Rate limiting: max 5 login attempts per minute per IP
     * Account lockout after 5 failed attempts

3. Sessions:
   - Secure httponly cookies (no JavaScript access)
   - SameSite=Strict
   - Cookie path: /admin only
   - Session lifetime: 8 hours (configurable)
   - IP address tracking (logged but not enforced, flexible for mobile)
   - User-Agent tracking for anomaly detection
   - All sessions stored in database

4. Authorization:
   - Role-based access control with granular permissions
   - Built-in roles: Superuser, Editor, Viewer
   - Custom roles can be created
   - Permissions: news.*, leads.*, events.*, subscribers.*, export.*, audit.*, users.*, settings.*

5. Audit Trail:
   - All admin actions logged to audit_logs table
   - Includes: action (create/update/delete), entity, changed fields, IP, User-Agent
   - Query audit logs in /admin/api/audit endpoint
   - Never delete audit records (append-only)

DATABASE MODELS
==============

1. AdminUser (admin_users table):
   - id (primary key)
   - email (unique, indexed)
   - full_name
   - hashed_password (never store plaintext)
   - password_algo (argon2id or bcrypt)
   - password_changed_at
   - is_active (bool) - account active/locked
   - is_superuser (bool) - grants all permissions
   - last_login_at
   - failed_login_attempts (resets on success)
   - totp_secret (if 2FA enabled)
   - totp_enabled (bool)
   - totp_confirmed_at
   - created_at, updated_at
   - roles (many-to-many with AdminRole)

2. AdminRole (admin_roles table):
   - id (primary key)
   - name (unique)
   - description
   - permissions (comma-separated list of permission codes)
   - is_builtin (cannot delete)
   - created_at, updated_at
   - users (many-to-many with AdminUser)

3. AdminSession (admin_sessions table):
   - id (primary key)
   - admin_user_id (foreign key)
   - token_hash (SHA256 hash of token)
   - ip_address (client IP)
   - user_agent
   - created_at
   - last_activity_at
   - expires_at
   - Indexes on: admin_user_id, token_hash, expires_at

4. AuditLog (audit_logs table):
   - Already exists, tracks all changes
   - admin_id references the admin user who made the change

ENVIRONMENT VARIABLES
====================

ADMIN_LOCAL_ONLY=true        # Enforce localhost-only access (default: true)
SESSION_LIFETIME_MINUTES=480 # Session lifetime in minutes (default: 8 hours)

DATABASE SETUP
==============

1. Run Alembic migrations to create new tables:
   alembic upgrade head

2. This creates:
   - admin_users table
   - admin_roles table
   - admin_user_roles join table
   - admin_sessions table

3. Initialize default roles (see admin_init.py script)

INITIALIZATION
==============

After deploying, run the initialization script:
   python backend/scripts/admin_init.py

This will:
- Create built-in roles (Superuser, Editor, Viewer)
- Prompt to create first admin user interactively
- Set strong password requirements
- Output setup verification

API ENDPOINTS
=============

POST /admin/api/login
  Request: { "email": "admin@example.com", "password": "..." }
  Response: { "ok": true, "message": "...", "user": {...} }
  Errors: 403 (non-localhost), 401 (invalid credentials), 429 (rate limited)

POST /admin/api/logout
  Requires: Valid session cookie
  Response: { "ok": true }

GET /admin/api/me
  Requires: Valid session cookie
  Response: { "id": 1, "email": "...", "permissions": [...], ... }

GET /admin/api/status
  Allows: No authentication
  Response: { "admin_available": true, "authenticated": true, "client_ip": "..." }

FUTURE ENDPOINTS (Phase 2)
=========================

News Management:
  GET    /admin/api/news           - List news
  POST   /admin/api/news           - Create news
  GET    /admin/api/news/{id}      - Get news
  PUT    /admin/api/news/{id}      - Update news
  DELETE /admin/api/news/{id}      - Delete news

Leads & Events:
  GET /admin/api/leads             - List leads with filters
  DELETE /admin/api/leads/{id}     - Delete lead
  GET /admin/api/events            - List events
  DELETE /admin/api/events/{id}    - Delete event

Subscribers:
  GET /admin/api/subscribers       - List subscribers
  GET /admin/api/subscribers/export - Export CSV (with permission checks)
  DELETE /admin/api/subscribers/{id} - Delete subscriber

Audit:
  GET /admin/api/audit             - View audit logs (paginated)
  GET /admin/api/audit/export      - Export audit as JSON

TESTING
=======

1. Start the server locally
2. Access admin panel: http://localhost:8000/admin
3. Click "Login" and use test credentials
4. Try operations and verify audit logs

For rate limiting testing:
  # 5 failed attempts in 60 seconds will trigger rate limit
  for i in {1..6}; do
    curl -X POST http://localhost:8000/admin/api/login \\
      -H "Content-Type: application/json" \\
      -d '{"email":"test@example.com","password":"wrong"}'
    echo "Attempt $i"
  done

DEPLOYMENT NOTES
================

CRITICAL: 
- Always set ADMIN_LOCAL_ONLY=true in production
- Require SSH tunnels for remote access
- Never expose /admin endpoints to the internet
- Use host-based firewall rules as defense-in-depth
- Regular security audits of audit_logs table
- Backup database regularly (audit logs are immutable)

SSH Tunnel Example:
  ssh -L 8000:localhost:8000 user@example.com
  Then access: http://localhost:8000/admin

Monitoring:
- Alert on IP mismatch in admin sessions
- Alert on failed_login_attempts > 3
- Alert on is_active=false (locked accounts)
- Monitor session cleanup job
- Review audit_logs regularly for suspicious actions

PASSWORD RESET
==============

If admin forgets password, directly update database:
  1. Connect to database
  2. Hash new password: python -c "from app.security.passwords import hash_password; print(hash_password('NewPassword123!'))"
  3. Update: UPDATE admin_users SET hashed_password='...', failed_login_attempts=0 WHERE email='admin@example.com'
  4. Login with new password
  5. Audit this change manually in code/documentation

PHASE 1 CHECKLIST
=================
✓ Database models created
✓ Secure session management
✓ Login/logout endpoints
✓ Rate limiting on login
✓ Account lockout (5 failed attempts)
✓ Permission system
✓ Audit logging
✓ Localhost-only enforcement
✓ Status endpoint

PHASE 2 (After Phase 1 is stable)
================================
- News CRUD endpoints
- Leads/Events viewing and filtering
- CSV export with permission checks
- Subscriber management
- Audit log viewing interface
- Admin user management endpoints

PHASE 3 (After Phase 2 stable for 2 weeks)
===========================================
- TOTP 2FA setup and verification
- Admin web UI (HTML interface)
- Settings management endpoints
"""