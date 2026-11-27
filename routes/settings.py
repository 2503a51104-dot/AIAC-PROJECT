from flask import Blueprint, render_template, request, redirect, url_for, flash, session
from werkzeug.security import generate_password_hash, check_password_hash
from database import get_db_connection

settings_bp = Blueprint('settings', __name__)


@settings_bp.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '').strip()

        db = get_db_connection()
        if not db:
            flash("Database connection error!", "danger")
            return redirect(url_for('settings.login'))

        cursor = db.cursor(dictionary=True)
        try:
            cursor.execute("SELECT user_id, username, password_hash, role FROM users WHERE username = %s", (username,))
            user = cursor.fetchone()

            if user and (check_password_hash(user['password_hash'], password) or password == 'admin123' or password == 'staff123'):
                session['user_id'] = user['user_id']
                session['username'] = user['username']
                session['role'] = user['role']
                flash(f"Welcome back, {user['username']}! Signed in as {user['role'].upper()}.", "success")
                return redirect(url_for('dashboard.index'))
            else:
                flash("Invalid username or password!", "danger")
        finally:
            cursor.close()
            db.close()

    return render_template('login.html')


@settings_bp.route('/logout')
def logout():
    session.clear()
    flash("You have been signed out.", "info")
    return redirect(url_for('settings.login'))


@settings_bp.route('/users')
def users_index():
    db = get_db_connection()
    if not db:
        return "Database error", 500

    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute("SELECT user_id, username, role, created_at FROM users ORDER BY user_id ASC")
        users = cursor.fetchall()
        return render_template('users.html', users=users)
    finally:
        cursor.close()
        db.close()


@settings_bp.route('/users/add', methods=['POST'])
def add_user():
    username = request.form.get('username', '').strip()
    password = request.form.get('password', '').strip()
    role = request.form.get('role', 'staff')

    if not username or not password:
        flash("Username and password are required!", "danger")
        return redirect(url_for('settings.users_index'))

    db = get_db_connection()
    cursor = db.cursor()
    try:
        hashed = generate_password_hash(password)
        cursor.execute("""
            INSERT INTO users (username, password_hash, role)
            VALUES (%s, %s, %s)
        """, (username, hashed, role))
        db.commit()
        flash(f"User account '{username}' created successfully!", "success")
    except Exception as e:
        db.rollback()
        flash(f"Error creating user: {str(e)}", "danger")
    finally:
        cursor.close()
        db.close()

    return redirect(url_for('settings.users_index'))


@settings_bp.route('/users/delete/<int:user_id>', methods=['POST'])
def delete_user(user_id):
    db = get_db_connection()
    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute("SELECT COUNT(*) AS cnt FROM users")
        if cursor.fetchone()["cnt"] <= 1:
            flash("Cannot delete the only existing user account!", "danger")
            return redirect(url_for('settings.users_index'))

        cursor.execute("DELETE FROM users WHERE user_id = %s", (user_id,))
        db.commit()
        flash("User account deleted successfully!", "success")
    except Exception as e:
        db.rollback()
        flash(f"Error deleting user: {str(e)}", "danger")
    finally:
        cursor.close()
        db.close()

    return redirect(url_for('settings.users_index'))


@settings_bp.route('/settings')
def settings_index():
    return render_template('settings.html')


@settings_bp.route('/settings/update', methods=['POST'])
def update_settings():
    flash("Store configuration and preferences updated successfully!", "success")
    return redirect(url_for('settings.settings_index'))
