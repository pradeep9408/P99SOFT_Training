from flask import Flask, request, jsonify
from flask_sqlalchemy import SQLAlchemy
from flask_jwt_extended import (
    JWTManager,
    create_access_token,
    jwt_required,
    get_jwt_identity,
)
from flask_cors import CORS
from authlib.integrations.flask_client import OAuth
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
CORS(app)

# ------------------ CONFIG ------------------
app.config['SECRET_KEY'] = 'super-secret-key'
app.config['JWT_SECRET_KEY'] = 'jwt-secret-key'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///users.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# Needed for OAuth session
app.secret_key = 'another-secret-key'

jwt = JWTManager(app)
db = SQLAlchemy(app)

# ------------------ DATABASE MODEL ------------------
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(100), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)

# ------------------ CREATE DATABASE ------------------
with app.app_context():
    db.create_all()

# ------------------ REGISTER ROUTE ------------------
@app.route('/register', methods=['POST'])
def register():
    data = request.json

    email = data.get('email')
    password = data.get('password')

    if not email or not password:
        return jsonify({'message': 'Email and password are required'}), 400

    existing_user = User.query.filter_by(email=email).first()

    if existing_user:
        return jsonify({'message': 'User already exists'}), 400

    hashed_password = generate_password_hash(password)

    new_user = User(
        email=email,
        password=hashed_password
    )

    db.session.add(new_user)
    db.session.commit()

    return jsonify({'message': 'User registered successfully'}), 201

# ------------------ LOGIN + JWT ------------------
@app.route('/login', methods=['POST'])
def login():
    data = request.json

    email = data.get('email')
    password = data.get('password')

    user = User.query.filter_by(email=email).first()

    if not user or not check_password_hash(user.password, password):
        return jsonify({'message': 'Invalid credentials'}), 401

    access_token = create_access_token(identity=user.email)

    return jsonify({
        'message': 'Login successful',
        'token': access_token,
        'email': user.email
    })

# ------------------ PROTECTED ROUTE ------------------
@app.route('/profile', methods=['GET'])
@jwt_required()
def profile():
    current_user = get_jwt_identity()

    return jsonify({
        'message': f'Welcome {current_user}'
    })

# ------------------ GITHUB OAUTH ------------------
oauth = OAuth(app)

github = oauth.register(
    name='github',
    client_id='Ov23liFZVHBxtYoy8axj',
    client_secret='093f85fd7f442588809185b01129a4c949db6b3e',
    access_token_url='https://github.com/login/oauth/access_token',
    authorize_url='https://github.com/login/oauth/authorize',
    api_base_url='https://api.github.com/',
    client_kwargs={
        'scope': 'user:email'
    }
)

# Route to start GitHub login
@app.route('/github-login')
def github_login():
    redirect_uri = 'http://localhost:5000/github-callback'
    return github.authorize_redirect(redirect_uri)

# GitHub sends the user back here
@app.route('/github-callback')
def github_callback():
    token = github.authorize_access_token()

    # Get GitHub user info
    github_user = github.get('user', token=token).json()

    username = github_user.get('login')
    email = github_user.get('email')

    # Sometimes GitHub email is private, so fetch emails separately
    if email is None:
        emails = github.get('user/emails', token=token).json()

        for item in emails:
            if item.get('primary') and item.get('verified'):
                email = item.get('email')
                break

    jwt_token = create_access_token(identity=username)

    return jsonify({
        'message': 'GitHub login successful',
        'username': username,
        'email': email,
        'jwt_token': jwt_token
    })

# ------------------ RUN APP ------------------
if __name__ == '__main__':
    app.run(debug=True)