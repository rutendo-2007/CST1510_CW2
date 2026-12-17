<div align="center">

# Seismic Data App

**Interactive deployed Streamlit app for users and analysts to examine, visualise, and manage seismic hazard data with security controls and user-friendly AI insights.**

[![Python](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/)
[![Streamlit](https://img.shields.io/badge/built%20with-Streamlit-ff4b4b.svg)](https://streamlit.io/)

[Live App](https://cst1510cw2-p53jejs2eksysbshzjm2px.streamlit.app/#seismic-data-app) · [Demo Video](VideoDemo1510Final.mp4) · [Report a Bug](https://github.com/your-username/your-repo/issues)

<img src="![alt text](image.png)" alt="Dashboard screenshot" width="800">

</div>

---

## About
    The Seismic Data App provides a web interface for monitoring seismic activity and threat levels for analysts and general users exploring earthquake records. It uses data fetched from the USGS Earthquake Hazards  API (minmagnitude=2.5, limit=500, including formatted loaded_at_time timestamps) and stored in SQLite, paired with role-based access, data filtering, visualisations, and a friendly AI question-answering page.



## Features

- **Secure login & account security** – registration and sign-in with `bcrypt`-hashed passwords, regex password strength rules (`8+` characters with uppercase, lowercase, a number, and a special character), custom security questions with hashed answers and password recovery (preventing use of the password as the security answer), optional `pyotp` one-time passcodes with a 5-second live preview on login, **User**/**Admin** login (`"Cybertek"` admin passkey), and a 10-minute account lockout after 3 failed login attempts
- **SQLite database** – full CRUD and search across seismic records using parameterised queries, plus user profiles, admin locked-account/unlock controls and login history, and persistent feedback
- **Data views, maps & charts** – threat-level tiers (`Moderate`, `Elevated`, `High`), region cards, `st.map` coordinate display, CSV export, multi-page filtering/metrics/charts/record management under `pages/`, and **Refresh Seismic Data** on the **Manage** page
- **AI chat page** – ask questions grounded in a summary of the dataset using Groq (`openai/gpt-oss-20b` via the `openai` client)
- **External data** – fetched and cleaned automatically from the USGS Earthquake API (`fetch_data.py`) and loaded into SQLite (`load_data.py`)

## Tech Stack

| Area | Tools |
|---|---|
| Language | Python 3.11 |
| Web app | Streamlit |
| Database | SQLite |
| Security | bcrypt, pyotp, regex,  Streamlit secrets |
| Data | pandas, requests |
| AI | Groq (open ai)

## Getting Started

**Prerequisites:** Python 3.11+ and Git.

```bash
git clone https://github.com/rutendo-2007/CST1510_CW2.git
cd CST1510_CW2
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python fetch_data.py               # download the data
python load_data.py                # load it into the database
streamlit run main.py
python -m pytest  #test the program
```

### Configuration

API keys are stored in `.streamlit/secrets.toml`. **Never commit this file.**

```toml
API_KEY = "your-key-here"
```

## Usage

1. Register or log in on the home screen (including Forgot password recovery or Admin sign-in where applicable).
2. Explore and visualise seismic records using threat tiers, map or chart views, filters, and search across the app and pages/. If you are logged in and no seismic records appear yet, open Manage and click Refresh Seismic Data.
3. Create, edit, or delete records, submit feedback, or view admin security/login history controls where permitted.
4. Open the Ask AI page (with AI_API_KEY configured) to ask questions about the dataset summary

<img src="![alt text](image-2.png)g" alt="Login page" width="400"> <img src="![alt text](image-1.png)" alt="Chat AI page" width="400">

## Project Structure

```text
CST1510_CW2/
├── .pytest_cache/       # in .gitignore
│   ├── v/
│   ├── .gitignore
│   └── CACHEDIR.TAG
├── .streamlit/
│   ├── config.toml      #sets dark theme for app
│   └── secrets.toml     # API keys (not committed and in .gitignore)
├── .venv/               # in .gitignore
├── app_model/
│   ├── __pycache__/     # in .gitignore
│   ├── __init__.py
│   ├── ai.py
│   ├── db.py            # Database connection
│   ├── records.py       # CRUD functions for records
│   ├── schema.py        # Table definitions
│   ├── session.py
│   └── users.py         # User registration and login
├── DATA/                # Raw data and SQLite file
│   ├── app.db           # in .gitignore
│   └── raw.csv
├── pages/
│   ├── 1_Data.py        # Data dashboard and CRUD
│   ├── 2_Dashboard.py
│   ├── 3_Manage.py
│   └── 4_Ask_AI.py      # AI chat assistant
├── practice/
│   ├── practice_app.py
│   └── practice_state.py
├── tests/
│   ├── __pycache__/     # in .gitignore
│   └── test_project.py
├── .gitignore
├── fetch_data.py        # Downloads data from the source
├── image-1.png
├── image-2.png
├── image.png
├── load_data.py         # Cleans data and loads it into SQLite
├── main.py              # Streamlit entry point (login / home)
├── README.md
└── requirements.txt
```

## Security

- Passwords and security answers are hashed and salted with bcrypt; plain-text passwords and answers are never stored.
- All SQL queries use parameterised queries (? placeholders) and column allow-listing to prevent SQL injection.
- Secrets and database files (.streamlit/secrets.toml and *.db) are excluded from version control via .gitignore, with cloud secrets configured in Streamlit Community Cloud.
- Protected pages and views check st.session_state and redirect or block logged-out users

## Deployment (optional)

To deploy on **Streamlit Community Cloud**:

1. Push the repository to GitHub.
2. Create a new app at [share.streamlit.io](https://share.streamlit.io) and select `main.py`.
3. Paste the contents of `secrets.toml` under *Settings → Secrets*.
4. Because *.db is excluded via .gitignore, a fresh cloud deployment starts with an empty database and may reset after restarts or redeploys. Log in, open Manage, and click  'Refresh Seismic Data' whenever data needs to be loaded or refreshed

*app deployed*

## Author

**Rutendo Mandizvidza** · M01094686 · [GitHub](https://github.com/rutendo-2007/CST1510_CW2.git)
Built for **CST1510**, Middlesex University.


## Acknowledgements

- **Data:** [USGS Earthquake Hazards](https://earthquake.usgs.gov/fdsnws/event/1/query)
- **Inspirations for improvements:** [Additional Streamlit features](https://docs.streamlit.io/get-started/fundamentals/additional-features) , [PyOTP documentation](https://pyauth.github.io/pyotp/)
- **Libraries:** [Streamlit](https://docs.streamlit.io/), [bcrypt](https://pypi.org/project/bcrypt/), [pandas](https://pandas.pydata.org/), [requests](https://pypi.org/project/requests/), [PyOTP](https://pypi.org/project/PyOTP/), [OpenAI Python library](https://pypi.org/project/openai/) (with Groq), [pytest](https://docs.pytest.org/)
- **Generative AI:** Used assistively for debugging and code guidance during development under Amber scope; all submitted code is understood and verified by the author.
