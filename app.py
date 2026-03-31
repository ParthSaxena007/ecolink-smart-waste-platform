from flask import Flask, render_template, request, redirect, url_for, jsonify
import csv
import os
from datetime import datetime

app = Flask(__name__)

WASTE_CSV = 'waste_data.csv'
BUYER_CSV = 'buyer_data.csv'

WASTE_HEADERS = ['id', 'business_name', 'waste_type', 'quantity', 'location', 'contact', 'timestamp']
BUYER_HEADERS = ['id', 'buyer_name', 'accepted_waste_type', 'capacity', 'location', 'contact', 'timestamp']


def init_csv(filepath, headers):
    if not os.path.exists(filepath):
        with open(filepath, 'w', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=headers)
            writer.writeheader()


def read_csv(filepath, headers):
    init_csv(filepath, headers)
    rows = []
    with open(filepath, 'r', newline='') as f:
        reader = csv.DictReader(f)
        for row in reader:
            rows.append(row)
    return rows


def write_csv(filepath, headers, row_data):
    init_csv(filepath, headers)
    rows = read_csv(filepath, headers)
    new_id = len(rows) + 1
    row_data['id'] = new_id
    row_data['timestamp'] = datetime.now().strftime('%Y-%m-%d %H:%M')
    with open(filepath, 'a', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=headers)
        writer.writerow(row_data)
    return new_id


def compute_match_score(waste, buyer):
    score = 0
    # Type match is mandatory
    if waste['waste_type'].lower() != buyer['accepted_waste_type'].lower():
        return None
    score += 50  # type match
    # Capacity check
    try:
        if float(buyer['capacity']) >= float(waste['quantity']):
            score += 30
        else:
            score += 10
    except:
        score += 10
    # Location match
    if waste['location'].strip().lower() == buyer['location'].strip().lower():
        score += 20
    else:
        score += 5
    return score


@app.route('/')
def index():
    wastes = read_csv(WASTE_CSV, WASTE_HEADERS)
    buyers = read_csv(BUYER_CSV, BUYER_HEADERS)
    total_waste_kg = sum(float(w['quantity']) for w in wastes if w['quantity'])
    co2_saved = total_waste_kg * 2
    return render_template('index.html',
                           total_waste=len(wastes),
                           total_buyers=len(buyers),
                           total_waste_kg=round(total_waste_kg, 1),
                           co2_saved=round(co2_saved, 1))


@app.route('/producer', methods=['GET', 'POST'])
def producer():
    success = False
    if request.method == 'POST':
        data = {
            'business_name': request.form.get('business_name', '').strip(),
            'waste_type': request.form.get('waste_type', '').strip(),
            'quantity': request.form.get('quantity', '').strip(),
            'location': request.form.get('location', '').strip(),
            'contact': request.form.get('contact', '').strip(),
        }
        write_csv(WASTE_CSV, WASTE_HEADERS, data)
        success = True
    return render_template('producer.html', success=success)


@app.route('/buyer', methods=['GET', 'POST'])
def buyer():
    success = False
    if request.method == 'POST':
        data = {
            'buyer_name': request.form.get('buyer_name', '').strip(),
            'accepted_waste_type': request.form.get('accepted_waste_type', '').strip(),
            'capacity': request.form.get('capacity', '').strip(),
            'location': request.form.get('location', '').strip(),
            'contact': request.form.get('contact', '').strip(),
        }
        write_csv(BUYER_CSV, BUYER_HEADERS, data)
        success = True
    return render_template('buyer.html', success=success)


@app.route('/match')
def match():
    wastes = read_csv(WASTE_CSV, WASTE_HEADERS)
    buyers = read_csv(BUYER_CSV, BUYER_HEADERS)
    matches = []

    for waste in wastes:
        best_buyer = None
        best_score = 0
        for buyer in buyers:
            score = compute_match_score(waste, buyer)
            if score and score > best_score:
                best_score = score
                best_buyer = buyer

        try:
            qty = float(waste['quantity'])
        except:
            qty = 0

        revenue = round(qty * 5, 2)
        co2 = round(qty * 2, 2)

        matches.append({
            'waste': waste,
            'best_buyer': best_buyer,
            'score': best_score,
            'revenue': revenue,
            'co2': co2,
            'matched': best_buyer is not None
        })

    return render_template('match.html', matches=matches)


@app.route('/dashboard')
def dashboard():
    wastes = read_csv(WASTE_CSV, WASTE_HEADERS)
    buyers = read_csv(BUYER_CSV, BUYER_HEADERS)
    total_waste_kg = sum(float(w['quantity']) for w in wastes if w['quantity'])
    co2_saved = total_waste_kg * 2
    revenue = total_waste_kg * 5
    return render_template('dashboard.html',
                           wastes=wastes,
                           buyers=buyers,
                           total_waste_kg=round(total_waste_kg, 1),
                           co2_saved=round(co2_saved, 1),
                           revenue=round(revenue, 1))


if __name__ == '__main__':
    init_csv(WASTE_CSV, WASTE_HEADERS)
    init_csv(BUYER_CSV, BUYER_HEADERS)
    app.run(debug=True)
