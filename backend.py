import pickle
import pandas as pd
import sqlite3
import datetime
import csv
import io
from flask import Flask, request, jsonify, Response

app = Flask(__name__)

# --- Database Setup ---
DB_NAME = "app.db"

def init_db():
    """Initialize database with Users and History tables"""
    with sqlite3.connect(DB_NAME) as conn:
        cursor = conn.cursor()
        # Users Table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT,
                username TEXT UNIQUE,
                password TEXT,
                role TEXT
            )
        ''')
        # History Table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                movie_name TEXT,
                timestamp DATETIME,
                FOREIGN KEY(user_id) REFERENCES users(id)
            )
        ''')
        # Create a default Admin if not exists
        cursor.execute("SELECT * FROM users WHERE role='admin'")
        if not cursor.fetchone():
            cursor.execute("INSERT INTO users (name, username, password, role) VALUES (?, ?, ?, ?)",
                           ("Administrator", "admin", "admin123", "admin"))
            print("✅ Default Admin created: User='admin', Pass='admin123'")
        conn.commit()

# --- Load Models ---
print("Loading models...")
try:
    movies_dict = pickle.load(open('movies_dict.pkl', 'rb')) 
    movies = pd.DataFrame(movies_dict) 
    sim_cv = pickle.load(open('similarity_cv.pkl', 'rb'))       
    sim_tfidf = pickle.load(open('similarity_tfidf.pkl', 'rb')) 
    knn_recs = pickle.load(open('knn_recs.pkl', 'rb'))          
    accuracies = pickle.load(open('accuracies.pkl', 'rb'))      
    print("✅ Models loaded.")
    init_db() # Initialize DB after models
except FileNotFoundError as e:
    print(f"❌ Error: {e}. Run MovieRecommendation.py first.")
    # We do not exit here to allow the server to run even if models are missing (for testing DB features)
    # But ideally, you should have the models.

def get_matrix_recs(movie_idx, matrix):
    """ Returns top 5 movies WITH scores from a similarity matrix """
    distances = sorted(list(enumerate(matrix[movie_idx])), reverse=True, key=lambda x: x[1]) 
    recs = []
    for i in distances[1:6]:
        recs.append({
            "title": movies.iloc[i[0]].title,
            "score": round(i[1], 4)
        })
    return recs

# --- User Management Routes ---

@app.route('/register', methods=['POST'])
def register():
    data = request.json
    try:
        with sqlite3.connect(DB_NAME) as conn:
            cursor = conn.cursor()
            # Default role is 'user'
            cursor.execute("INSERT INTO users (name, username, password, role) VALUES (?, ?, ?, ?)",
                           (data['name'], data['username'], data['password'], 'user'))
            conn.commit()
            return jsonify({"message": "Registration successful"}), 201
    except sqlite3.IntegrityError:
        return jsonify({"error": "Username already exists"}), 400

@app.route('/login', methods=['POST'])
def login():
    data = request.json
    with sqlite3.connect(DB_NAME) as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT id, name, role FROM users WHERE username=? AND password=?", 
                       (data['username'], data['password']))
        user = cursor.fetchone()
        
    if user:
        return jsonify({"id": user[0], "name": user[1], "role": user[2]}), 200
    return jsonify({"error": "Invalid credentials"}), 401

@app.route('/change_password', methods=['POST'])
def change_password():
    data = request.json
    user_id = data.get('user_id')
    old_pass = data.get('old_password')
    new_pass = data.get('new_password')

    with sqlite3.connect(DB_NAME) as conn:
        cursor = conn.cursor()
        # Verify old password
        cursor.execute("SELECT password FROM users WHERE id=?", (user_id,))
        result = cursor.fetchone()
        
        if result and result[0] == old_pass:
            cursor.execute("UPDATE users SET password=? WHERE id=?", (new_pass, user_id))
            conn.commit()
            return jsonify({"message": "Password updated successfully"}), 200
        else:
            return jsonify({"error": "Incorrect old password"}), 401

# --- Admin Routes ---

@app.route('/admin/users', methods=['GET', 'DELETE'])
def manage_users():
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    
    if request.method == 'DELETE':
        user_id = request.args.get('user_id')
        cursor.execute("DELETE FROM users WHERE id=?", (user_id,))
        conn.commit()
        return jsonify({"message": "User deleted"}), 200
    
    # GET: List all users
    cursor.execute("SELECT id, name, username, role FROM users")
    users = [{"id": r[0], "name": r[1], "username": r[2], "role": r[3]} for r in cursor.fetchall()]
    return jsonify(users), 200

@app.route('/admin/stats', methods=['GET'])
def get_stats():
    with sqlite3.connect(DB_NAME) as conn:
        cursor = conn.cursor()
        
        # 1. Total Users
        cursor.execute("SELECT COUNT(*) FROM users")
        total_users = cursor.fetchone()[0]
        
        # 2. Total Searches
        cursor.execute("SELECT COUNT(*) FROM history")
        total_searches = cursor.fetchone()[0]
        
        # 3. Top Searched Movie
        cursor.execute('''
            SELECT movie_name, COUNT(movie_name) as count 
            FROM history 
            GROUP BY movie_name 
            ORDER BY count DESC 
            LIMIT 1
        ''')
        top_movie_row = cursor.fetchone()
        top_movie = f"{top_movie_row[0]} ({top_movie_row[1]} searches)" if top_movie_row else "N/A"
        
        return jsonify({
            "total_users": total_users,
            "total_searches": total_searches,
            "top_movie": top_movie
        }), 200

@app.route('/admin/export_history', methods=['GET'])
def export_history():
    """Generates a CSV file of all user search history"""
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    
    # Query all history joined with usernames
    cursor.execute('''
        SELECT h.movie_name, u.username, h.timestamp 
        FROM history h 
        JOIN users u ON h.user_id = u.id 
        ORDER BY h.timestamp DESC
    ''')
    rows = cursor.fetchall()
    conn.close()
    
    # Write to CSV in memory
    si = io.StringIO()
    cw = csv.writer(si)
    cw.writerow(['Movie Name', 'Username', 'Timestamp']) # Header
    cw.writerows(rows)
    
    output = si.getvalue()
    
    # Return as a downloadable file response
    return Response(
        output,
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment;filename=search_history.csv"}
    )

# --- History Routes ---

@app.route('/history', methods=['GET'])
def get_history():
    # Base Params
    user_id = request.args.get('user_id')
    is_admin = request.args.get('admin_view') == 'true'
    
    # Filter Params
    filter_date = request.args.get('date')            
    start_date = request.args.get('start_date')       
    end_date = request.args.get('end_date')           
    target_user_id = request.args.get('target_user_id') 
    target_username = request.args.get('target_username')

    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    
    params = []
    conditions = []

    if is_admin:
        # Admin Query: join history (h) and users (u)
        query = "SELECT h.movie_name, h.timestamp, u.username, u.id FROM history h JOIN users u ON h.user_id = u.id"
        
        # Admin Filters
        if target_user_id:
            conditions.append("h.user_id = ?")
            params.append(target_user_id)
        if target_username:
            conditions.append("u.username LIKE ?")
            params.append(f"%{target_username}%")
    else:
        # User query
        query = "SELECT h.movie_name, h.timestamp FROM history h WHERE h.user_id = ?"
        params.append(user_id)

    # Common Date Filters
    if filter_date:
        conditions.append("h.timestamp LIKE ?")
        params.append(f"{filter_date}%")
    elif start_date and end_date:
        conditions.append("h.timestamp BETWEEN ? AND ?")
        params.append(f"{start_date} 00:00:00")
        params.append(f"{end_date} 23:59:59")

    # Assemble Query
    if conditions:
        if is_admin:
            query += " WHERE " + " AND ".join(conditions)
        else:
            # User query already has WHERE clause, so use AND
            query += " AND " + " AND ".join(conditions)

    query += " ORDER BY h.timestamp DESC"
    
    try:
        cursor.execute(query, tuple(params))
        rows = cursor.fetchall()

        if is_admin:
            data = [{"movie": r[0], "date": r[1], "username": r[2], "user_id": r[3]} for r in rows]
        else:
            data = [{"movie": r[0], "date": r[1]} for r in rows]
            
        return jsonify(data), 200
    except sqlite3.Error as e:
        print(f"SQL Error: {e}")
        return jsonify({"error": str(e)}), 500

@app.route('/recommend', methods=['GET'])
def recommend_api():
    movie_name = request.args.get('movie')
    user_id = request.args.get('user_id') 
    
    if not movie_name:
        return jsonify({"error": "Missing 'movie' parameter"}), 400

    # Search Logic
    if movie_name in movies['title'].values:
        idx = movies[movies['title'] == movie_name].index[0]
        exact_title = movie_name
    else:
        found = movies[movies['title'].str.lower() == movie_name.lower()]
        if len(found) > 0:
            idx = found.index[0]
            exact_title = found.iloc[0].title
        else:
            return jsonify({"error": "Movie not found"}), 404

    # --- Save to History (Skip Admin) ---
    if user_id:
        with sqlite3.connect(DB_NAME) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT role FROM users WHERE id=?", (user_id,))
            user_row = cursor.fetchone()
            
            if user_row and user_row[0] != 'admin':
                timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                cursor.execute("INSERT INTO history (user_id, movie_name, timestamp) VALUES (?, ?, ?)",
                               (user_id, exact_title, timestamp))
                conn.commit()

    # Fetch Recommendations
    recs_1 = get_matrix_recs(idx, sim_cv)     
    recs_2 = get_matrix_recs(idx, sim_tfidf)  
    recs_3 = knn_recs.get(exact_title, [])    

    return jsonify({
        "searched_movie": exact_title,
        "accuracies": accuracies,
        "recommendations": {
            "Model 1 (Cosine Similarity)": recs_1,
            "Model 2 (TF-IDF)": recs_2,
            "Model 3 (KNN)": recs_3
        }
    })

if __name__ == '__main__':
    app.run(debug=True, port=5000)