SVU Notes Membership Portal Backend

How to run:

1. Open this folder:
   C:\Users\SAYAN\Documents\Codex\2026-06-03\doctype-html-html-lang-en-head\outputs\svu_portal_backend

2. Start the server if Python is installed:
   python app.py

   If the python command does not work on this computer, use:
   C:\Users\SAYAN\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe app.py

3. Open the student portal:
   http://127.0.0.1:8000

4. Open the admin dashboard:
   http://127.0.0.1:8000/admin

5. Login password:
   admin123

Where submitted data is stored:

- Student and payment details:
  svu_submissions.db

- Uploaded payment screenshots:
  uploads folder

Important:

- This is ready for local use and testing.
- For real public use, change the admin password before hosting.
- To change the admin password for one run:
  $env:SVU_ADMIN_PASSWORD="your-new-password"
  python app.py

  Or with the bundled Python:
  $env:SVU_ADMIN_PASSWORD="your-new-password"
  C:\Users\SAYAN\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe app.py
