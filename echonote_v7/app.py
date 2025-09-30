from flask import Flask, request, jsonify, render_template
import sqlite3
from datetime import datetime
from googletrans import Translator
import os

app = Flask(__name__)
translator = Translator()

def init_db():
    # Remove existing database to ensure clean start
    if os.path.exists('transcripts.db'):
        os.remove('transcripts.db')
        
    conn = sqlite3.connect('transcripts.db')
    c = conn.cursor()
    
    # Create fresh table with consistent column names
    c.execute('''
        CREATE TABLE subjects (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            code TEXT NOT NULL,
            text_original TEXT,
            text_translated TEXT,
            created_at TEXT,
            last_updated TEXT
        )
    ''')

    # Insert default subjects with specific timestamps to maintain order
    default_subjects = [
        ('Multimedia Data Processing', 'SECV3223', 'Mon May 22 20:41:00 2023'),
        ('Theory of Computer Science', 'SECJ3203', 'Mon May 22 20:42:00 2023'),
        ('Data Visualisation', 'SECV3233', 'Mon May 22 20:43:00 2023'),
        ('Autism Experience', 'AUT001', 'Mon May 22 20:44:00 2023')
    ]
    
    for name, code, timestamp in default_subjects:
        if code == 'AUT001':
            c.execute('''
                INSERT INTO subjects 
                (name, code, text_original, text_translated, created_at, last_updated) 
                VALUES (?, ?, ?, ?, ?, ?)
            ''', (
                name,
                code,
                '''When I was 13 I was diagnosed with autism...''',
                '''当我13岁时，我被诊断出患有自闭症...''',
                timestamp,
                timestamp
            ))
        else:
            c.execute('''
                INSERT INTO subjects (name, code, created_at, last_updated) 
                VALUES (?, ?, ?, ?)
            ''', (name, code, timestamp, timestamp))
    
    conn.commit()
    conn.close()

@app.route('/')
def homepage():
    return render_template('home.html')

@app.route('/dictation')
def dictationpage():
    conn = sqlite3.connect('transcripts.db')
    c = conn.cursor()
    # Order by creation date (oldest first) so new additions appear at bottom
    c.execute("SELECT * FROM subjects ORDER BY created_at ASC")
    subjects = c.fetchall()
    conn.close()
    return render_template('dictation.html', subjects=subjects)

@app.route('/contact')
def contactpage():
    return render_template('contact.html')

@app.route('/commands')
def commandspage():
    return render_template('commands.html')

@app.route('/faq')
def faqpage():
    return render_template('faq.html')

@app.route('/save', methods=['POST'])
def save():
    data = request.get_json()
    subject_id = data.get('subject_id')
    transcript = data.get('transcript', '').strip()
    translation = data.get('translation', '').strip()

    if not subject_id:
        return jsonify({'error': 'No subject selected'}), 400

    conn = sqlite3.connect('transcripts.db')
    c = conn.cursor()
    
    try:
        current_time = datetime.now().ctime()
        c.execute('''
            UPDATE subjects 
            SET text_original = ?, 
                text_translated = ?, 
                last_updated = ? 
            WHERE id = ?
        ''', (transcript, translation, current_time, subject_id))
        
        conn.commit()
        return jsonify({
            'success': True,
            'message': 'Saved successfully',
            'timestamp': current_time
        }), 200
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500
    finally:
        conn.close()

@app.route('/translate', methods=['POST'])
def translate_text():
    data = request.get_json()
    text = data.get('text', '').strip()
    target_lang = data.get('targetLang', 'en').strip()

    if not text:
        return jsonify({'error': 'No text to translate'}), 400

    try:
        result = translator.translate(text, dest=target_lang)
        return jsonify({'translation': result.text}), 200
    except Exception as e:
        print(f"Translation error: {e}")
        return jsonify({'error': 'Translation failed'}), 500

@app.route('/get_subject')
def get_subject():
    subject_id = request.args.get('id')
    if not subject_id:
        return jsonify({'error': 'No subject ID provided'}), 400

    conn = sqlite3.connect('transcripts.db')
    c = conn.cursor()
    c.execute('''
        SELECT text_original, text_translated, last_updated 
        FROM subjects 
        WHERE id = ?
    ''', (subject_id,))
    subject = c.fetchone()
    conn.close()

    if not subject:
        return jsonify({'error': 'Subject not found'}), 404

    return jsonify({
        'text': subject[0] or '',
        'translation': subject[1] or '',
        'timestamp': subject[2] or ''
    })

@app.route('/add_subject', methods=['POST'])
def add_subject():
    data = request.get_json()
    name = data.get('name', '').strip()
    code = data.get('code', '').strip()

    if not name or not code:
        return jsonify({'success': False, 'message': 'Name and code are required'}), 400

    conn = sqlite3.connect('transcripts.db')
    c = conn.cursor()
    
    try:
        c.execute("SELECT id FROM subjects WHERE code = ?", (code,))
        if c.fetchone():
            return jsonify({
                'success': False, 
                'message': 'Subject with this code already exists'
            }), 400

        current_time = datetime.now().ctime()
        c.execute('''
            INSERT INTO subjects (name, code, created_at, last_updated) 
            VALUES (?, ?, ?, ?)
        ''', (name, code, current_time, current_time))
        conn.commit()
        
        return jsonify({
            'success': True,
            'timestamp': current_time
        }), 200
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 400
    finally:
        conn.close()

@app.route('/update_subject', methods=['POST'])
def update_subject():
    data = request.get_json()
    subject_id = data.get('id')
    field = data.get('field')
    value = data.get('value', '').strip()

    if not subject_id or not field:
        return jsonify({'success': False, 'message': 'Missing parameters'}), 400

    valid_fields = ['name', 'code']
    if field not in valid_fields:
        return jsonify({'success': False, 'message': 'Invalid field'}), 400

    conn = sqlite3.connect('transcripts.db')
    c = conn.cursor()
    
    try:
        current_time = datetime.now().ctime()
        c.execute(f'''
            UPDATE subjects 
            SET {field} = ?, 
                last_updated = ? 
            WHERE id = ?
        ''', (value, current_time, subject_id))
        conn.commit()
        return jsonify({
            'success': True,
            'timestamp': current_time
        }), 200
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 400
    finally:
        conn.close()

@app.route('/delete_subject', methods=['POST'])
def delete_subject():
    data = request.get_json()
    subject_id = data.get('id')

    if not subject_id:
        return jsonify({'success': False, 'message': 'No subject ID provided'}), 400

    conn = sqlite3.connect('transcripts.db')
    c = conn.cursor()
    
    try:
        c.execute("DELETE FROM subjects WHERE id = ?", (subject_id,))
        conn.commit()
        return jsonify({'success': True}), 200
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 400
    finally:
        conn.close()

if __name__ == '__main__':
    init_db()
    app.run(debug=True)