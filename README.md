# Janhit UP Medical Reimbursement (MER) Helper | चिकित्सा प्रतिपूर्ति फॉर्म सहायक

Elder-friendly, bilingual (**English + हिन्दी**) local web application and Playwright Chrome automation assistant for the Uttar Pradesh Government **Janhit Swasthya Portal** (`https://janhit.dgmhup.in/online/MER/`).

Designed so applicants and family members (including elders without soft copies) can photograph physical papers, verify photo clarity, prepare portal-ready A4 PDFs under 5 MB, check every mandatory document against their claim scenario, verify extracted details manually for gaps, and auto-fill Pages 1, 2, and 3 in Google Chrome while keeping **CAPTCHA** and **final Submit** firmly in human hands.

---

## Visual Walkthrough

### 1. Choose Claim Type & Track Mandatory Documents (Step 1A & 1B)

![Step 1 Mandatory Document Checklist](docs/screenshots/01_step1_checklist.png)

- **Bilingual & Elder-Friendly Bar (Top Header)**: Instantly switch between **Both / दोनों**, **English**, or **हिन्दी**, adjust text scale (**A- / A / A+**), play **🔊 Listen Instructions / निर्देश सुनें** audio guidance, or open **Settings & Gemini Key**.
- **Scenario Selector (Step 1A)**: Pick `OPD / IPD / Both`, `Self / Dependent`, `Within UP / Outside UP`, and `Signed Forwarding Letter Available?` — the mandatory checklist automatically updates (e.g., `Appendix-A` for Dependents, `Certificate-B` + `Discharge Summary` for IPD, `Format-1` vs `Format-2` by location).
- **Completion Gate (Step 1B)**: Every row provides direct **📷 Photo** and **📁 Upload** buttons plus official blank form download links. Uploaded slots turn green (**✅ Completed / पूरा हो गया**), while **✨ Read All Papers & Verify Data** remains locked until all mandatory papers are completed.

---

### 2. Bulk Upload All Papers at Once & Auto-Segregate into Checklist

![Bulk Auto-Segregate and Completed Progress](docs/screenshots/02_bulk_segregate_completed.png)

- **Drag & Drop All Papers Together**: In **Or Bulk Upload All Files Together**, users can drop all scanned PDFs/images at once instead of picking row by row.
- **Smart Auto-Segregation**: When enabled (default), Gemini Vision (`gemini-3.5-flash-lite`) — with filename keyword fallback if offline — identifies each file (PPO/ID Card, Prescription, Pharmacy/Lab Bills, Forwarding Letter, Appendix-A/C, Certificate-A/B, Format-1/2/4, etc.), marks matching mandatory rows **Completed**, and warns if any remaining mandatory documents are still missing before full extraction is allowed.
- **Manual Slot Override**: Every file row includes a bilingual dropdown to assign or change its document slot at any time.

---

### 3. Capture Photos from Phone or Webcam with Instant Clarity Check (`/phone`)

![Mobile Phone Document Camera and Clarity Check](docs/screenshots/05_phone_camera_scanner.png)

- **No Scanner Needed**: Click **📱 Use Phone Camera (QR)** in Step 1A to scan a QR code from any phone on the same Wi-Fi (`http://<YOUR-LAN-IP>:8765/phone`), or capture directly on a laptop webcam.
- **Clarity Analyzer**: Automatically checks **blur**, **dark lighting**, **flash glare**, **low contrast**, and **resolution** (with optional Gemini Vision readability verification) and prompts **Retake Photo** in plain English + Hindi if unreadable.
- **Portal-Ready A4 PDF Formatting**: Preview and toggle **Color Clean**, **B&W Crisp Text**, or **Original**, then save directly as a `<= 5 MB` A4 PDF with portal-safe alphanumeric filenames that sync automatically to the laptop checklist.

---

### 4. Verify Extracted Data & Fill Missing Fields Manually (Step 2)

![Step 2 Missing Data Verification and Review Tabs](docs/screenshots/03_step2_verify_and_review.png)

- **Completeness Verification Gate**: After reading all mandatory documents with Gemini, `verify_claim_data()` checks all required Employee, Office, Patient, Hospital, Treatment, and Bill fields.
- **Guided Manual Prompts**: Any field missing or unreadable in the uploaded scans is surfaced in an amber alert card (`#dataVerifyCard`) with bilingual prompts and two-way syncing into the review tabs (**1. Employee & Office**, **2. Patient & Hospital**, **3. Bills & Dates**, **4. Attached PDFs**).
- **Proceed Guard**: **Next: Auto-Fill Website →** checks completeness before advancing to Step 3.

---

### 5. Assisted Chrome Portal Auto-Fill (Step 3 — Stops Before Submit)

![Step 3 Assisted Chrome Autofill Guide](docs/screenshots/04_step3_autofill_launch.png)

- **Human-in-the-Loop Portal Safety**:
  1. Launches visible Google Chrome (`https://janhit.dgmhup.in/online/`).
  2. **Pauses at login** so you enter the image **CAPTCHA** and click Login yourself (never bypassed).
  3. Automatically fills Page 1, handles known portal quirks (`Binddirtrt` reset protection, `#departmentId` fallback, `SaveStep1_MER` transition, readonly datepickers), maps treatment diagnoses to the 122 portal categories, enters Page 2 bill line items, and attaches Page 3 PDFs (`Appendix-A/C`, `Certificate-A/B`, `Format-1/2/4`).
  4. **Pauses before final Submit** so you can review every page directly on the government portal.

---

## Setup & Launch

1. **Clone and install** (Windows PowerShell):
   ```powershell
   git clone https://github.com/shubhanshu2712/janhit-mer-autofill.git
   cd janhit-mer-autofill
   python -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   copy .env.example .env
   ```
2. **Start the app**: Double-click **`Start_MER_Helper.bat`** or run:
   ```powershell
   .\.venv\Scripts\python.exe run.py
   ```
3. **Open in browser**: Go to `http://127.0.0.1:8765`.
   - Click **Settings & Gemini Key** in the top-right to paste your free Gemini API key from `https://aistudio.google.com/apikey`.
   - If Windows Defender Firewall prompts on first launch, allow Python on **Private Networks** so phones on your Wi-Fi can connect via `/phone`.

---

## Run Tests

```powershell
.\.venv\Scripts\python.exe -m pytest -v
```
