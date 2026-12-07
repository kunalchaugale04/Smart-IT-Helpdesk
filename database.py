"""Database connection and parameterized query helpers for Smart IT Helpdesk."""

from contextlib import contextmanager
import mysql.connector
from mysql.connector import errorcode

from config import Config


CONNECTION_ERROR_CODES = {
    errorcode.CR_CONNECTION_ERROR,
    errorcode.CR_CONN_HOST_ERROR,
    errorcode.CR_UNKNOWN_HOST,
    errorcode.CR_SERVER_GONE_ERROR,
    errorcode.CR_SERVER_LOST,
    2002,
    2003,
    2006,
    2013,
}


class DatabaseConnectionError(Exception):
    """Raised when the application cannot connect to or query XAMPP MySQL."""


def format_mysql_error(err):
    """Convert a MySQL connector error into a clear, beginner-friendly message."""
    errno = getattr(err, "errno", None)

    if errno in CONNECTION_ERROR_CODES:
        return (
            f"Cannot connect to MySQL server at {Config.DB_HOST}:{Config.DB_PORT}. "
            "Please open XAMPP Control Panel and make sure MySQL is started."
        )
    if errno == errorcode.ER_ACCESS_DENIED_ERROR:
        return (
            f"MySQL access denied for user '{Config.DB_USER}'. "
            "Please check DB_USER and DB_PASSWORD in config.py."
        )
    if errno == errorcode.ER_BAD_DB_ERROR:
        return (
            f"Database '{Config.DB_NAME}' does not exist. "
            "Please import schema.sql through phpMyAdmin first."
        )
    if errno == errorcode.ER_NO_SUCH_TABLE:
        return (
            f"Required tables were not found in '{Config.DB_NAME}'. "
            "Please re-import schema.sql through phpMyAdmin."
        )
    return f"MySQL database error ({errno}): {err}"


def get_db_connection(include_database=True):
    """Create and return a new MySQL connection using settings from Config."""
    params = {
        "host": Config.DB_HOST,
        "port": Config.DB_PORT,
        "user": Config.DB_USER,
        "password": Config.DB_PASSWORD,
        "charset": "utf8mb4",
        "connection_timeout": Config.DB_CONNECT_TIMEOUT,
        "use_pure": True,
        "autocommit": False,
    }
    if include_database:
        params["database"] = Config.DB_NAME

    try:
        return mysql.connector.connect(**params)
    except mysql.connector.Error as err:
        raise DatabaseConnectionError(format_mysql_error(err)) from err


@contextmanager
def db_cursor(dictionary=True, commit=False):
    """Context manager yielding a MySQL cursor and safely closing resources."""
    conn = get_db_connection(include_database=True)
    cursor = conn.cursor(dictionary=dictionary)
    try:
        yield cursor
        if commit:
            conn.commit()
    except mysql.connector.Error as err:
        if commit:
            conn.rollback()
        if getattr(err, "errno", None) in CONNECTION_ERROR_CODES or getattr(err, "errno", None) == errorcode.ER_NO_SUCH_TABLE:
            raise DatabaseConnectionError(format_mysql_error(err)) from err
        raise
    except Exception:
        if commit:
            conn.rollback()
        raise
    finally:
        cursor.close()
        conn.close()


def test_db_connection():
    """Verify MySQL server connectivity, target database existence, and required tables.

    Returns:
        tuple[bool, str]: (success, status_message)
    """
    conn = None
    cursor = None
    try:
        # Step 1: Verify XAMPP MySQL server is reachable with configured credentials.
        conn = get_db_connection(include_database=False)
        cursor = conn.cursor()
        cursor.execute("SELECT VERSION()")
        version_row = cursor.fetchone()
        server_version = version_row[0] if version_row else "Unknown"
        cursor.close()
        conn.close()

        # Step 2: Verify target database and tables exist.
        conn = get_db_connection(include_database=True)
        cursor = conn.cursor()
        cursor.execute("SHOW TABLES")
        existing_tables = {row[0].lower() for row in cursor.fetchall()}

        required_tables = {"users", "complaints"}
        missing_tables = sorted(required_tables - existing_tables)
        if missing_tables:
            return (
                False,
                f"Connected to MySQL ({server_version}) and database '{Config.DB_NAME}', "
                f"but missing table(s): {', '.join(missing_tables)}. "
                "Please import schema.sql in phpMyAdmin.",
            )

        return (
            True,
            f"Successfully connected to MySQL ({server_version}) on "
            f"{Config.DB_HOST}:{Config.DB_PORT}, database '{Config.DB_NAME}' is ready.",
        )
    except DatabaseConnectionError as err:
        return False, str(err)
    except mysql.connector.Error as err:
        return False, format_mysql_error(err)
    finally:
        if cursor is not None:
            cursor.close()
        if conn is not None and conn.is_connected():
            conn.close()


# ----------------------------------------------------------------------------
# User Database Operations
# ----------------------------------------------------------------------------

def get_user_by_email(email):
    """Fetch a single user record by email address, or None if not found."""
    query = """
        SELECT id, full_name, email, password, role, created_at
        FROM users
        WHERE email = %s
        LIMIT 1
    """
    with db_cursor(dictionary=True) as cursor:
        cursor.execute(query, (email.strip().lower(),))
        return cursor.fetchone()


def get_user_by_id(user_id):
    """Fetch a single user record without password hash by user ID."""
    query = """
        SELECT id, full_name, email, role, created_at
        FROM users
        WHERE id = %s
        LIMIT 1
    """
    with db_cursor(dictionary=True) as cursor:
        cursor.execute(query, (user_id,))
        return cursor.fetchone()


def create_user(full_name, email, password_hash, role="user"):
    """Insert a new user into the database and return the generated user ID.

    Raises:
        ValueError: If email already exists or role is invalid.
    """
    if role not in Config.ALLOWED_ROLES:
        raise ValueError("Invalid user role.")

    query = """
        INSERT INTO users (full_name, email, password, role)
        VALUES (%s, %s, %s, %s)
    """
    try:
        with db_cursor(dictionary=True, commit=True) as cursor:
            cursor.execute(
                query,
                (full_name.strip(), email.strip().lower(), password_hash, role),
            )
            return cursor.lastrowid
    except mysql.connector.IntegrityError as err:
        if getattr(err, "errno", None) == errorcode.ER_DUP_ENTRY:
            raise ValueError("An account with this email address already exists.") from err
        raise


def get_all_users_with_complaint_counts():
    """Return non-sensitive user profiles along with each user's total complaints."""
    query = """
        SELECT
            u.id,
            u.full_name,
            u.email,
            u.role,
            u.created_at,
            COUNT(c.id) AS complaint_count
        FROM users u
        LEFT JOIN complaints c ON c.user_id = u.id
        GROUP BY u.id, u.full_name, u.email, u.role, u.created_at
        ORDER BY u.created_at DESC, u.id DESC
    """
    with db_cursor(dictionary=True) as cursor:
        cursor.execute(query)
        rows = cursor.fetchall()
        for row in rows:
            row["complaint_count"] = int(row["complaint_count"] or 0)
        return rows


# ----------------------------------------------------------------------------
# Complaint Database Operations
# ----------------------------------------------------------------------------

def create_complaint(user_id, title, category, priority, description):
    """Insert a new IT support complaint and return the created complaint ID."""
    query = """
        INSERT INTO complaints (user_id, title, category, priority, description, status)
        VALUES (%s, %s, %s, %s, %s, 'Pending')
    """
    with db_cursor(dictionary=True, commit=True) as cursor:
        cursor.execute(
            query,
            (user_id, title.strip(), category, priority, description.strip()),
        )
        return cursor.lastrowid


def get_complaints_by_user(user_id):
    """Fetch all complaints submitted by a specific user."""
    query = """
        SELECT
            id,
            user_id,
            title,
            category,
            priority,
            description,
            status,
            admin_response,
            created_at,
            updated_at
        FROM complaints
        WHERE user_id = %s
        ORDER BY created_at DESC, id DESC
    """
    with db_cursor(dictionary=True) as cursor:
        cursor.execute(query, (user_id,))
        return cursor.fetchall()


def get_user_complaint_stats(user_id):
    """Calculate complaint counts for a specific user directly from MySQL."""
    query = """
        SELECT
            COUNT(*) AS total,
            SUM(CASE WHEN status = 'Pending' THEN 1 ELSE 0 END) AS pending,
            SUM(CASE WHEN status = 'In Progress' THEN 1 ELSE 0 END) AS in_progress,
            SUM(CASE WHEN status = 'Resolved' THEN 1 ELSE 0 END) AS resolved
        FROM complaints
        WHERE user_id = %s
    """
    with db_cursor(dictionary=True) as cursor:
        cursor.execute(query, (user_id,))
        row = cursor.fetchone() or {}
        return {
            "total": int(row.get("total") or 0),
            "pending": int(row.get("pending") or 0),
            "in_progress": int(row.get("in_progress") or 0),
            "resolved": int(row.get("resolved") or 0),
        }


def get_all_complaints(category=None, priority=None, status=None, limit=None):
    """Fetch complaints across all users with optional category, priority, and status filters."""
    conditions = []
    params = []

    if category and category in Config.ALLOWED_CATEGORIES:
        conditions.append("c.category = %s")
        params.append(category)

    if priority and priority in Config.ALLOWED_PRIORITIES:
        conditions.append("c.priority = %s")
        params.append(priority)

    if status and status in Config.ALLOWED_STATUSES:
        conditions.append("c.status = %s")
        params.append(status)

    where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""
    limit_clause = ""
    if isinstance(limit, int) and limit > 0:
        limit_clause = "LIMIT %s"
        params.append(limit)

    query = f"""
        SELECT
            c.id,
            c.user_id,
            c.title,
            c.category,
            c.priority,
            c.description,
            c.status,
            c.admin_response,
            c.created_at,
            c.updated_at,
            u.full_name AS user_name,
            u.email AS user_email
        FROM complaints c
        INNER JOIN users u ON c.user_id = u.id
        {where_clause}
        ORDER BY c.created_at DESC, c.id DESC
        {limit_clause}
    """
    with db_cursor(dictionary=True) as cursor:
        cursor.execute(query, tuple(params))
        return cursor.fetchall()


def get_admin_complaint_stats():
    """Calculate system-wide complaint and user statistics from MySQL."""
    complaint_query = """
        SELECT
            COUNT(*) AS total,
            SUM(CASE WHEN status = 'Pending' THEN 1 ELSE 0 END) AS pending,
            SUM(CASE WHEN status = 'In Progress' THEN 1 ELSE 0 END) AS in_progress,
            SUM(CASE WHEN status = 'Resolved' THEN 1 ELSE 0 END) AS resolved
        FROM complaints
    """
    user_query = """
        SELECT COUNT(*) AS total_users
        FROM users
        WHERE role = 'user'
    """
    with db_cursor(dictionary=True) as cursor:
        cursor.execute(complaint_query)
        c_row = cursor.fetchone() or {}
        cursor.execute(user_query)
        u_row = cursor.fetchone() or {}
        return {
            "total": int(c_row.get("total") or 0),
            "pending": int(c_row.get("pending") or 0),
            "in_progress": int(c_row.get("in_progress") or 0),
            "resolved": int(c_row.get("resolved") or 0),
            "total_users": int(u_row.get("total_users") or 0),
        }


def get_complaint_by_id(complaint_id):
    """Fetch full details for a single complaint along with submitter metadata."""
    query = """
        SELECT
            c.id,
            c.user_id,
            c.title,
            c.category,
            c.priority,
            c.description,
            c.status,
            c.admin_response,
            c.created_at,
            c.updated_at,
            u.full_name AS user_name,
            u.email AS user_email,
            u.role AS user_role,
            u.created_at AS user_created_at
        FROM complaints c
        INNER JOIN users u ON c.user_id = u.id
        WHERE c.id = %s
        LIMIT 1
    """
    with db_cursor(dictionary=True) as cursor:
        cursor.execute(query, (complaint_id,))
        return cursor.fetchone()


def update_complaint_admin(complaint_id, status, admin_response):
    """Update complaint status and admin response using a parameterized query."""
    query = """
        UPDATE complaints
        SET status = %s, admin_response = %s
        WHERE id = %s
    """
    clean_response = admin_response.strip() if admin_response and admin_response.strip() else None
    with db_cursor(dictionary=True, commit=True) as cursor:
        cursor.execute(query, (status, clean_response, complaint_id))
        return cursor.rowcount > 0


if __name__ == "__main__":
    print("Testing Smart IT Helpdesk MySQL database connection...")
    ok, message = test_db_connection()
    status_label = "[OK]" if ok else "[ERROR]"
    print(f"{status_label} {message}")
    raise SystemExit(0 if ok else 1)
