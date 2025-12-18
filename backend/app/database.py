import psycopg2

# Update these values if your DB username/password differ
conn = psycopg2.connect(
    dbname="face_attendance",
    user="postgres",
    password="demo",
    host="localhost",
    port=5433
)

conn.autocommit = True

def fetch_one(query, params):
    with conn.cursor() as cur:
        cur.execute(query, params)
        row = cur.fetchone()
        if not row:
            return None
        return dict(employee_id=row[0], confidence=row[1])

def fetch_all(query, params=None):
    """Fetch all rows from a query"""
    with conn.cursor() as cur:
        if params:
            cur.execute(query, params)
        else:
            cur.execute(query)
        rows = cur.fetchall()
        if not rows:
            return []
        # Get column names from cursor description
        columns = [desc[0] for desc in cur.description]
        return [dict(zip(columns, row)) for row in rows]

def execute(query, params):
    with conn.cursor() as cur:
        cur.execute(query, params)
