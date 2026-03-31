# 🌿 EcoLink – Smart Waste Exchange Platform

> Turning waste into value through smart matching.

A hackathon-ready full-stack web app that connects waste producers (restaurants, bakeries, shops) with buyers (recyclers, farms, compost units) using a smart matching algorithm.

---

## 📁 Project Structure

```
ecolink/
├── app.py                  ← Flask backend (main server file)
├── requirements.txt        ← Python dependencies
├── waste_data.csv          ← Auto-created when first waste is listed
├── buyer_data.csv          ← Auto-created when first buyer registers
├── templates/
│   ├── base.html           ← Navbar + footer (shared layout)
│   ├── index.html          ← Landing page
│   ├── producer.html       ← Waste producer registration form
│   ├── buyer.html          ← Buyer registration form
│   ├── match.html          ← Smart matching results page
│   └── dashboard.html      ← Analytics dashboard
└── static/
    └── style.css           ← All styling
```

---

## ⚙️ Setup & Installation (Step by Step)

### Step 1: Install Python
Make sure Python is installed. Open your terminal / command prompt and run:
```bash
python --version
```
If not installed, download from: https://python.org/downloads

---

### Step 2: Download / Extract Project
Save all files in a folder called `ecolink` on your Desktop or anywhere convenient.

---

### Step 3: Open Terminal in That Folder
- **Windows**: Open the `ecolink` folder → right-click → "Open in Terminal" or type `cmd` in the address bar
- **Mac/Linux**: `cd ~/Desktop/ecolink`

---

### Step 4: Install Flask
```bash
pip install flask
```
Or if using requirements.txt:
```bash
pip install -r requirements.txt
```

---

### Step 5: Run the Server
```bash
python app.py
```
You should see:
```
* Running on http://127.0.0.1:5000
* Debug mode: on
```

---

### Step 6: Open in Browser
Open your browser and go to:
```
http://localhost:5000
```

---

## 🖥️ Pages & URLs

| Page | URL |
|------|-----|
| Landing Page | http://localhost:5000/ |
| List Waste | http://localhost:5000/producer |
| Register Buyer | http://localhost:5000/buyer |
| Smart Match | http://localhost:5000/match |
| Dashboard | http://localhost:5000/dashboard |

---

## 🧮 Matching Formula

```
Match Score:
  Type Match     = +50 points
  Capacity OK    = +30 points
  Location Match = +20 points
  
Revenue = Quantity (kg) × ₹5
CO₂ Saved = Quantity (kg) × 2 kg
```

---

## ✅ Features

- [x] Landing page with hero, stats, how-it-works
- [x] Waste producer registration form
- [x] Buyer registration form
- [x] Smart matching algorithm (type + capacity + location)
- [x] Match score % display with visual ring
- [x] Revenue & CO₂ savings estimates
- [x] Dashboard with tables & KPI cards
- [x] Responsive design (mobile + desktop)
- [x] CSV-based persistent storage
- [x] Auto-creates CSV files on first run

---

## 🎨 Tech Stack

- **Frontend**: HTML5, CSS3, JavaScript (vanilla)
- **Backend**: Python Flask
- **Database**: CSV flat files
- **Fonts**: Syne + DM Sans (Google Fonts)
- **Design**: Custom CSS (no Bootstrap needed)

---

Made with ♻️ for the planet.
