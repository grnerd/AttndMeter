# PSG BunkMeter - Setup Guide

## Requirements
- Python 3.8+
- pip

## Installation

```bash
pip install -r requirements.txt
```

## Run the backend

```bash
python app.py
```

The Flask server starts at http://localhost:5000

## Open the frontend

Open `index.html` in your browser (double-click it or use Live Server in VSCode).

## Login
- Register Number: your PSG Tech register number (e.g., 22XXXXX)
- Password: your eCampus password (usually your DOB in DDMMYYYY format)

---

## How the Bunk Calculator Works

**Can Bunk** = classes you can skip while staying at or above 75%
Formula: floor(attended / 0.75 - conducted)

**Need to Attend** = consecutive classes you must attend to reach 75%
Formula: ceil((0.75 × conducted - attended) / 0.25)

---

## Troubleshooting

If scraping fails (portal structure changed), you can still use the **Manual Calculator** mode — 
enter each subject's conducted and attended counts directly.

The portal login uses your existing eCampus session — credentials are only used for this request
and are never saved to disk.
