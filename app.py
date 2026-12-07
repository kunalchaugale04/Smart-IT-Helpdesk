"""Main Flask application for the Smart IT Helpdesk Management System."""

from functools import wraps
import hmac
import re
import secrets
from flask import (
    Flask,
    abort,
    flash,
    g,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.security import check_password_hash, generate_password_hash

from config import Config
from database import (
    DatabaseConnectionError,
    create_complaint,
    create_user,
    get_admin_complaint_stats,
    get_all_complaints,
    get_all_users_with_complaint_counts,
    get_complaint_by_id,
    get_complaints_by_user,
    get_user_by_email,
    get_user_by_id,
    get_user_complaint_stats,
    test_db_connection,
    update_complaint_admin,
)


EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def create_app(test_config=None):
    """Create and configure the Flask application instance."""
    app = Flask(__name__)
    app.config.from_object(Config)
    if test_config:
        app.config.update(test_config)

    # ------------------------------------------------------------------------
    # CSRF Token & Request Security Hooks
    # ------------------------------------------------------------------------

    def generate_csrf_token():
        """Return the active session CSRF token, creating one if absent."""
        if "csrf_token" not in session:
            session["csrf_token"] = secrets.token_hex(32)
        return session["csrf_token"]

    @app.context_processor
    def inject_template_globals():
        """Make CSRF helpers, active user, and domain options available to templates."""
        return {
            "csrf_token": generate_csrf_token,
            "current_user": getattr(g, "current_user", None),
            "allowed_categories": Config.ALLOWED_CATEGORIES,
            "allowed_priorities": Config.ALLOWED_PRIORITIES,
            "allowed_statuses": Config.ALLOWED_STATUSES,
        }

    @app.before_request
    def load_current_user_and_verify_csrf():
        """Validate CSRF on state-changing requests and load verified session user."""
        if request.method in ("POST", "PUT", "PATCH", "DELETE"):
            session_token = session.get("csrf_token")
            submitted_token = request.form.get("csrf_token", "")
            if not session_token or not submitted_token or not hmac.compare_digest(session_token, submitted_token):
                abort(400, description="Security validation failed (invalid or missing CSRF token). Please refresh the page and try again.")

        g.current_user = None
        user_id = session.get("user_id")
        if user_id is not None:
            # Skip database lookup for static assets and logout
            if request.endpoint in ("static", "logout"):
                return
            user = get_user_by_id(user_id)
            if user:
                g.current_user = user
                session["full_name"] = user["full_name"]
                session["email"] = user["email"]
                session["role"] = user["role"]
            else:
                session.clear()

    @app.after_request
    def add_security_headers(response):
        """Attach baseline HTTP security headers to all responses."""
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        return response

    # ------------------------------------------------------------------------
    # Access Control Decorators
    # ------------------------------------------------------------------------

    def login_required(view_func):
        @wraps(view_func)
        def wrapped(*args, **kwargs):
            if g.current_user is None:
                flash("Please log in to access that page.", "warning")
                return redirect(url_for("login"))
            return view_func(*args, **kwargs)

        return wrapped

    def user_required(view_func):
        @wraps(view_func)
        def wrapped(*args, **kwargs):
            if g.current_user is None:
                flash("Please log in to access your user dashboard.", "warning")
                return redirect(url_for("login"))
            if g.current_user["role"] != "user":
                abort(
                    403,
                    description="Normal user pages cannot be accessed by administrator accounts.",
                )
            return view_func(*args, **kwargs)

        return wrapped

    def admin_required(view_func):
        @wraps(view_func)
        def wrapped(*args, **kwargs):
            if g.current_user is None:
                flash("Please log in with an administrator account.", "warning")
                return redirect(url_for("login"))
            if g.current_user["role"] != "admin":
                abort(
                    403,
                    description="Access denied. Administrator privileges are required to view this page.",
                )
            return view_func(*args, **kwargs)

        return wrapped

    def redirect_to_role_dashboard(user):
        """Return a redirect response to the dashboard matching the user's role."""
        if user["role"] == "admin":
            return redirect(url_for("admin_dashboard"))
        return redirect(url_for("user_dashboard"))

    # ------------------------------------------------------------------------
    # Error Handlers
    # ------------------------------------------------------------------------

    @app.errorhandler(DatabaseConnectionError)
    def handle_database_error(err):
        return (
            render_template(
                "error.html",
                error_code=503,
                error_title="Database Connection Error",
                error_message=str(err),
            ),
            503,
        )

    @app.errorhandler(400)
    def handle_bad_request(err):
        return (
            render_template(
                "error.html",
                error_code=400,
                error_title="Invalid Request",
                error_message=getattr(err, "description", "Your request could not be processed."),
            ),
            400,
        )

    @app.errorhandler(403)
    def handle_forbidden(err):
        return (
            render_template(
                "error.html",
                error_code=403,
                error_title="Access Denied",
                error_message=getattr(err, "description", "You do not have permission to access this resource."),
            ),
            403,
        )

    @app.errorhandler(404)
    def handle_not_found(err):
        return (
            render_template(
                "error.html",
                error_code=404,
                error_title="Page Not Found",
                error_message=getattr(err, "description", "The requested page or complaint record was not found."),
            ),
            404,
        )

    # ------------------------------------------------------------------------
    # Public Routes (Home, Register, Login, Logout)
    # ------------------------------------------------------------------------

    @app.route("/")
    def index():
        """Render the public home page."""
        return render_template("index.html")

    @app.route("/register", methods=["GET", "POST"])
    def register():
        """Handle normal user registration. Public registration always assigns 'user' role."""
        if g.current_user is not None:
            return redirect_to_role_dashboard(g.current_user)

        form_data = {"full_name": "", "email": ""}

        if request.method == "POST":
            full_name = request.form.get("full_name", "").strip()
            email = request.form.get("email", "").strip().lower()
            password = request.form.get("password", "")
            confirm_password = request.form.get("confirm_password", "")

            form_data = {"full_name": full_name, "email": email}
            errors = []

            if len(full_name) < 2 or len(full_name) > 100:
                errors.append("Full name must be between 2 and 100 characters.")
            if not email or len(email) > 150 or not EMAIL_REGEX.match(email):
                errors.append("Please enter a valid email address.")
            if len(password) < 8 or len(password) > 128:
                errors.append("Password must be between 8 and 128 characters.")
            if password != confirm_password:
                errors.append("Password and confirmation password do not match.")

            if not errors:
                existing_user = get_user_by_email(email)
                if existing_user:
                    errors.append("An account with this email address is already registered.")

            if errors:
                for message in errors:
                    flash(message, "danger")
                return render_template("register.html", form_data=form_data), 400

            password_hash = generate_password_hash(password)
            try:
                create_user(
                    full_name=full_name,
                    email=email,
                    password_hash=password_hash,
                    role="user",
                )
            except ValueError as err:
                flash(str(err), "danger")
                return render_template("register.html", form_data=form_data), 400

            flash("Registration successful! Please log in with your email and password.", "success")
            return redirect(url_for("login"))

        return render_template("register.html", form_data=form_data)

    @app.route("/login", methods=["GET", "POST"])
    def login():
        """Authenticate normal users and administrators from MySQL."""
        if g.current_user is not None:
            return redirect_to_role_dashboard(g.current_user)

        entered_email = ""

        if request.method == "POST":
            entered_email = request.form.get("email", "").strip().lower()
            password = request.form.get("password", "")

            if not entered_email or not password:
                flash("Please enter both email address and password.", "danger")
                return render_template("login.html", entered_email=entered_email), 400

            user = get_user_by_email(entered_email)
            if not user or not check_password_hash(user["password"], password):
                flash("Invalid email address or password.", "danger")
                return render_template("login.html", entered_email=entered_email), 401

            # Reset session before storing authenticated user identity
            session.clear()
            session.permanent = True
            session["user_id"] = user["id"]
            session["full_name"] = user["full_name"]
            session["email"] = user["email"]
            session["role"] = user["role"]
            session["csrf_token"] = secrets.token_hex(32)

            flash(f"Welcome back, {user['full_name']}!", "success")
            return redirect_to_role_dashboard(user)

        return render_template("login.html", entered_email=entered_email)

    @app.route("/logout", methods=["GET", "POST"])
    def logout():
        """Log out securely via POST by clearing the Flask session."""
        if request.method == "GET":
            flash("Please click the Logout button to sign out securely.", "info")
            if g.current_user is not None:
                return redirect_to_role_dashboard(g.current_user)
            return redirect(url_for("index"))

        session.clear()
        flash("You have been logged out successfully.", "success")
        return redirect(url_for("login"))

    # ------------------------------------------------------------------------
    # Normal User Routes
    # ------------------------------------------------------------------------

    @app.route("/user/dashboard")
    @login_required
    @user_required
    def user_dashboard():
        """Display the normal user's statistics and submitted complaints."""
        stats = get_user_complaint_stats(g.current_user["id"])
        complaints = get_complaints_by_user(g.current_user["id"])
        return render_template(
            "user_dashboard.html",
            stats=stats,
            complaints=complaints,
        )

    @app.route("/complaints/submit", methods=["GET", "POST"])
    @login_required
    @user_required
    def submit_complaint():
        """Allow normal users to submit a new IT support complaint."""
        form_data = {
            "title": "",
            "category": "",
            "priority": "Medium",
            "description": "",
        }

        if request.method == "POST":
            title = request.form.get("title", "").strip()
            category = request.form.get("category", "").strip()
            priority = request.form.get("priority", "").strip()
            description = request.form.get("description", "").strip()

            form_data = {
                "title": title,
                "category": category,
                "priority": priority,
                "description": description,
            }
            errors = []

            if len(title) < 5 or len(title) > 200:
                errors.append("Complaint title must be between 5 and 200 characters.")
            if category not in Config.ALLOWED_CATEGORIES:
                errors.append("Please select a valid complaint category.")
            if priority not in Config.ALLOWED_PRIORITIES:
                errors.append("Please select a valid priority level.")
            if len(description) < 10 or len(description) > 5000:
                errors.append("Description must be between 10 and 5000 characters.")

            if errors:
                for message in errors:
                    flash(message, "danger")
                return render_template("submit_complaint.html", form_data=form_data), 400

            complaint_id = create_complaint(
                user_id=g.current_user["id"],
                title=title,
                category=category,
                priority=priority,
                description=description,
            )
            flash(
                f"Complaint #{complaint_id} has been submitted and is now Pending review.",
                "success",
            )
            return redirect(url_for("user_dashboard"))

        return render_template("submit_complaint.html", form_data=form_data)

    # ------------------------------------------------------------------------
    # Shared Complaint Details Route (Owner User or Admin)
    # ------------------------------------------------------------------------

    @app.route("/complaints/<int:complaint_id>", methods=["GET", "POST"])
    @login_required
    def complaint_details(complaint_id):
        """Display complaint details; allow owner or admin, with admin update capability."""
        complaint = get_complaint_by_id(complaint_id)
        if not complaint:
            abort(404, description=f"Complaint #{complaint_id} was not found.")

        is_admin = g.current_user["role"] == "admin"
        is_owner = complaint["user_id"] == g.current_user["id"]

        if not is_admin and not is_owner:
            abort(
                403,
                description="You are not authorized to view another user's complaint.",
            )

        if request.method == "POST":
            if not is_admin:
                abort(
                    403,
                    description="Only administrators can update complaint status or add responses.",
                )

            new_status = request.form.get("status", "").strip()
            admin_response = request.form.get("admin_response", "").strip()

            if new_status not in Config.ALLOWED_STATUSES:
                flash("Please choose a valid complaint status.", "danger")
                return render_template("complaint_details.html", complaint=complaint), 400

            if len(admin_response) > 5000:
                flash("Admin response cannot exceed 5000 characters.", "danger")
                return render_template("complaint_details.html", complaint=complaint), 400

            update_complaint_admin(complaint_id, new_status, admin_response)
            flash(f"Complaint #{complaint_id} updated successfully.", "success")
            return redirect(url_for("complaint_details", complaint_id=complaint_id))

        return render_template("complaint_details.html", complaint=complaint)

    # ------------------------------------------------------------------------
    # Admin Routes
    # ------------------------------------------------------------------------

    @app.route("/admin/dashboard")
    @login_required
    @admin_required
    def admin_dashboard():
        """Display overall helpdesk metrics and recent complaints for admins."""
        stats = get_admin_complaint_stats()
        recent_complaints = get_all_complaints(limit=8)
        return render_template(
            "admin_dashboard.html",
            stats=stats,
            recent_complaints=recent_complaints,
        )

    @app.route("/admin/complaints")
    @login_required
    @admin_required
    def manage_complaints():
        """List and filter all complaints by category, priority, and status."""
        category = request.args.get("category", "").strip()
        priority = request.args.get("priority", "").strip()
        status = request.args.get("status", "").strip()

        active_filters = {
            "category": category if category in Config.ALLOWED_CATEGORIES else "",
            "priority": priority if priority in Config.ALLOWED_PRIORITIES else "",
            "status": status if status in Config.ALLOWED_STATUSES else "",
        }

        complaints = get_all_complaints(
            category=active_filters["category"] or None,
            priority=active_filters["priority"] or None,
            status=active_filters["status"] or None,
        )
        return render_template(
            "manage_complaints.html",
            complaints=complaints,
            filters=active_filters,
        )

    @app.route("/admin/complaints/<int:complaint_id>/update", methods=["POST"])
    @login_required
    @admin_required
    def admin_update_complaint(complaint_id):
        """Update complaint status and response from the Manage Complaints table."""
        complaint = get_complaint_by_id(complaint_id)
        if not complaint:
            abort(404, description=f"Complaint #{complaint_id} was not found.")

        new_status = request.form.get("status", "").strip()
        admin_response = request.form.get("admin_response", "").strip()

        # Preserve active filters on redirect
        filter_category = request.form.get("filter_category", "").strip()
        filter_priority = request.form.get("filter_priority", "").strip()
        filter_status = request.form.get("filter_status", "").strip()

        redirect_params = {}
        if filter_category in Config.ALLOWED_CATEGORIES:
            redirect_params["category"] = filter_category
        if filter_priority in Config.ALLOWED_PRIORITIES:
            redirect_params["priority"] = filter_priority
        if filter_status in Config.ALLOWED_STATUSES:
            redirect_params["status"] = filter_status

        if new_status not in Config.ALLOWED_STATUSES:
            flash("Invalid status selected.", "danger")
            return redirect(url_for("manage_complaints", **redirect_params))

        if len(admin_response) > 5000:
            flash("Admin response cannot exceed 5000 characters.", "danger")
            return redirect(url_for("manage_complaints", **redirect_params))

        update_complaint_admin(complaint_id, new_status, admin_response)
        flash(f"Complaint #{complaint_id} updated to '{new_status}'.", "success")
        return redirect(url_for("manage_complaints", **redirect_params))

    @app.route("/admin/users")
    @login_required
    @admin_required
    def manage_users():
        """Display non-sensitive summary information for all registered users."""
        users = get_all_users_with_complaint_counts()
        return render_template("manage_users.html", users=users)

    return app


app = create_app()


if __name__ == "__main__":
    print("Running automatic XAMPP MySQL connection check...")
    db_ok, db_message = test_db_connection()
    if db_ok:
        print(f"[OK] {db_message}")
    else:
        print(f"[WARNING] {db_message}")
        print("The Flask server will still start, and pages will show a friendly error until MySQL is ready.")

    app.run(host="127.0.0.1", port=5000, debug=True)
