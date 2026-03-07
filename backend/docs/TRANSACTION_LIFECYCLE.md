"""Transaction Lifecycle and Contract Documentation

## Central Principle

**One HTTP request = One database transaction**


## Responsibility Breakdown

### TransactionManager (in app/db/transaction.py)
- Creates sessionmaker with pooling configuration
- Provides session_scope() context manager
- Guarantees session.close() in all paths
- Guarantees session.rollback() on exception
- Logs all database errors for observability

### Dependencies (in app/api/dependencies.py)
- Retrieves TransactionManager from app.state
- Yields session from session_scope()
- Provides ONE session per HTTP request
- All session cleanup happens here

### Application Code (your endpoint handlers)
- Receives session from dependency
- Calls session.add(obj) to register changes
- Calls session.commit() EXPLICITLY to persist
- Handles exceptions - rollback is automatic
- Must NOT call session.close() - dependency handles it

### App Lifespan (in app/main.py)
- Creates TransactionManager on startup
- Calls transaction_manager.shutdown() on shutdown
- Ensures connection pool is properly disposed


## Correct Usage Pattern

```python
from fastapi import Depends
from sqlalchemy.orm import Session
from app.api.dependencies import get_session
from app.db.models import User

@app.post("/users")
def create_user(
    user_data: UserCreate,
    session: Session = Depends(get_session)  # One session per request
) -> dict:
    try:
        user = User(**user_data.dict())
        session.add(user)
        session.commit()  # EXPLICIT - caller is responsible
        return {"ok": True, "user_id": user.id}
    except Exception as e:
        # Rollback happens automatically in finally
        # Don't call session.close() - dependency handles it
        logger.error("Failed to create user: %s", e)
        return {"ok": False, "error": str(e)}
```


## Error Handling Flow

1. Application code raises exception in handler
2. Dependency's session_scope() catches it
3. session.rollback() is called automatically
4. session.close() is called in finally
5. Exception is re-raised to FastAPI
6. FastAPI returns error response


## Connection Pool Configuration

These are set in create_db_engine() in app/db/session.py:

- **pool_pre_ping=True**: Test connections before use (detects dead connections)
- **pool_size=10**: Number of idle connections to maintain
- **max_overflow=20**: Extra connections under load
- **pool_timeout=30**: Seconds to wait for available connection
- **pool_recycle=3600**: Recycle connections after 1 hour (MySQL default)
- **connect_timeout**: Per-connection timeout


## Observability and Logging

The TransactionManager logs:
- Session creation/close at DEBUG level
- Exceptions (rollback) at WARNING level
- Pool shutdown at INFO level
- Pool dispose errors at ERROR level


## Testing Patterns

### Test 1: Successful Operation
```python
def test_user_created(session):
    user = User(name="test")
    session.add(user)
    session.commit()
    assert session.query(User).count() == 1  # Should be persisted
```

### Test 2: Rollback on Error
```python
def test_rollback_on_error(session):
    try:
        user = User(name="test")
        session.add(user)
        raise ValueError("Simulated error")
        session.commit()  # Never reached
    except ValueError:
        pass
    assert session.query(User).count() == 0  # Rolled back
```

### Test 3: No Connection Leaks
```python
def test_no_connection_leak():
    pool = app.state.transaction_manager.engine.pool
    initial_checked_out = pool.checkedout()
    
    # Make request...
    client.get("/some-endpoint")
    
    # Check no connections are left checked out
    final_checked_out = pool.checkedout()
    assert initial_checked_out == final_checked_out
```


## Common Mistakes to Avoid

❌ **DON'T create Session directly:**
```python
from sqlalchemy.orm import Session
session = Session(engine)  # Wrong!
```

✅ **DO use dependency:**
```python
async def handler(session: Session = Depends(get_session)):
```

---

❌ **DON'T forget to commit:**
```python
session.add(obj)
# Missing: session.commit()
return {"status": "ok"}  # Data not persisted!
```

✅ **DO commit explicitly:**
```python
session.add(obj)
session.commit()  # Data is persisted
return {"status": "ok"}
```

---

❌ **DON'T manually close session:**
```python
try:
    # ...use session...
finally:
    session.close()  # Wrong! Dependency does this
```

✅ **DO let dependency handle cleanup:**
```python
# Just use session, dependency handles close in finally
```

---

❌ **DON'T nest sessions:**
```python
def outer(session: Session = Depends(get_session)):
    inner_session = Session(engine)  # Wrong! Don't create another
```

✅ **DO use single session:**
```python
def outer(session: Session = Depends(get_session)):
    # Use the one provided by dependency
```

---

## Migration from Old Pattern

If code was creating sessions directly:

```python
# OLD - DON'T DO THIS
from sqlalchemy.orm import Session
engine = app.state.db_engine
session = Session(engine)
try:
    obj = User(...)
    session.add(obj)
    session.commit()
finally:
    session.close()

# NEW - DO THIS
from fastapi import Depends
from app.api.dependencies import get_session

def handler(session: Session = Depends(get_session)):
    obj = User(...)
    session.add(obj)
    session.commit()
    # Dependency handles: rollback on error, close in finally
```


## Troubleshooting

### Symptom: "Timeout waiting for connection"
- Check pool_size setting is enough for concurrent requests
- Check queries aren't holding connections too long
- Verify pool_recycle isn't too short

### Symptom: "Unexpected EOF from database"
- pool_pre_ping=True should filter these out
- If persisting, check database connectivity
- Check firewall/networking rules

### Symptom: "Transaction already closed"
- Ensure application code calls session.commit() explicitly
- Verify dependency is being used (not creating session directly)

### Symptom: "Connection pool overflow"
- Too many concurrent requests for pool_size
- Check for code creating multiple sessions per request
- Monitor with pool metrics
