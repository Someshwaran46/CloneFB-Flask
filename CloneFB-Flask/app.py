import os, jwt, psycopg2, psycopg2.extras
from datetime import datetime, timezone, timedelta
from functools import wraps
from flask import Flask, request, jsonify, render_template, make_response,url_for,redirect

app = Flask(__name__)

JWT_SECRET    = os.environ.get("JWT_SECRET", "clonefb-secret-key")
JWT_ALGORITHM = "HS256"
JWT_MINUTES   = 60
DB = {'host':"localhost", 'dbname':"clonefb", 'user':"postgres", 'password':"root"}

def get_db():
    return psycopg2.connect(**DB, cursor_factory=psycopg2.extras.RealDictCursor)

def verify_password(plain, stored):
    return plain == stored

def make_token(user):
    payload = {"email": user["email_address"],"name":  user["name"],"exp":   datetime.now(timezone.utc) + timedelta(minutes=JWT_MINUTES)}
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)

def jwt_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        token = request.cookies.get("token") or (request.headers.get("Authorization","").split(" ")[-1] or None)
        if not token:
            return jsonify({"error": "Not authenticated"}), 401
        try:
            request.user = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        except jwt.ExpiredSignatureError:
            return jsonify({"error": "Session expired"}), 401
        except Exception:
            return jsonify({"error": "Invalid token"}), 403
        return f(*args, **kwargs)
    return decorated

@app.route("/")
def index():
    token = request.cookies.get("token")
    if token:
        try:
            jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
            return redirect(url_for("home"))
        except:
            pass                       
    return render_template("index.html")

@app.route("/home")
def home():
    token = request.cookies.get("token")
    if not token:
        return redirect(url_for("index"))  
    try:
        jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        return render_template("home.html")
    except Exception:
        return redirect(url_for("index"))

@app.route("/api/signup", methods=["POST"])
def signup():
    d = request.json
    name, email, password = d.get("name","").strip(), d.get("email","").strip().lower(), d.get("password","")
    if not all([name, email, password]):
        return jsonify({"error": "All fields required"}), 400
    try:
        conn = get_db(); cur = conn.cursor()
        cur.execute("SELECT 1 FROM users WHERE email_address=%s", (email,))
        if cur.fetchone():
            return jsonify({"error": "Email already registered"}), 409
        cur.execute("INSERT INTO users(name,email_address,password) VALUES(%s,%s,%s)", (name, email, password))
        conn.commit(); cur.close(); conn.close()
        return jsonify({"message": "Account created. Please sign in."})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/api/signin", methods=["POST"])
def signin():
    d = request.json
    email, password = d.get("email","").strip().lower(), d.get("password","")
    try:
        conn = get_db(); cur = conn.cursor()
        cur.execute("SELECT * FROM users WHERE email_address=%s", (email,))
        user = cur.fetchone(); cur.close(); conn.close()
    except Exception as e:
        return jsonify({"error": str(e)}), 500
    if not user or not verify_password(password, user["password"]):
        return jsonify({"error": "Invalid email or password"}), 401
    token = make_token(dict(user))
    resp = make_response(jsonify({"message": "Login successful", "token": token, "name": user["name"]}))
    resp.set_cookie("token", token, httponly=True, samesite="Lax", max_age=JWT_MINUTES*60)
    return resp

@app.route("/api/logout", methods=["POST"])
def logout():
    resp = make_response(jsonify({"message": "Logged out"}))
    resp.delete_cookie("token")
    return resp

@app.route("/api/profile")
@jwt_required
def profile():
    email = request.user["email"]
    conn = get_db(); cur = conn.cursor()
    cur.execute("SELECT name, email_address FROM users WHERE email_address=%s", (email,))
    user = dict(cur.fetchone())
    cur.execute("SELECT COUNT(*) AS c FROM friends WHERE user_email=%s", (email,))
    user["friends"] = cur.fetchone()["c"]
    cur.execute("SELECT COUNT(*) AS c FROM posts WHERE user_email=%s", (email,))
    user["posts"] = cur.fetchone()["c"]
    cur.close(); conn.close()
    return jsonify(user)

@app.route("/api/delete_account", methods=["DELETE"])
@jwt_required
def delete_account():
    email = request.user["email"]
    try:
        conn = get_db(); cur = conn.cursor()
        cur.execute("DELETE FROM users WHERE email_address=%s", (email,))
        conn.commit(); cur.close(); conn.close()
        resp = make_response(jsonify({"message": "Account deleted"}))
        resp.delete_cookie("token")
        return resp
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/api/posts", methods=["GET"])
@jwt_required
def get_posts():
    email = request.user["email"]
    cat = request.args.get("cat", "friends")  
    conn = get_db(); cur = conn.cursor()
    if cat == "mine":
        cur.execute("SELECT p.post_id, p.user_email, u.name, p.post_content, COUNT(DISTINCT l.like_id) AS likes, p.created_at FROM posts p JOIN users u ON u.email_address=p.user_email LEFT JOIN likes l ON l.post_id=p.post_id WHERE p.user_email=%s GROUP BY p.post_id, u.name ORDER BY p.post_id DESC ", (email,))
    else:
        cur.execute("SELECT p.post_id, p.user_email, u.name, p.post_content, COUNT(DISTINCT l.like_id) AS likes, p.created_at FROM posts p JOIN users u ON u.email_address=p.user_email LEFT JOIN likes l ON l.post_id=p.post_id WHERE p.user_email IN (SELECT friend_email FROM friends WHERE user_email=%s) GROUP BY p.post_id, u.name ORDER BY p.post_id DESC", (email,))
    posts = [dict(r) for r in cur.fetchall()]
    for post in posts:
        cur.execute("SELECT u.name, c.comment_text FROM comments c JOIN users u ON u.email_address=c.user_email WHERE c.post_id=%s ORDER BY c.comment_id", (post["post_id"],))
        post["comments"] = [dict(r) for r in cur.fetchall()]
        cur.execute("SELECT 1 FROM likes WHERE post_id=%s AND user_email=%s", (post["post_id"], email))
        post["liked_by_me"] = cur.fetchone() is not None
        post["created_at"] = post["created_at"].strftime("%b %d, %Y %H:%M") if post["created_at"] else ""
    cur.close(); conn.close()
    return jsonify(posts)

@app.route("/api/posts", methods=["POST"])
@jwt_required
def create_post():
    email = request.user["email"]
    content = (request.json or {}).get("content","").strip()
    if not content:
        return jsonify({"error": "Post content required"}), 400
    conn = get_db(); cur = conn.cursor()
    cur.execute("INSERT INTO posts(user_email,post_content) VALUES(%s,%s)", (email, content))
    conn.commit(); cur.close(); conn.close()
    return jsonify({"message": "Post created"})

@app.route("/api/like/<int:post_id>", methods=["POST"])
@jwt_required
def like_post(post_id):
    email = request.user["email"]
    conn = get_db(); cur = conn.cursor()
    cur.execute("SELECT 1 FROM likes WHERE post_id=%s AND user_email=%s", (post_id, email))
    if cur.fetchone():
        cur.execute("DELETE FROM likes WHERE post_id=%s AND user_email=%s", (post_id, email))
        conn.commit(); cur.close(); conn.close()
        return jsonify({"message": "unliked"})
    cur.execute("INSERT INTO likes(post_id,user_email) VALUES(%s,%s)", (post_id, email))
    conn.commit(); cur.close(); conn.close()
    return jsonify({"message": "liked"})

@app.route("/api/comment/<int:post_id>", methods=["POST"])
@jwt_required
def comment_post(post_id):
    email = request.user["email"]
    text = (request.json or {}).get("text","").strip()
    if not text:
        return jsonify({"error": "Comment text required"}), 400
    conn = get_db(); cur = conn.cursor()
    cur.execute("INSERT INTO comments(post_id,user_email,comment_text) VALUES(%s,%s,%s)", (post_id, email, text))
    conn.commit(); cur.close(); conn.close()
    return jsonify({"message": "Comment added"})

@app.route("/api/friends/suggestions")
@jwt_required
def suggestions():
    email = request.user["email"]
    conn = get_db(); cur = conn.cursor()
    cur.execute("SELECT name, email_address FROM users WHERE email_address != %s AND email_address NOT IN (SELECT friend_email FROM friends WHERE user_email=%s)", (email, email))
    result = [dict(r) for r in cur.fetchall()]
    cur.close(); conn.close()
    return jsonify(result)

@app.route("/api/friends/add", methods=["POST"])
@jwt_required
def add_friend():
    email = request.user["email"]
    friend = (request.json or {}).get("friend_email","").strip().lower()
    if not friend:
        return jsonify({"error": "Friend email required"}), 400
    conn = get_db(); cur = conn.cursor()
    cur.execute("SELECT 1 FROM users WHERE email_address=%s", (friend,))
    if not cur.fetchone():
        return jsonify({"error": "User not found"}), 404
    cur.execute("INSERT INTO friends(user_email,friend_email) VALUES(%s,%s) ON CONFLICT DO NOTHING", (email, friend))
    conn.commit(); cur.close(); conn.close()
    return jsonify({"message": "Friend added"})

@app.route("/api/friends")
@jwt_required
def list_friends():
    email = request.user["email"]
    conn = get_db(); cur = conn.cursor()
    cur.execute("SELECT u.name, u.email_address FROM friends f JOIN users u ON u.email_address=f.friend_email WHERE f.user_email=%s", (email,))
    result = [dict(r) for r in cur.fetchall()]
    cur.close(); conn.close()
    return jsonify(result)

if __name__ == "__main__":
    app.run(debug=True, port=5000)
