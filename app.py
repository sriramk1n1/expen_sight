import os
from flask import Flask, render_template_string, request, redirect, url_for, flash, jsonify
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, logout_user, current_user, login_required
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime, date, timedelta
from sqlalchemy import func, distinct, extract
import calendar
from collections import defaultdict

# Get the absolute path of the directory where the script is located
basedir = os.path.abspath(os.path.dirname(__file__))

# --- App Initialization ---
app = Flask(__name__)
app.config['SECRET_KEY'] = 'a_very_secret_key_that_is_hard_to_guess'
# Use an absolute path for the database file
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///' + os.path.join(basedir, 'expenses.db')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'
login_manager.login_message_category = 'info'

# --- Database Models ---
class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(150), unique=True, nullable=False)
    password = db.Column(db.String(150), nullable=False)
    expenses = db.relationship('Expense', backref='owner', lazy=True)

class Expense(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    date = db.Column(db.Date, nullable=False, default=date.today)
    amount = db.Column(db.Float, nullable=False)
    category = db.Column(db.String(100), nullable=False)
    description = db.Column(db.String(200))
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# --- Unified HTML & CSS Template ---

HTML_TEMPLATE = """
<!DOCTYPE html>
<html lang="en" data-theme="night">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{{ title }} - ExpenSight</title>
    <link href="https://cdn.jsdelivr.net/npm/daisyui@4.10.1/dist/full.min.css" rel="stylesheet" type="text/css" />
    <script src="https://cdn.tailwindcss.com"></script>
    <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
    <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap" rel="stylesheet">
    <style>
        body { font-family: 'Inter', sans-serif; }
        .chart-message {
            display: flex;
            align-items: center;
            justify-content: center;
            height: 100%;
            width: 100%;
            text-align: center;
            padding: 1rem;
        }
        /* Custom scrollbar for a more integrated feel */
        ::-webkit-scrollbar { width: 8px; }
        ::-webkit-scrollbar-track { background: hsl(var(--b2)); }
        ::-webkit-scrollbar-thumb { background: hsl(var(--b3)); border-radius: 4px; }
        ::-webkit-scrollbar-thumb:hover { background: hsl(var(--bc)/.5); }
    </style>
</head>
<body>
    <div class="min-h-screen bg-base-200 text-base-content">

        {% if page == 'dashboard' %}
        
        <div class="drawer lg:drawer-open">
            <input id="my-drawer-2" type="checkbox" class="drawer-toggle" />
            
            <div class="drawer-content flex flex-col">
                <header class="sticky top-0 z-30 flex h-16 w-full justify-center bg-opacity-90 backdrop-blur transition-all duration-100 bg-base-100 text-base-content shadow-sm">
                    <nav class="navbar w-full">
                        <div class="flex flex-1 md:gap-1 lg:gap-2">
                            <label for="my-drawer-2" class="btn btn-square btn-ghost drawer-button lg:hidden">
                                <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" class="inline-block w-6 h-6 stroke-current"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 6h16M4 12h16M4 18h16"></path></svg>
                            </label>
                            <span class="font-bold text-lg hidden md:inline">Dashboard</span>
                        </div> 
                        <div class="flex-0">
                           <span class="text-sm opacity-70 mr-4">Welcome, {{ current_user.username }}!</span>
                           <a href="{{ url_for('logout') }}" class="btn btn-sm btn-outline btn-error">Logout</a>
                        </div>
                    </nav>
                </header>

                <main class="flex-1 overflow-y-auto p-4 md:p-6 lg:p-8">
                    {% with messages = get_flashed_messages(with_categories=true) %}
                        {% if messages %}
                            {% for category, message in messages %}
                            <div role="alert" class="alert alert-{{ 'error' if category == 'danger' else category }} mb-6 shadow-md">
                                <svg xmlns="http://www.w3.org/2000/svg" class="stroke-current shrink-0 h-6 w-6" fill="none" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z" /></svg>
                                <span>{{ message }}</span>
                            </div>
                            {% endfor %}
                        {% endif %}
                    {% endwith %}

                    <div class="grid grid-cols-1 md:grid-cols-3 gap-6 mb-8">
                        <div class="stats shadow bg-base-100"><div class="stat"><div class="stat-figure text-error"><svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke-width="1.5" stroke="currentColor" class="w-8 h-8"><path stroke-linecap="round" stroke-linejoin="round" d="M12 3v2.25m6.364.386l-1.591 1.591M21 12h-2.25m-.386 6.364l-1.591-1.591M12 18.75V21m-4.773-4.227l-1.591 1.591M5.25 12H3m4.227-4.773L5.636 5.636M15.75 12a3.75 3.75 0 11-7.5 0 3.75 3.75 0 017.5 0z" /></svg></div><div class="stat-title">Today's Spending</div><div class="stat-value text-error">₹{{ "%.2f"|format(stats['today_spending']) }}</div></div></div>
                        <div class="stats shadow bg-base-100"><div class="stat"><div class="stat-figure text-info"><svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke-width="1.5" stroke="currentColor" class="w-8 h-8"><path stroke-linecap="round" stroke-linejoin="round" d="M6.75 3v2.25M17.25 3v2.25M3 18.75V7.5a2.25 2.25 0 012.25-2.25h13.5A2.25 2.25 0 0121 7.5v11.25m-18 0A2.25 2.25 0 005.25 21h13.5A2.25 2.25 0 0021 18.75m-18 0h18M3 12h18" /></svg></div><div class="stat-title">This Month</div><div class="stat-value text-info">₹{{ "%.2f"|format(stats['total_month']) }}</div></div></div>
                        <div class="stats shadow bg-base-100"><div class="stat"><div class="stat-figure text-success"><svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" class="inline-block w-8 h-8 stroke-current"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 19v-6a2 2 0 00-2-2H5a2 2 0 00-2 2v6a2 2 0 002 2h2a2 2 0 002-2zm0 0V9a2 2 0 012-2h2a2 2 0 012 2v10m-6 0a2 2 0 002 2h2a2 2 0 002-2m0 0V5a2 2 0 012-2h2a2 2 0 012 2v14a2 2 0 01-2 2h-2a2 2 0 01-2-2z"></path></svg></div><div class="stat-title">Projected Total</div><div class="stat-value text-success">₹{{ "%.2f"|format(stats['projected_monthly_total']) }}</div></div></div>
                    </div>
                    
                    <div class="grid grid-cols-1 lg:grid-cols-2 gap-8 mb-8">
                        <div class="card bg-base-100 shadow-xl"><div class="card-body"><h3 class="card-title mb-4">6-Month Spending Trend</h3><div class="h-80 w-full" id="monthlyBarChart-container"><canvas id="monthlyBarChart"></canvas></div></div></div>
                        <div class="card bg-base-100 shadow-xl"><div class="card-body"><h3 class="card-title mb-4">Monthly Pacing</h3><div class="h-80 w-full" id="pacingChart-container"><canvas id="pacingChart"></canvas></div></div></div>
                    </div>
                    
                    <div class="card bg-base-100 shadow-xl mb-8">
                        <div class="card-body">
                            <h3 class="card-title mb-4">Daily Spending for {{ month_names[selected_month] }}</h3>
                            <div class="h-80 w-full" id="dailyLineChart-container"><canvas id="dailyLineChart"></canvas></div>
                        </div>
                    </div>

                    <div class="card bg-base-100 shadow-xl mb-8">
                        <div class="card-body">
                            <h2 class="card-title">Financial Summary for {{ month_names[selected_month] }} {{ selected_year }}</h2>
                            <div class="overflow-x-auto"><table class="table table-zebra table-sm"><thead><tr><th>Category</th><th>Total</th><th>Avg/Day</th><th>Projected</th></tr></thead><tbody>{% for item in stats['summary'] %}<tr><td class="font-medium">{{ item.name }}</td><td>₹{{ "%.2f"|format(item.total) }}</td><td>₹{{ "%.2f"|format(item.avg) }}</td><td class="font-medium text-success">{% if item.projected > 0 %}₹{{ "%.2f"|format(item.projected) }}{% else %}-{% endif %}</td></tr>{% endfor %}</tbody></table></div>
                        </div>
                    </div>
                    
                    <div class="card bg-base-100 shadow-xl">
                        <div class="card-body">
                            <div class="flex flex-wrap justify-between items-center mb-4 gap-4">
                                <h2 class="card-title">{% if view == 'today' %}Today's Expenses{% else %}Expense Log for {{ month_names[selected_month] }}{% endif %}</h2>
                                <div class="btn-group">
                                    <a href="{{ url_for('dashboard', month=selected_month, year=selected_year, view='today') }}" class="btn btn-sm {% if view == 'today' %} btn-primary {% else %} btn-outline btn-primary {% endif %}">Today</a>
                                    <a href="{{ url_for('dashboard', month=selected_month, year=selected_year, view='all') }}" class="btn btn-sm {% if view == 'all' %} btn-primary {% else %} btn-outline btn-primary {% endif %}">All This Month</a>
                                </div>
                            </div>
                            <div class="overflow-x-auto"><table class="table table-zebra table-sm"><thead><tr><th>Date</th><th>Amount</th><th>Category</th><th>Description</th><th>Actions</th></tr></thead><tbody>{% for expense in expenses %}<tr><td>{{ expense.date.strftime('%d %b') }}</td><td class="font-medium">₹{{ "%.2f"|format(expense.amount) }}</td><td>{{ expense.category }}</td><td>{{ expense.description or '' }}</td><td class="space-x-2"><button onclick="openEditModal({{ expense.id }}, '{{ expense.date.isoformat() }}', {{ expense.amount }}, '{{ expense.category }}', '{{ expense.description or '' }}')" class="btn btn-xs btn-outline btn-info">Edit</button><a href="{{ url_for('delete_expense', expense_id=expense.id) }}" class="btn btn-xs btn-outline btn-error" onclick="return confirm('Are you sure?')">Del</a></td></tr>{% else %}<tr><td colspan="5" class="text-center py-8 opacity-60">No expenses recorded for this period.</td></tr>{% endfor %}</tbody></table></div>
                        </div>
                    </div>

                </main>
            </div> 
            
            <div class="drawer-side">
                <label for="my-drawer-2" aria-label="close sidebar" class="drawer-overlay"></label> 
                <div class="menu p-4 w-80 min-h-full bg-base-100 text-base-content">
                    <div class="flex items-center gap-2 p-4">
                        <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke-width="2" stroke="currentColor" class="h-8 w-8 text-primary">
                            <path stroke-linecap="round" stroke-linejoin="round" d="M15 8.25H9m6 3H9m3 6.75h-3a3.375 3.375 0 01-3.375-3.375V11.25a3.375 3.375 0 013.375-3.375h3.75a3.375 3.375 0 013.375 3.375v1.875a3.375 3.375 0 01-3.375 3.375Z" />
                        </svg>
                        <span class="font-bold text-2xl">ExpenSight</span>
                    </div>
                    
                    <div class="divider mt-4">Date Filter</div>
                    <form method="GET" action="{{ url_for('dashboard') }}" class="p-2 space-y-2">
                        <div class="form-control"><label class="label"><span class="label-text">Month</span></label><select name="month" class="select select-bordered select-sm">{% for i in range(1, 13) %}<option value="{{ i }}" {% if i == selected_month %}selected{% endif %}>{{ month_names[i] }}</option>{% endfor %}</select></div>
                        <div class="form-control"><label class="label"><span class="label-text">Year</span></label><select name="year" class="select select-bordered select-sm">{% for y in range(current_year, current_year-5, -1) %}<option value="{{ y }}" {% if y == selected_year %}selected{% endif %}>{{ y }}</option>{% endfor %}</select></div>
                        <button type="submit" class="btn btn-primary btn-sm w-full mt-2">View</button>
                    </form>

                    <div class="divider mt-4">Log Expense</div>
                    <form method="POST" action="{{ url_for('add_expense') }}" class="p-2 space-y-2">
                        <div class="form-control"><label class="label"><span class="label-text">Date</span></label><input type="date" name="date" class="input input-bordered input-sm" value="{{ today_iso }}" required></div>
                        <div class="form-control"><label class="label"><span class="label-text">Amount (₹)</span></label><input type="number" name="amount" step="0.01" class="input input-bordered input-sm" required></div>
                        <div class="form-control"><label class="label"><span class="label-text">Category</span></label><select name="category" class="select select-bordered select-sm" required>{% for c in categories %}<option value="{{ c }}">{{ c }}</option>{% endfor %}</select></div>
                        <div class="form-control"><label class="label"><span class="label-text">Description</span></label><input type="text" name="description" class="input input-bordered input-sm"></div>
                        <button type="submit" class="btn btn-success w-full mt-2">Add Expense</button>
                    </form>
                </div>
            </div>
        </div>

        <dialog id="editModal" class="modal">
            <div class="modal-box">
                <h3 class="font-bold text-lg">Edit Expense</h3>
                <form id="editForm" method="POST">
                    <div class="py-4 space-y-4">
                        <div class="form-control w-full"><label class="label"><span class="label-text">Date</span></label><input type="date" name="date" id="edit_date" class="input input-bordered w-full" required></div>
                        <div class="form-control w-full"><label class="label"><span class="label-text">Amount (₹)</span></label><input type="number" name="amount" id="edit_amount" step="0.01" class="input input-bordered w-full" required></div>
                        <div class="form-control w-full"><label class="label"><span class="label-text">Category</span></label><select name="category" id="edit_category" class="select select-bordered w-full" required>{% for c in categories %}<option value="{{ c }}">{{ c }}</option>{% endfor %}</select></div>
                        <div class="form-control w-full"><label class="label"><span class="label-text">Description</span></label><input type="text" name="description" id="edit_description" class="input input-bordered w-full"></div>
                    </div>
                    <div class="modal-action">
                        <button type="button" class="btn" onclick="document.getElementById('editModal').close()">Cancel</button>
                        <button type="submit" class="btn btn-primary">Update</button>
                    </div>
                </form>
            </div>
        </dialog>

        <script>
            function openEditModal(id, date, amount, category, description) { 
                const form = document.getElementById('editForm'); 
                form.action = '/edit_expense/' + id; 
                document.getElementById('edit_date').value = date; 
                document.getElementById('edit_amount').value = amount; 
                document.getElementById('edit_category').value = category; 
                document.getElementById('edit_description').value = description || ''; 
                document.getElementById('editModal').showModal(); 
            }

            window.expenseCharts = {};

            async function renderChart(config) {
                const container = document.getElementById(`${config.id}-container`);
                if (!container) return;
                const noDataMessage = `<div class="chart-message"><p class="opacity-60">No data available for this chart</p></div>`;
                const errorMessage = `<div class="chart-message"><p class="text-error">Could not load chart</p></div>`;

                try {
                    const response = await fetch(config.url);
                    if (!response.ok) throw new Error(`HTTP error! status: ${response.status}`);
                    const data = await response.json();

                    if (window.expenseCharts[config.id]) window.expenseCharts[config.id].destroy();
                    const isDataEmpty = !data.labels || data.labels.length === 0 || (data.values && data.values.length === 0 && (!data.datasets || data.datasets.every(ds => ds.data.length === 0)));

                    if (isDataEmpty) {
                        container.innerHTML = noDataMessage;
                        return;
                    }

                    container.innerHTML = `<canvas id="${config.id}"></canvas>`;
                    const ctx = document.getElementById(config.id).getContext('2d');
                    const chartJsConfig = getChartJsConfig(config.type, data);
                    window.expenseCharts[config.id] = new Chart(ctx, chartJsConfig);
                } catch (error) {
                    console.error(`Chart Error (${config.id}):`, error);
                    container.innerHTML = errorMessage;
                }
            }
            
            function getChartJsConfig(type, data) {
                const textColor = '#a6adbb';
                const gridColor = 'hsl(var(--b3))';
                const chartColors = { bar: '#16a34a', line1: '#3b82f6', line2: '#ec4899' };

                const commonOptions = {
                    responsive: true,
                    maintainAspectRatio: false,
                    scales: {
                        y: { beginAtZero: true, grid: { color: gridColor }, ticks: { color: textColor } },
                        x: { grid: { color: gridColor }, ticks: { color: textColor } }
                    },
                    plugins: { legend: { labels: { color: textColor } } }
                };

                switch (type) {
                    case 'bar':
                        return { type: 'bar', data: { labels: data.labels, datasets: [{ label: 'Total Spending', data: data.values, backgroundColor: chartColors.bar, borderRadius: 3 }] }, options: { ...commonOptions, plugins: { legend: { display: false } } } };
                    case 'pacing':
                        const lineDatasets = data.datasets.map((ds, i) => ({ ...ds, borderColor: i === 0 ? chartColors.line1 : chartColors.line2, backgroundColor: (i === 0 ? chartColors.line1 : chartColors.line2) + '33', tension: 0.3, pointRadius: 2, fill: false }));
                        return { type: 'line', data: { labels: data.labels, datasets: lineDatasets }, options: { ...commonOptions, plugins: { legend: { ...commonOptions.plugins.legend, position: 'top' } } } };
                    case 'daily_line':
                        return { type: 'line', data: { labels: data.labels, datasets: [{ label: 'Daily Spending', data: data.values, borderColor: chartColors.line1, backgroundColor: chartColors.line1 + '33', tension: 0.3, fill: true, pointRadius: 1 }] }, options: { ...commonOptions, plugins: { legend: { display: false } } } };
                    default: return {};
                }
            }

            document.addEventListener('DOMContentLoaded', () => {
                const chartConfigs = [
                    { id: 'monthlyBarChart', type: 'bar', url: `/chart-data?type=bar` },
                    { id: 'pacingChart', type: 'pacing', url: `/chart-data?type=pacing&month={{ selected_month }}&year={{ selected_year }}` },
                    { id: 'dailyLineChart', type: 'daily_line', url: `/chart-data?type=daily_line&month={{ selected_month }}&year={{ selected_year }}` }
                ];
                chartConfigs.forEach(renderChart);
            });
        </script>

        {% else %}
        <div class="hero min-h-screen bg-base-200">
            <div class="hero-content flex-col lg:flex-row-reverse">
                <div class="text-center lg:text-left">
                    <h1 class="text-5xl font-bold">{{ title }} to ExpenSight!</h1>
                    <p class="py-6">Gain powerful insights into your spending habits. Our professional-grade tools help you track, analyze, and take control of your financial future.</p>
                </div>
                <div class="card shrink-0 w-full max-w-sm shadow-2xl bg-base-100">
                    <form method="POST" action="" class="card-body">
                        {% with messages = get_flashed_messages(with_categories=true) %} {% if messages %}
                            {% for category, message in messages %} <div role="alert" class="alert alert-{{ 'error' if category == 'danger' else category }} mb-2"><svg xmlns="http://www.w3.org/2000/svg" class="stroke-current shrink-0 h-6 w-6" fill="none" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M10 14l2-2m0 0l2-2m-2 2l-2-2m2 2l2 2m7-2a9 9 0 11-18 0 9 9 0 0118 0z" /></svg><span>{{ message }}</span></div> {% endfor %}
                        {% endif %} {% endwith %}
                        <div class="form-control"><label class="label"><span class="label-text">Username</span></label><input type="text" name="username" class="input input-bordered" required></div>
                        <div class="form-control"><label class="label"><span class="label-text">Password</span></label><input type="password" name="password" class="input input-bordered" required></div>
                        <div class="form-control mt-6"><button type="submit" class="btn btn-primary">{{ title }}</button></div>
                        <div class="divider text-sm"></div>
                        <p class="text-center text-sm">
                            {% if title == 'Login' %}Don't have an account? <a href="{{ url_for('signup') }}" class="link link-primary">Sign Up</a>
                            {% else %}Already have an account? <a href="{{ url_for('login') }}" class="link link-primary">Login</a>{% endif %}
                        </p>
                    </form>
                </div>
            </div>
        </div>
        {% endif %}
    </div>
</body>
</html>
"""

# --- Flask Routes ---

@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        user = User.query.filter_by(username=username).first()
        if user and check_password_hash(user.password, password):
            login_user(user, remember=True)
            return redirect(url_for('dashboard'))
        else:
            flash('Login Unsuccessful. Please check username and password', 'danger')
    return render_template_string(HTML_TEMPLATE, page='login', title='Login')


@app.route('/signup', methods=['GET', 'POST'])
def signup():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        
        user_exists = User.query.filter_by(username=username).first()
        if user_exists:
            flash('Username already exists. Please choose a different one.', 'danger')
            return redirect(url_for('signup'))

        hashed_password = generate_password_hash(password, method='pbkdf2:sha256')
        new_user = User(username=username, password=hashed_password)
        db.session.add(new_user)
        db.session.commit()
        flash('Your account has been created! You are now able to log in', 'success')
        return redirect(url_for('login'))
    return render_template_string(HTML_TEMPLATE, page='signup', title='Sign Up')

@app.route('/logout')
def logout():
    logout_user()
    return redirect(url_for('login'))

@app.route('/')
@login_required
def dashboard():
    today = date.today()
    # BACKEND CHANGE: Default view is now 'today' instead of 'all'
    view = request.args.get('view', 'today')
    
    try:
        selected_month = int(request.args.get('month', today.month))
        selected_year = int(request.args.get('year', today.year))
    except (ValueError, TypeError):
        selected_month = today.month
        selected_year = today.year
    
    if view == 'today':
        expenses = Expense.query.filter(Expense.user_id == current_user.id, Expense.date == today).order_by(Expense.date.desc()).all()
    else:
        start_date = date(selected_year, selected_month, 1)
        end_date = date(selected_year, selected_month, calendar.monthrange(selected_year, selected_month)[1])
        expenses = Expense.query.filter(Expense.user_id == current_user.id, Expense.date.between(start_date, end_date)).order_by(Expense.date.desc()).all()
    
    stats = get_dashboard_stats(selected_month, selected_year)

    categories = ['Food (Morning)', 'Food (Afternoon)', 'Food (Evening)', 'Food (Night)', 'Food (Additional)', 'Groceries', 'Essentials', 'Travel', 'Bills', 'Shopping', 'Entertainment', 'Health', 'One-time Purchase', 'Rent', 'Electricity', 'Water', 'Other']
    
    month_names = {i: calendar.month_name[i] for i in range(1, 13)}

    return render_template_string(
        HTML_TEMPLATE, page='dashboard', title='Dashboard', expenses=expenses, categories=categories,
        today_iso=today.isoformat(), stats=stats, selected_month=selected_month, selected_year=selected_year,
        month_names=month_names, current_year=today.year, view=view
    )

@app.route('/add_expense', methods=['POST'])
@login_required
def add_expense():
    try:
        expense_date = datetime.strptime(request.form['date'], '%Y-%m-%d').date()
        new_expense = Expense(
            date=expense_date, amount=float(request.form['amount']), category=request.form['category'],
            description=request.form.get('description'), user_id=current_user.id
        )
        db.session.add(new_expense)
        db.session.commit()
        flash('Expense added successfully!', 'success')
    except Exception as e:
        flash(f'Error adding expense: {e}', 'danger')
    return redirect(url_for('dashboard'))

@app.route('/edit_expense/<int:expense_id>', methods=['POST'])
@login_required
def edit_expense(expense_id):
    expense = Expense.query.get_or_404(expense_id)
    if expense.user_id != current_user.id: return 'Unauthorized', 403
    try:
        expense.date = datetime.strptime(request.form['date'], '%Y-%m-%d').date()
        expense.amount = float(request.form['amount'])
        expense.category = request.form['category']
        expense.description = request.form.get('description')
        db.session.commit()
        flash('Expense updated successfully!', 'success')
    except Exception as e:
        flash(f'Error updating expense: {e}', 'danger')
    return redirect(request.referrer or url_for('dashboard'))

@app.route('/delete_expense/<int:expense_id>')
@login_required
def delete_expense(expense_id):
    expense = Expense.query.get_or_404(expense_id)
    if expense.user_id != current_user.id: return 'Unauthorized', 403
    db.session.delete(expense)
    db.session.commit()
    flash('Expense deleted successfully!', 'success')
    return redirect(request.referrer or url_for('dashboard'))

# --- API Endpoint for Chart Data ---
@app.route('/chart-data')
@login_required
def chart_data():
    chart_type = request.args.get('type')
    today = date.today()
    try:
        month = int(request.args.get('month', today.month))
        year = int(request.args.get('year', today.year))
    except (ValueError, TypeError):
        month, year = today.month, today.year

    if chart_type == 'bar':
        labels, values = [], []
        for i in range(5, -1, -1):
            target_date = _month_delta(i)
            s = date(target_date.year, target_date.month, 1)
            e = date(target_date.year, target_date.month, calendar.monthrange(target_date.year, target_date.month)[1])
            total = db.session.query(func.sum(Expense.amount)).filter(Expense.user_id == current_user.id, Expense.date.between(s, e)).scalar() or 0
            labels.append(target_date.strftime('%b %Y'))
            values.append(total)
        return jsonify({'labels': labels, 'values': values})
    
    if chart_type == 'pacing':
        return jsonify(get_pacing_chart_data(current_user.id, year, month))
    
    if chart_type == 'daily_line':
        return jsonify(get_daily_line_chart_data(current_user.id, year, month))
    
    return jsonify({})

# --- Helper Functions ---
def _month_delta(months):
    today = date.today()
    month = today.month - 1 - months
    year = today.year + month // 12
    month = month % 12 + 1
    return date(year, month, 1)

def get_pacing_chart_data(user_id, year, month):
    start_current = date(year, month, 1)
    days_in_month = calendar.monthrange(year, month)[1]
    prev_month_date = start_current - timedelta(days=1)
    start_prev = prev_month_date.replace(day=1)
    
    datasets = []
    for period_start, label in [(start_current, 'This Month'), (start_prev, 'Last Month')]:
        end_period = date(period_start.year, period_start.month, calendar.monthrange(period_start.year, period_start.month)[1])
        expenses = db.session.query(Expense.date, Expense.amount).filter(Expense.user_id == user_id, Expense.date.between(period_start, end_period)).all()
        daily_totals = defaultdict(float)
        for d, amount in expenses: daily_totals[d.day] += amount
        cumulative_totals = [sum(daily_totals.get(day, 0) for day in range(1, i + 1)) for i in range(1, days_in_month + 1)]
        datasets.append({'label': label, 'data': cumulative_totals})
        
    return {'labels': list(range(1, days_in_month + 1)), 'datasets': datasets}

def get_daily_line_chart_data(user_id, year, month):
    start_date = date(year, month, 1)
    days_in_month = calendar.monthrange(year, month)[1]
    end_date = date(year, month, days_in_month)

    daily_expenses = db.session.query(
        extract('day', Expense.date).label('day'),
        func.sum(Expense.amount)
    ).filter(
        Expense.user_id == user_id,
        Expense.date.between(start_date, end_date)
    ).group_by('day').all()
    
    expense_map = {int(day): amount for day, amount in daily_expenses}
    labels = [str(d) for d in range(1, days_in_month + 1)]
    values = [expense_map.get(d, 0) for d in range(1, days_in_month + 1)]

    return {'labels': labels, 'values': values}


def get_dashboard_stats(month, year):
    stats = {'today_spending': 0, 'total_month': 0, 'projected_monthly_total': 0, 'summary': []}
    today = date.today()
    start_date = date(year, month, 1)
    days_in_month = calendar.monthrange(year, month)[1]
    end_date = date(year, month, days_in_month)

    days_passed = 0
    if today.year == year and today.month == month: days_passed = today.day
    elif (today.year > year) or (today.year == year and today.month > month): days_passed = days_in_month
    
    stats['today_spending'] = db.session.query(func.sum(Expense.amount)).filter(Expense.user_id == current_user.id, Expense.date == today).scalar() or 0
    
    total_all_expenses_so_far = db.session.query(func.sum(Expense.amount)).filter(
        Expense.user_id == current_user.id, Expense.date.between(start_date, end_date)
    ).scalar() or 0
    stats['total_month'] = total_all_expenses_so_far

    categories_to_project = ['Food (Morning)', 'Food (Afternoon)', 'Food (Evening)', 'Food (Night)', 'Food (Additional)', 'Groceries']
    total_food_groceries_so_far = db.session.query(func.sum(Expense.amount)).filter(
        Expense.user_id == current_user.id, Expense.date.between(start_date, end_date), Expense.category.in_(categories_to_project)
    ).scalar() or 0
    avg_food_groceries = (total_food_groceries_so_far / days_passed) if days_passed > 0 else 0
    
    remaining_days = days_in_month - days_passed
    if remaining_days < 0: remaining_days = 0
    stats['projected_monthly_total'] = total_all_expenses_so_far + (avg_food_groceries * remaining_days)
    
    # Logic for summary table
    categories_to_track = {'Total Food': ['Food (Morning)', 'Food (Afternoon)', 'Food (Evening)', 'Food (Night)'], 'Additional Food': ['Food (Additional)'], 'Groceries': ['Groceries'], 'Travel': ['Travel'], 'Entertainment': ['Entertainment'], 'Essentials': ['Essentials'], 'One-time Purchase': ['One-time Purchase'], 'Rent': ['Rent'], 'Electricity': ['Electricity'], 'Water': ['Water']}
    categories_for_ind_projection = ['Total Food', 'Additional Food', 'Groceries']
    summary_list = []
    for name, sub_categories in categories_to_track.items():
        total = db.session.query(func.sum(Expense.amount)).filter(Expense.user_id == current_user.id, Expense.date.between(start_date, end_date), Expense.category.in_(sub_categories)).scalar() or 0
        avg = (total / days_passed) if days_passed > 0 else 0
        projected = avg * days_in_month if name in categories_for_ind_projection else 0
        summary_list.append({'name': name, 'total': total, 'avg': avg, 'projected': projected})
    stats['summary'] = summary_list
    
    return stats

# --- Main Execution ---
if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True)