# CloneFB-Flask

A simple Facebook-inspired social networking application built using Flask, PostgreSQL, JWT Authentication and python.

## Features
- User Registration & Login
- JWT Authentication
- Create and View Posts
- Add Friends & Friend Suggestions
- Like and Comment on Posts
- User Profile Management

## Workflow

1. Sign Up or Login
2. Access Home Page
3. Create Posts
4. View Posts
5. Add Friends
6. Like and Comment on Posts
7. View Profile Information

## Tech Stack

- Python
- Flask
- PostgreSQL
- JWT

## Project Structure

```text
CloneFB-Flask/
│
├── templates/
│   ├── index.html
│   └── home.html
│
├── app.py
├── requirements.txt
└── env/
```

## Installation

### Clone Repository

```bash
git clone https://github.com/<username>/CloneFB-Flask.git
cd CloneFB-Flask
```

### Create Virtual Environment

```bash
python -m venv env
source env/bin/activate      # Mac/Linux
env\Scripts\activate         # Windows
```

### Install Dependencies

```bash
pip install -r requirements.txt
```

### Configure PostgreSQL

Create a database and update the connection details in `app.py`.

```python
host="localhost"
database="clonefb"
user="postgres"
password="your_password"
```

### Run Application

```bash
python app.py
```

Open:

```text
http://127.0.0.1:5000
```

