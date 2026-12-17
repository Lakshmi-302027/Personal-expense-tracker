# Personal Expense Tracker

A full-stack Python & Flask web application to record, categorize, and analyze personal income and expenses with interactive charts and monthly budget tracking.

## Features
- **User Authentication:** Secure Sign Up, Login, and Logout (Flask-Login + Werkzeug password hashing)
- **Income & Expense CRUD:** Add, edit, and delete transactions
- **Categories & Filters:** Filter transactions by category, type (income/expense), and date range
- **Monthly Budget Tracker:** Set a monthly spending limit with a live progress bar and over-budget alert
- **Visual Analytics:** Interactive Category Doughnut Chart and Monthly Income vs. Expense Bar Chart (Chart.js)
- **Deployment Ready:** Includes `Procfile` and PostgreSQL `DATABASE_URL` support for Render / Railway

## Quick Start

1. **Create and activate a virtual environment**
   - Windows:
     ```bash
     python -m venv venv
     venv\Scripts\activate
     ```
   - macOS / Linux:
     ```bash
     python3 -m venv venv
     source venv/bin/activate
     ```

2. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

3. **Configure environment variables**
   Copy `.env.example` to `.env` and set a strong `SECRET_KEY`.

4. **Run the app**
   ```bash
   python app.py
   ```
   Open `http://127.0.0.1:5000` in your browser.
