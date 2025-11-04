Sports Shop - Demo Flask project
================================
This is a minimal demo of a sports e-commerce site (product listing, cart, register/login) 
using Flask + SQLite and server-rendered templates so you can run locally in VS Code.

How to run
----------
1. Create a Python virtualenv and activate it:
   python -m venv .venv
   source .venv/bin/activate   # Linux / macOS
   .venv\Scripts\activate    # Windows PowerShell

2. Install dependencies:
   pip install -r requirements.txt

3. Initialize the database with sample data:
   python init_db.py

4. Run the server:
   python server_flask.py

5. Open browser at http://127.0.0.1:5000/

Notes
-----
- This is a demo for learning and quick prototyping only. Do not use in production as-is.
- You can extend it by connecting a real frontend (React) or adding JWT auth, image uploads, etc.
