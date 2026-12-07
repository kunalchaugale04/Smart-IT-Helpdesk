# Smart IT Helpdesk Management System

A full-stack IT support and complaint tracking web application built with **Python Flask**, **Bootstrap 5**, and **MySQL (XAMPP)**. It enables normal users to submit and track IT support tickets, while administrators can monitor system-wide statistics, filter complaints, update ticket statuses, and post official responses.

---

## 1. Project Introduction

In educational institutions and organizations, IT support requests (hardware failures, software installation issues, network drops, printer jams) are often tracked manually or via scattered messages. The **Smart IT Helpdesk Management System** solves this by providing a centralized, role-based web portal where:

- **Normal Users** register securely, submit categorized IT complaints with priority levels, and track progress in real time.
- **Administrators** review incoming complaints, filter tickets by category/priority/status, respond to users, update resolution statuses, and view registered accounts.

---

## 2. Features

### User Features
- Secure user registration (with duplicate email prevention and password hashing)
- Role-aware login and secure POST-based logout
- Personal User Dashboard showing live MySQL ticket counts (`Total`, `Pending`, `In Progress`, `Resolved`)
- Submit new IT complaints with:
  - **Category:** `Hardware`, `Software`, `Network`, `Printer`, `Other`
  - **Priority:** `Low`, `Medium`, `High`
  - **Title** and **Detailed Description**
- View personally submitted complaints only (strictly isolated from other users' tickets)
- Track ticket status and read administrator responses on the Complaint Details page

### Admin Features
- Secure administrator login (created via `create_admin.py`, never via public registration)
- Admin Dashboard showing live MySQL metrics:
  - Total Complaints
  - Pending Complaints
  - In-Progress Complaints
  - Resolved Complaints
  - Total Registered Users
- View and manage all submitted complaints
- Filter complaints by **Category**, **Priority**, and **Status**
- Update complaint status (`Pending`, `In Progress`, `Resolved`) via Quick Update modal or Complaint Details page
- Add or update official administrator responses
- View complaint details alongside submitter profile metadata (`Full Name`, `Email`, `Registered Date`)
- View all registered users and their complaint counts (passwords are never exposed)

### Security Features
- Password hashing with Werkzeug (`generate_password_hash` / `check_password_hash`)
- Flask session protection and strict role-based access control (`user` vs `admin`)
- Cross-owner access protection (`403 Forbidden` if a user tries to access another user's ticket or admin routes)
- Parameterized SQL queries (`%s` placeholders) to prevent SQL injection
- Server-side input validation and Jinja2 auto-escaping
- CSRF token validation on all `POST` operations (including login, registration, complaint submission, updates, and logout)
- Configurable `SECRET_KEY` without hardcoded production secrets

---

## 3. Technologies Used

| Layer | Technology |
| :--- | :--- |
| **Frontend** | HTML5, CSS3, JavaScript, Bootstrap 5.3, Bootstrap Icons |
| **Backend** | Python 3, Flask, Flask Sessions, Werkzeug Security |
| **Database** | MySQL / MariaDB (via XAMPP & phpMyAdmin) |
| **DB Driver** | `mysql-connector-python` |

---

## 4. Project Structure

```text
Smart_IT_Helpdesk/
├── app.py                  # Main Flask routes, RBAC decorators, CSRF & error handlers
├── config.py               # Application secret key & XAMPP MySQL configuration
├── database.py             # MySQL connection, automatic DB test, parameterized SQL helpers
├── create_admin.py         # Secure CLI script to create an initial admin account
├── requirements.txt        # Python package dependencies
├── schema.sql              # Complete MySQL database and table definitions
├── README.md               # Setup, configuration, and troubleshooting guide
├── static/
│   ├── css/
│   │   └── style.css       # White & dark blue responsive theme
│   └── js/
│       └── script.js       # Client-side validation, password toggle, search & modal helpers
└── templates/
    ├── base.html
    ├── index.html
    ├── login.html
    ├── register.html
    ├── user_dashboard.html
    ├── submit_complaint.html
    ├── complaint_details.html
    ├── admin_dashboard.html
    ├── manage_complaints.html
    ├── manage_users.html
    └── error.html
```

---

## 5. Software Installation Requirements

Before running the project, make sure you have:

1. **Python 3.10 or higher** installed ([python.org](https://www.python.org/downloads/)). During installation on Windows, check **"Add Python to PATH"**.
2. **XAMPP** installed ([apachefriends.org](https://www.apachefriends.org/)), which includes **Apache**, **MySQL/MariaDB**, and **phpMyAdmin**.
3. A modern web browser (Chrome, Edge, Firefox).

---

## 6. How to Install Python Dependencies

1. Open a terminal (PowerShell or Command Prompt) and navigate to the project directory:
   ```powershell
   cd path\to\Smart_IT_Helpdesk
   ```
2. *(Optional but recommended)* Create and activate a virtual environment:
   ```powershell
   python -m venv venv
   .\venv\Scripts\Activate.ps1
   ```
3. Install the required Python libraries:
   ```powershell
   pip install -r requirements.txt
   ```

---

## 7. How to Start XAMPP MySQL

1. Open **XAMPP Control Panel**.
2. Click **Start** next to **Apache** (required to open phpMyAdmin in your browser).
3. Click **Start** next to **MySQL** (runs on default port `3306`).
4. Confirm both modules show a **green** background status and display running ports (e.g., `3306` for MySQL).

---

## 8. How to Import `schema.sql` in phpMyAdmin

1. Open your browser and go to:
   ```text
   http://localhost/phpmyadmin
   ```
2. Click the **Import** tab in the top navigation bar.
3. Under **File to import**, click **Choose File** and select `schema.sql` from your `Smart_IT_Helpdesk` folder.
4. Leave the format as **SQL** and click **Import** (or **Go**) at the bottom of the page.
5. Wait for the green confirmation banner. In the left sidebar, click **smart_helpdesk** and confirm both tables exist:
   - `users`
   - `complaints`

---

## 9. How to Configure Database Credentials

Database settings are centralized in `config.py`. By default, they match standard XAMPP settings:

- `DB_HOST`: `localhost`
- `DB_PORT`: `3306`
- `DB_USER`: `root`
- `DB_PASSWORD`: `""` *(empty password in default XAMPP)*
- `DB_NAME`: `smart_helpdesk`

You can configure credentials in either of two ways:

1. **Option A — Environment Variables (Recommended):**
   ```powershell
   $env:DB_HOST = "localhost"
   $env:DB_PORT = "3306"
   $env:DB_USER = "root"
   $env:DB_PASSWORD = "your_mysql_password"
   $env:DB_NAME = "smart_helpdesk"
   ```
2. **Option B — Edit `config.py` Defaults:**
   Update the default values inside `Config` in `config.py` if your XAMPP MySQL uses a non-default port or password.

### Automatic Database Connection Test
You can test database connectivity anytime by running:
```powershell
python database.py
```
If MySQL is running and `schema.sql` has been imported, it prints `[OK] Successfully connected to MySQL ...`.

### Production Secret Key Note
For local development, `config.py` automatically creates and reuses a random local `.flask_secret` file so no insecure secret is hardcoded in source code. When deploying with `APP_ENV=production`, you must set a strong `SECRET_KEY` environment variable.

---

## 10. How to Create the Admin Account

Public registration (`/register`) intentionally creates **normal user** accounts only. To create an administrator account securely with a hashed password, run:

```powershell
python create_admin.py
```

Follow the terminal prompts:
- **Admin Full Name**
- **Admin Email Address**
- **Admin Password** *(minimum 8 characters, input hidden)*
- **Confirm Admin Password**

*(Optional non-interactive mode)*:
```powershell
python create_admin.py --name "IT Administrator" --email "admin@example.com" --password "StrongPassword123"
```

---

## 11. How to Run the Flask Application

1. Make sure XAMPP **MySQL** is running.
2. In the `Smart_IT_Helpdesk` directory, start the Flask server:
   ```powershell
   python app.py
   ```
3. `app.py` automatically runs the database connection check on startup and prints the status in the terminal before starting the server on `http://127.0.0.1:5000`.

---

## 12. How to Open the Application in a Browser

Open your web browser and navigate to:

```text
http://127.0.0.1:5000
```

- **New Users:** Click **Register** to create a standard user account, then **Login**.
- **Administrators:** Click **Login** and sign in with the credentials created using `create_admin.py`.

---

## 13. Common Errors and Solutions

| Error Message / Symptom | Cause | Solution |
| :--- | :--- | :--- |
| **`Cannot connect to MySQL server at localhost:3306`** | XAMPP MySQL is stopped or running on a different port. | Open **XAMPP Control Panel** and start **MySQL**. If you changed the MySQL port in XAMPP, update `DB_PORT` in `config.py`. |
| **`MySQL access denied for user 'root'`** | Incorrect MySQL username or password. | Verify `DB_USER` and `DB_PASSWORD` in `config.py` (default XAMPP `root` password is empty `""`). |
| **`Database 'smart_helpdesk' does not exist`** | `schema.sql` has not been imported yet. | Open `http://localhost/phpmyadmin`, go to **Import**, and import `schema.sql`. |
| **`Required tables were not found in 'smart_helpdesk'`** | Empty database created manually without importing tables. | Import `schema.sql` into `smart_helpdesk` via phpMyAdmin. |
| **`ModuleNotFoundError: No module named 'flask'` or `'mysql'`** | Python dependencies are not installed in the active Python environment. | Run `pip install -r requirements.txt` in your active terminal/virtual environment. |
| **Port `3306` fails to start in XAMPP** | Another MySQL instance is already using port `3306`. | Stop the conflicting MySQL service in Windows Services (`services.msc`), or configure XAMPP MySQL to another port (e.g., `3307`) and update `DB_PORT` in `config.py`. |
| **`Security validation failed (invalid or missing CSRF token)`** | Stale form opened before server restart or cookies disabled. | Refresh the page and submit the form again, and ensure browser cookies are enabled for `127.0.0.1`. |
| **Port `5000` already in use** | Another Flask app or process is bound to port `5000`. | Stop the other process or run Flask on a different port (`flask --app app run --port 5001`). |
