import os
from flask import Flask, render_template_string, request, redirect, url_for, flash, jsonify
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, logout_user, current_user, login_required
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime, date, timedelta
from sqlalchemy import func, distinct, case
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
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{{ title }} - Expense Tracker</title>
    <script src="https://cdn.tailwindcss.com"></script>
    <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
    <script src="https://cdn.jsdelivr.net/npm/chartjs-chart-treemap@2.3.0"></script>
    <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap" rel="stylesheet">
    <style>
        body {
            font-family: 'Inter', sans-serif;
            background-color: #f8fafc; /* cool-gray-50 */
        }
        .card {
            background-color: white;
            border-radius: 0.75rem;
            box-shadow: 0 4px 6px -1px rgb(0 0 0 / 0.1), 0 2px 4px -2px rgb(0 0 0 / 0.1);
            padding: 1.5rem;
        }
        .btn-primary {
            background-color: #4f46e5; /* indigo-600 */
            color: white;
            font-weight: 500;
            padding: 0.75rem 1.5rem;
            border-radius: 0.5rem;
            transition: background-color 0.3s ease;
        }
        .btn-primary:hover {
            background-color: #4338ca; /* indigo-700 */
        }
        .form-input {
            width: 100%;
            padding: 0.75rem;
            border: 1px solid #d1d5db; /* gray-300 */
            border-radius: 0.5rem;
            transition: border-color 0.3s ease, box-shadow 0.3s ease;
        }
        .form-input:focus {
            outline: none;
            border-color: #4f46e5;
            box-shadow: 0 0 0 2px rgba(79, 70, 229, 0.3);
        }
        .alert {
            padding: 1rem;
            border-radius: 0.5rem;
            margin-bottom: 1rem;
        }
        .alert-success { background-color: #d1fae5; color: #065f46; }
        .alert-danger { background-color: #fee2e2; color: #991b1b; }
        .alert-info { background-color: #dbeafe; color: #1e40af; }
        .modal-overlay { transition: opacity 0.3s ease; }
        .modal-container { transition: transform 0.3s ease; }
        .chart-message {
            display: flex;
            align-items: center;
            justify-content: center;
            height: 100%;
            width: 100%;
            text-align: center;
            padding: 1rem;
        }
    </style>
</head>
<body class="antialiased">
    <div class="min-h-screen">

        {% if page == 'dashboard' %}
        
        <div class="bg-gray-100">
            <header class="bg-white shadow-sm">
                <div class="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
                    <div class="flex justify-between items-center py-4">
                        <h1 class="text-2xl font-bold text-gray-900">Expense Dashboard</h1>
                        <div class="flex items-center space-x-4">
                            <span class="text-gray-600">Welcome, {{ current_user.username }}!</span>
                            <a href="{{ url_for('logout') }}" class="text-sm font-medium text-indigo-600 hover:text-indigo-500">Logout</a>
                        </div>
                    </div>
                </div>
            </header>
            
            <main class="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
                
                {% with messages = get_flashed_messages(with_categories=true) %}
                    {% if messages %}
                        {% for category, message in messages %}
                            <div class="alert alert-{{ category }}">{{ message }}</div>
                        {% endfor %}
                    {% endif %}
                {% endwith %}

                <div class="card mb-8">
                    <form method="GET" action="{{ url_for('dashboard') }}" class="flex flex-wrap items-end gap-4">
                        <div>
                            <label for="month" class="block text-sm font-medium text-gray-700">Month</label>
                            <select name="month" id="month" class="form-input mt-1 w-48">
                                {% for i in range(1, 13) %}<option value="{{ i }}" {% if i == selected_month %}selected{% endif %}>{{ month_names[i] }}</option>{% endfor %}
                            </select>
                        </div>
                        <div>
                            <label for="year" class="block text-sm font-medium text-gray-700">Year</label>
                            <select name="year" id="year" class="form-input mt-1 w-32">
                                {% for y in range(current_year, current_year-5, -1) %}<option value="{{ y }}" {% if y == selected_year %}selected{% endif %}>{{ y }}</option>{% endfor %}
                            </select>
                        </div>
                        <button type="submit" class="btn-primary">View</button>
                    </form>
                </div>

                <div class="grid grid-cols-1 md:grid-cols-3 gap-6 mb-8">
                    <div class="card text-center">
                        <h3 class="text-sm font-medium text-gray-500">Today's Spending</h3>
                        <p class="mt-1 text-3xl font-semibold text-gray-900">₹{{ "%.2f"|format(stats['today_spending']) }}</p>
                    </div>
                    <div class="card text-center">
                        <h3 class="text-sm font-medium text-gray-500">This Month's Spending</h3>
                        <p class="mt-1 text-3xl font-semibold text-gray-900">₹{{ "%.2f"|format(stats['total_month']) }}</p>
                    </div>
                    <div class="card text-center">
                        <h3 class="text-sm font-medium text-gray-500">Projected Monthly Total</h3>
                        <p class="mt-1 text-3xl font-semibold text-indigo-600">₹{{ "%.2f"|format(stats['projected_monthly_total']) }}</p>
                    </div>
                </div>

                <div class="grid grid-cols-1 lg:grid-cols-3 gap-8">
                    
                    <div class="lg:col-span-1 space-y-8">
                        <div class="card">
                            <h2 class="text-xl font-semibold text-gray-800 mb-4">Add Expense</h2>
                            <form method="POST" action="{{ url_for('add_expense') }}">
                                <div class="space-y-4">
                                    <div><label for="date" class="block text-sm font-medium text-gray-700">Date</label><input type="date" name="date" id="date" class="form-input mt-1" value="{{ today_iso }}" required></div>
                                    <div><label for="amount" class="block text-sm font-medium text-gray-700">Amount (₹)</label><input type="number" name="amount" id="amount" step="0.01" class="form-input mt-1" required></div>
                                    <div><label for="category" class="block text-sm font-medium text-gray-700">Category</label><select name="category" id="category" class="form-input mt-1" required>{% for c in categories %}<option value="{{ c }}">{{ c }}</option>{% endfor %}</select></div>
                                    <div><label for="description" class="block text-sm font-medium text-gray-700">Description</label><input type="text" name="description" id="description" class="form-input mt-1"></div>
                                    <div><button type="submit" class="w-full btn-primary">Add Expense</button></div>
                                </div>
                            </form>
                        </div>
                    </div>

                    <div class="lg:col-span-2">
                        <div class="grid grid-cols-1 md:grid-cols-2 gap-8">
                            <div class="card"><h3 class="text-lg font-medium text-gray-800 mb-4">Historical Spending</h3><div class="h-80 w-full" id="monthlyBarChart-container"><canvas id="monthlyBarChart"></canvas></div></div>
                            <div class="card"><h3 class="text-lg font-medium text-gray-800 mb-4">Monthly Pacing</h3><div class="h-80 w-full" id="pacingChart-container"><canvas id="pacingChart"></canvas></div></div>
                        </div>
                    </div>

                    <div class="lg:col-span-3">
                         <div class="card">
                            <h2 class="text-xl font-semibold text-gray-800 mb-4">Financial Summary for {{ month_names[selected_month] }} {{ selected_year }}</h2>
                            <div class="overflow-x-auto">
                                <table class="min-w-full divide-y divide-gray-200">
                                    <thead class="bg-gray-50">
                                        <tr>
                                            <th class="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Category</th>
                                            <th class="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Total</th>
                                            <th class="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Avg/Day</th>
                                            <th class="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Projected</th>
                                        </tr>
                                    </thead>
                                    <tbody class="bg-white divide-y divide-gray-200">
                                        {% for item in stats['summary'] %}
                                        <tr>
                                            <td class="px-6 py-4 whitespace-nowrap text-sm font-medium text-gray-900">{{ item.name }}</td>
                                            <td class="px-6 py-4 whitespace-nowrap text-sm text-gray-500">₹{{ "%.2f"|format(item.total) }}</td>
                                            <td class="px-6 py-4 whitespace-nowrap text-sm text-gray-500">₹{{ "%.2f"|format(item.avg) }}</td>
                                            <td class="px-6 py-4 whitespace-nowrap text-sm text-indigo-600 font-medium">
                                                {% if item.projected > 0 %}
                                                    ₹{{ "%.2f"|format(item.projected) }}
                                                {% else %}
                                                    -
                                                {% endif %}
                                            </td>
                                        </tr>
                                        {% endfor %}
                                    </tbody>
                                </table>
                            </div>
                        </div>
                    </div>
                    
                    <div class="lg:col-span-3">
                         <div class="card">
                            <h2 class="text-xl font-semibold text-gray-800 mb-4">Advanced Financial Analysis</h2>
                            <div class="grid grid-cols-1 lg:grid-cols-2 gap-8 mt-4">
                                <div class="h-96 w-full">
                                    <h3 class="text-lg font-medium text-center text-gray-700 mb-2">Spending Breakdown</h3>
                                    <div id="treemapChart-container"><canvas id="treemapChart"></canvas></div>
                                </div>
                                <div class="h-96 w-full">
                                    <h3 class="text-lg font-medium text-center text-gray-700 mb-2">This Month vs. Last Month</h3>
                                    <div id="radarChart-container"><canvas id="radarChart"></canvas></div>
                                </div>
                                <div class="h-96 w-full">
                                    <h3 class="text-lg font-medium text-center text-gray-700 mb-2">Category Spending Over Time</h3>
                                    <div id="stackedBarChart-container"><canvas id="stackedBarChart"></canvas></div>
                                </div>
                                <div class="h-96 w-full">
                                    <h3 class="text-lg font-medium text-center text-gray-700 mb-2">Spending Habit Analysis</h3>
                                    <div id="bubbleChart-container"><canvas id="bubbleChart"></canvas></div>
                                </div>
                                <div class="lg:col-span-2 h-96 w-full">
                                    <h3 class="text-lg font-medium text-center text-gray-700 mb-2">Expense Distribution (Polar Area)</h3>
                                    <div id="polarAreaChart-container"><canvas id="polarAreaChart"></canvas></div>
                                </div>
                            </div>
                        </div>
                    </div>

                    <div class="lg:col-span-3">
                        <div class="card">
                            <div class="flex justify-between items-center mb-4">
                                <h2 class="text-xl font-semibold text-gray-800">{% if view == 'today' %}Today's Expenses{% else %}Expenses for {{ month_names[selected_month] }} {{ selected_year }}{% endif %}</h2>
                                <div class="space-x-2">
                                    <a href="{{ url_for('dashboard', month=selected_month, year=selected_year, view='today') }}" class="px-4 py-2 text-sm font-medium rounded-md {% if view == 'today' %} bg-indigo-100 text-indigo-700 {% else %} text-gray-600 hover:bg-gray-100 {% endif %}">Today</a>
                                    <a href="{{ url_for('dashboard', month=selected_month, year=selected_year, view='all') }}" class="px-4 py-2 text-sm font-medium rounded-md {% if view == 'all' %} bg-indigo-100 text-indigo-700 {% else %} text-gray-600 hover:bg-gray-100 {% endif %}">All This Month</a>
                                </div>
                            </div>
                            <div class="overflow-x-auto">
                                <table class="min-w-full divide-y divide-gray-200">
                                    <thead>
                                        <tr>
                                            <th class="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Date</th>
                                            <th class="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Amount</th>
                                            <th class="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Category</th>
                                            <th class="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Description</th>
                                            <th class="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Actions</th>
                                        </tr>
                                    </thead>
                                    <tbody class="bg-white divide-y divide-gray-200">
                                        {% for expense in expenses %}
                                        <tr>
                                            <td class="px-6 py-4 whitespace-nowrap text-sm text-gray-900">{{ expense.date.strftime('%d %b %Y') }}</td>
                                            <td class="px-6 py-4 whitespace-nowrap text-sm text-gray-900">₹{{ "%.2f"|format(expense.amount) }}</td>
                                            <td class="px-6 py-4 whitespace-nowrap text-sm text-gray-500">{{ expense.category }}</td>
                                            <td class="px-6 py-4 whitespace-nowrap text-sm text-gray-500">{{ expense.description or '' }}</td>
                                            <td class="px-6 py-4 whitespace-nowrap text-sm font-medium space-x-4">
                                                <button onclick="openEditModal({{ expense.id }}, '{{ expense.date.isoformat() }}', {{ expense.amount }}, '{{ expense.category }}', '{{ expense.description or '' }}')" class="text-indigo-600 hover:text-indigo-900">Edit</button>
                                                <a href="{{ url_for('delete_expense', expense_id=expense.id) }}" class="text-red-600 hover:text-red-900" onclick="return confirm('Are you sure?')">Delete</a>
                                            </td>
                                        </tr>
                                        {% else %}
                                        <tr><td colspan="5" class="px-6 py-4 text-center text-gray-500">No expenses recorded for this period.</td></tr>
                                        {% endfor %}
                                    </tbody>
                                </table>
                            </div>
                        </div>
                    </div>
                </div>
            </main>
        </div>

        <div id="editModal" class="fixed inset-0 bg-gray-600 bg-opacity-50 h-full w-full flex items-center justify-center modal-overlay opacity-0 pointer-events-none z-50">
            <div class="relative mx-auto p-5 border w-full max-w-md shadow-lg rounded-md bg-white modal-container transform -translate-y-10">
                <h3 class="text-lg font-medium text-gray-900 mb-4 text-center">Edit Expense</h3>
                <form id="editForm" method="POST">
                    <div class="space-y-4 text-left">
                        <div><label for="edit_date" class="block text-sm font-medium text-gray-700">Date</label><input type="date" name="date" id="edit_date" class="form-input mt-1" required></div>
                        <div><label for="edit_amount" class="block text-sm font-medium text-gray-700">Amount (₹)</label><input type="number" name="amount" id="edit_amount" step="0.01" class="form-input mt-1" required></div>
                        <div><label for="edit_category" class="block text-sm font-medium text-gray-700">Category</label><select name="category" id="edit_category" class="form-input mt-1" required>{% for c in categories %}<option value="{{ c }}">{{ c }}</option>{% endfor %}</select></div>
                        <div><label for="edit_description" class="block text-sm font-medium text-gray-700">Description</label><input type="text" name="description" id="edit_description" class="form-input mt-1"></div>
                    </div>
                    <div class="px-4 py-3 mt-6 space-y-2"><button type="submit" class="w-full btn-primary">Update</button><button type="button" onclick="closeModal('editModal')" class="w-full px-4 py-2 bg-gray-200 text-gray-800 rounded-md hover:bg-gray-300">Cancel</button></div>
                </form>
            </div>
        </div>

        <script>
            // Utility functions for modals
            function openModal(modalId) { const modal = document.getElementById(modalId); modal.classList.remove('opacity-0', 'pointer-events-none'); modal.querySelector('.modal-container').classList.remove('-translate-y-10'); }
            function closeModal(modalId) { const modal = document.getElementById(modalId); modal.classList.add('opacity-0'); modal.querySelector('.modal-container').classList.add('-translate-y-10'); setTimeout(() => modal.classList.add('pointer-events-none'), 300); }
            function openEditModal(id, date, amount, category, description) { const form = document.getElementById('editForm'); form.action = '/edit_expense/' + id; document.getElementById('edit_date').value = date; document.getElementById('edit_amount').value = amount; document.getElementById('edit_category').value = category; document.getElementById('edit_description').value = description || ''; openModal('editModal'); }

            // Store chart instances to prevent memory leaks
            window.expenseCharts = {};

            async function renderChart(config) {
                const container = document.getElementById(`${config.id}-container`);
                if (!container) return;

                const noDataMessage = `<div class="chart-message"><p class="text-gray-500">No data available</p></div>`;
                const errorMessage = `<div class="chart-message"><p class="text-red-500">Could not load chart</p></div>`;

                try {
                    const response = await fetch(config.url);
                    if (!response.ok) throw new Error(`HTTP error! status: ${response.status}`);
                    const data = await response.json();

                    if (window.expenseCharts[config.id]) {
                        window.expenseCharts[config.id].destroy();
                    }
                    
                    const isDataEmpty = !data.labels || data.labels.length === 0;

                    if (isDataEmpty) {
                        container.innerHTML = noDataMessage;
                        return;
                    }

                    container.innerHTML = `<canvas id="${config.id}"></canvas>`;
                    const canvas = document.getElementById(config.id);
                    const ctx = canvas.getContext('2d');
                    
                    const chartJsConfig = getChartJsConfig(config.type, data);
                    window.expenseCharts[config.id] = new Chart(ctx, chartJsConfig);

                } catch (error) {
                    console.error(`Chart Error (${config.id}):`, error);
                    container.innerHTML = errorMessage;
                }
            }

            function getChartJsConfig(type, data) {
                const chartColors = ['#4f46e5', '#ec4899', '#22c55e', '#f97316', '#8b5cf6', '#14b8a6', '#f59e0b', '#10b981', '#6366f1', '#d946ef'];

                switch (type) {
                    case 'bar':
                        return { type: 'bar', data: { labels: data.labels, datasets: [{ label: 'Total Spending', data: data.values, backgroundColor: 'rgba(79, 70, 229, 0.8)', borderRadius: 5 }] }, options: { responsive: true, maintainAspectRatio: false, scales: { y: { beginAtZero: true } }, plugins: { legend: { display: false } } } };
                    case 'pacing':
                    case 'category-trend':
                        const lineDatasets = data.datasets.map((ds, i) => ({ ...ds, borderColor: chartColors[i % chartColors.length], backgroundColor: chartColors[i % chartColors.length] + '33', tension: 0.2, fill: false }));
                        return { type: 'line', data: { labels: data.labels, datasets: lineDatasets }, options: { responsive: true, maintainAspectRatio: false, scales: { y: { beginAtZero: true } }, plugins: { legend: { position: 'top' } } } };
                    case 'treemap':
                        return { type: 'treemap', data: { datasets: [{ tree: data.values, key: 'value', labels: { display: true, color: 'white', font: { size: 14, weight: 'bold' } }, backgroundColor: (ctx) => chartColors[ctx.dataIndex % chartColors.length] }] }, options: { responsive: true, maintainAspectRatio: false, plugins: { legend: { display: false } } } };
                    case 'radar':
                        const radarDatasets = data.datasets.map((ds, i) => ({ ...ds, borderColor: chartColors[i], backgroundColor: chartColors[i] + '4D' }));
                        return { type: 'radar', data: { labels: data.labels, datasets: radarDatasets }, options: { responsive: true, maintainAspectRatio: false, scales: { r: { beginAtZero: true } } } };
                    case 'stacked-bar':
                        const stackedDatasets = data.datasets.map((ds, i) => ({ ...ds, backgroundColor: chartColors[i % chartColors.length] }));
                        return { type: 'bar', data: { labels: data.labels, datasets: stackedDatasets }, options: { responsive: true, maintainAspectRatio: false, scales: { x: { stacked: true }, y: { stacked: true, beginAtZero: true } }, plugins: { legend: { position: 'top' } } } };
                    case 'polar-area':
                        return { type: 'polarArea', data: { labels: data.labels, datasets: [{ data: data.values, backgroundColor: chartColors.map(c => c + 'BF') }] }, options: { responsive: true, maintainAspectRatio: false } };
                    case 'bubble':
                        return { type: 'bubble', data: { datasets: [{ label: 'Spending Habits', data: data.values, backgroundColor: chartColors.map(c => c + 'BF') }] }, options: { responsive: true, maintainAspectRatio: false, plugins: { legend: { display: false }, tooltip: { callbacks: { label: function(context) { let d = context.raw; return `${d.label}: ${d.r.toFixed(2)} (₹${d.y.toFixed(2)} avg over ${d.x} transactions)`; } } } }, scales: { x: { title: { display: true, text: 'Number of Transactions' } }, y: { title: { display: true, text: 'Average Amount (₹)' } } } } };
                    default:
                        return {};
                }
            }

            document.addEventListener('DOMContentLoaded', () => {
                const chartConfigs = [
                    { id: 'monthlyBarChart', type: 'bar', url: `/chart-data?type=bar` },
                    { id: 'pacingChart', type: 'pacing', url: `/chart-data?type=pacing&month={{ selected_month }}&year={{ selected_year }}` },
                    { id: 'treemapChart', type: 'treemap', url: `/chart-data?type=treemap&month={{ selected_month }}&year={{ selected_year }}` },
                    { id: 'radarChart', type: 'radar', url: `/chart-data?type=radar&month={{ selected_month }}&year={{ selected_year }}` },
                    { id: 'stackedBarChart', type: 'stacked-bar', url: `/chart-data?type=category-trend` },
                    { id: 'polarAreaChart', type: 'polar-area', url: `/chart-data?type=polar-area&month={{ selected_month }}&year={{ selected_year }}` },
                    { id: 'bubbleChart', type: 'bubble', url: `/chart-data?type=bubble&month={{ selected_month }}&year={{ selected_year }}` }
                ];

                chartConfigs.forEach(renderChart);
            });
        </script>

        {% else %}
        <div class="flex items-center justify-center min-h-screen bg-gray-100">
            <div class="w-full max-w-md px-8 py-10 card">
                <h2 class="text-3xl font-bold text-center text-gray-800 mb-8">{{ title }}</h2>
                {% with messages = get_flashed_messages(with_categories=true) %} {% if messages %}
                    {% for category, message in messages %} <div class="alert alert-{{ category }}">{{ message }}</div> {% endfor %}
                {% endif %} {% endwith %}
                <form method="POST" action="">
                    <div class="mb-6"><label for="username" class="block text-sm font-medium text-gray-700 mb-2">Username</label><input type="text" name="username" id="username" class="form-input" required></div>
                    <div class="mb-6"><label for="password" class="block text-sm font-medium text-gray-700 mb-2">Password</label><input type="password" name="password" id="password" class="form-input" required></div>
                    <div><button type="submit" class="w-full btn-primary">{{ title }}</button></div>
                </form>
                <p class="text-center text-sm text-gray-600 mt-6">
                    {% if title == 'Login' %}Don't have an account? <a href="{{ url_for('signup') }}" class="font-medium text-indigo-600 hover:text-indigo-500">Sign Up</a>
                    {% else %}Already have an account? <a href="{{ url_for('login') }}" class="font-medium text-indigo-600 hover:text-indigo-500">Login</a>{% endif %}
                </p>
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
    view = request.args.get('view', 'all')
    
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

    start_date = date(year, month, 1)
    end_date = date(year, month, calendar.monthrange(year, month)[1])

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
        
    if chart_type == 'category-trend':
        return jsonify(get_category_trend_data(current_user.id))

    # --- New Chart Endpoints ---
    category_data = db.session.query(Expense.category, func.sum(Expense.amount)).filter(
        Expense.user_id == current_user.id, Expense.date.between(start_date, end_date)
    ).group_by(Expense.category).order_by(func.sum(Expense.amount).desc()).all()
    
    if chart_type == 'treemap':
        return jsonify({'labels': ['Categories'], 'values': [{'label': r[0], 'value': r[1]} for r in category_data]})

    if chart_type == 'polar-area':
        return jsonify({'labels': [r[0] for r in category_data], 'values': [r[1] for r in category_data]})

    if chart_type == 'radar':
        return jsonify(get_radar_chart_data(current_user.id, year, month))
        
    if chart_type == 'bubble':
        bubble_data = db.session.query(
            Expense.category, func.sum(Expense.amount), func.count(Expense.id)
        ).filter(
            Expense.user_id == current_user.id, Expense.date.between(start_date, end_date)
        ).group_by(Expense.category).all()
        
        values = [{'label': r[0], 'x': r[2], 'y': r[1]/r[2], 'r': r[1]/100} for r in bubble_data]
        return jsonify({'labels': ['Categories'], 'values': values})
    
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
    end_current = date(year, month, days_in_month)
    start_prev = (start_current - timedelta(days=1)).replace(day=1)

    datasets = []
    for period_start, label in [(start_current, 'This Month'), (start_prev, 'Last Month')]:
        end_period = date(period_start.year, period_start.month, calendar.monthrange(period_start.year, period_start.month)[1])
        expenses = db.session.query(Expense.date, Expense.amount).filter(Expense.user_id == user_id, Expense.date.between(period_start, end_period)).all()
        daily_totals = defaultdict(float)
        for d, amount in expenses: daily_totals[d.day] += amount
        cumulative_totals = [sum(daily_totals[day] for day in range(1, i + 1)) for i in range(1, days_in_month + 1)]
        datasets.append({'label': label, 'data': cumulative_totals})
    return {'labels': list(range(1, days_in_month + 1)), 'datasets': datasets}

def get_radar_chart_data(user_id, year, month):
    key_categories = ['Groceries', 'Travel', 'Entertainment', 'Shopping', 'Health']
    start_current = date(year, month, 1)
    end_current = date(year, month, calendar.monthrange(year, month)[1])
    start_prev = (start_current - timedelta(days=1)).replace(day=1)
    end_prev = start_current - timedelta(days=1)
    
    datasets = []
    for period_start, period_end, label in [(start_current, end_current, 'This Month'), (start_prev, end_prev, 'Last Month')]:
        category_totals = db.session.query(Expense.category, func.sum(Expense.amount)).filter(
            Expense.user_id == user_id, Expense.date.between(period_start, period_end), Expense.category.in_(key_categories)
        ).group_by(Expense.category).all()
        totals_dict = {c: t for c, t in category_totals}
        datasets.append({'label': label, 'data': [totals_dict.get(cat, 0) for cat in key_categories]})
    
    return {'labels': key_categories, 'datasets': datasets}

def get_category_trend_data(user_id):
    six_months_ago = (date.today().replace(day=1)) - timedelta(days=150)
    six_months_ago = six_months_ago.replace(day=1)

    top_categories = [c[0] for c in db.session.query(Expense.category, func.sum(Expense.amount)).filter(Expense.user_id == user_id, Expense.date >= six_months_ago).group_by(Expense.category).order_by(func.sum(Expense.amount).desc()).limit(4).all()]
    if not top_categories: return {'labels': [], 'datasets': []}

    labels = [(_month_delta(i)).strftime('%b %Y') for i in range(5, -1, -1)]
    datasets = []

    for category in top_categories:
        monthly_totals = []
        for i in range(5, -1, -1):
            target_date = _month_delta(i)
            s, e = date(target_date.year, target_date.month, 1), date(target_date.year, target_date.month, calendar.monthrange(target_date.year, target_date.month)[1])
            total = db.session.query(func.sum(Expense.amount)).filter(Expense.user_id == user_id, Expense.category == category, Expense.date.between(s, e)).scalar() or 0
            monthly_totals.append(total)
        datasets.append({'label': category, 'data': monthly_totals})
    
    return {'labels': labels, 'datasets': datasets}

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
    
    total_all_expenses_so_far = db.session.query(func.sum(Expense.amount)).filter(Expense.user_id == current_user.id, Expense.date.between(start_date, end_date)).scalar() or 0
    stats['total_month'] = total_all_expenses_so_far

    categories_to_project = ['Food (Morning)', 'Food (Afternoon)', 'Food (Evening)', 'Food (Night)', 'Food (Additional)', 'Groceries']
    total_food_groceries_so_far = db.session.query(func.sum(Expense.amount)).filter(Expense.user_id == current_user.id, Expense.date.between(start_date, end_date), Expense.category.in_(categories_to_project)).scalar() or 0
    avg_food_groceries = (total_food_groceries_so_far / days_passed) if days_passed > 0 else 0
    
    remaining_days = days_in_month - days_passed
    if remaining_days < 0: remaining_days = 0
    stats['projected_monthly_total'] = total_all_expenses_so_far + (avg_food_groceries * remaining_days)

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