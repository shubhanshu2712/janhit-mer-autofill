# Janhit UP Medical Reimbursement (MER) Helper | चिकित्सा प्रतिपूर्ति फॉर्म सहायक

Elder-friendly, bilingual (**English + हिन्दी**) local web app and Playwright Chrome automation for the Uttar Pradesh Government **Janhit Swasthya Portal** (`https://janhit.dgmhup.in/online/MER/`).

## Key Features

1. **Works on Both Laptop & Mobile Phone (Same Wi-Fi)**
   - Double-click `Start_MER_Helper.bat` (or run `run.py`) on your Windows laptop.
   - Open `http://127.0.0.1:8765` on the laptop, OR scan the Step 1 **QR Code** from any phone on the same Wi-Fi to open `http://<YOUR-LAN-IP>:8765/phone`.
   - Photos captured on the phone sync straight into the laptop claim automatically.

2. **Direct Camera Capture + Clarity Check + A4 PDF Scan Formatter**
   - Don't have a soft copy? Snap a photo using the laptop webcam or phone camera.
   - Instant clarity analyzer checks **blur**, **dark lighting**, **flash glare**, **low contrast**, and **resolution** — and shows a simple English + Hindi prompt to **Retake** if unclear (plus optional Gemini Vision text readability check).
   - Switch between **Color Clean Scan**, **B&W Crisp Text**, or **Original Photo**, then convert directly into a clean A4 `.pdf` under 5 MB with alphanumeric filenames.

3. **Bilingual & Elder-Friendly UI**
   - Instant toggle at the top: **Both (English + हिन्दी)** | **English** | **हिन्दी**.
   - Text size buttons (**A- / A / A+**) and **🔊 Listen / सुनें** voice instructions.
   - Built-in step-by-step guide showing how to get a free **Gemini API Key** from `https://aistudio.google.com/apikey`.

4. **Mandatory Checklist Gate, Bulk Auto-Segregation & Missing-Data Check**
   - Dynamically generates the mandatory document checklist based on claim type (`OPD`/`IPD`/`Both`, `Self`/`Dependent`, `Within UP`/`Outside UP`, Forwarding Letter), marks uploaded items **Completed**, and blocks full extraction until all mandatory documents are provided.
   - Supports **Bulk Upload** (`Auto-Segregate`) using Gemini Vision (`gemini-3.5-flash-lite`) with filename keyword fallback and manual category overrides.
   - Verifies extracted fields before autofill and prompts manually for any missing required fields.

5. **Gemini AI Document Extraction & Playwright Portal Autofill**
   - Reads PPO orders, Forwarding Letters, Prescriptions, Discharge Summaries, Bills, and Appendices.
   - Maps diseases onto the portal's 122 standardized categories and flags missing mandatory papers.
   - Launches Chrome, pauses for you to enter the login **CAPTCHA**, fills Pages 1, 2, and 3 automatically, and pauses so you can review before clicking Submit.

## Setup & Launch

1. Create a virtual environment and install dependencies (first-time setup):
   ```powershell
   git clone <your-repo-url>
   cd janhit-mer-autofill
   python -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   copy .env.example .env
   ```
2. Double-click **`Start_MER_Helper.bat`** (or run in PowerShell):
   ```powershell
   .\.venv\Scripts\python.exe run.py
   ```
2. If Windows Defender Firewall asks to allow Python on **Private Networks**, click **Allow** so phones on your home Wi-Fi can connect.
3. Click **Settings & Gemini Key** in the top-right to paste your Gemini API key from `https://aistudio.google.com/apikey`.

## Run Tests

```powershell
.\.venv\Scripts\python.exe -m pytest -v
```
