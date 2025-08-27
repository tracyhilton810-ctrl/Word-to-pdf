
from flask import Flask, render_template, request, send_file, flash, redirect, url_for
import os
from docx import Document
from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from werkzeug.utils import secure_filename
import tempfile
import uuid

app = Flask(__name__)
app.secret_key = 'your-secret-key-here'  # Change this in production

# Configuration
UPLOAD_FOLDER = 'uploads'
ALLOWED_EXTENSIONS = {'docx'}
MAX_FILE_SIZE = 16 * 1024 * 1024  # 16MB max file size

# Create uploads directory if it doesn't exist
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/convert', methods=['POST'])
def convert_file():
    if 'file' not in request.files:
        flash('No file selected')
        return redirect(url_for('index'))
    
    file = request.files['file']
    
    if file.filename == '':
        flash('No file selected')
        return redirect(url_for('index'))
    
    if not allowed_file(file.filename):
        flash('Please upload a .docx file only')
        return redirect(url_for('index'))
    
    try:
        # Generate unique filename to avoid conflicts
        unique_id = str(uuid.uuid4())
        filename = secure_filename(file.filename)
        docx_path = os.path.join(UPLOAD_FOLDER, f"{unique_id}_{filename}")
        
        # Save uploaded file
        file.save(docx_path)
        
        # Convert to PDF using python-docx and reportlab
        pdf_filename = f"{filename.rsplit('.', 1)[0]}.pdf"
        pdf_path = os.path.join(UPLOAD_FOLDER, f"{unique_id}_{pdf_filename}")
        
        # Read DOCX file
        doc = Document(docx_path)
        
        # Create PDF
        pdf_doc = SimpleDocTemplate(pdf_path, pagesize=letter,
                                   rightMargin=72, leftMargin=72,
                                   topMargin=72, bottomMargin=18)
        
        # Get styles
        styles = getSampleStyleSheet()
        normal_style = styles['Normal']
        heading_style = styles['Heading1']
        
        # Build PDF content
        story = []
        
        for paragraph in doc.paragraphs:
            if paragraph.text.strip():
                # Check if paragraph looks like a heading (you can customize this logic)
                if paragraph.style.name.startswith('Heading') or len(paragraph.text) < 100 and paragraph.text.isupper():
                    p = Paragraph(paragraph.text, heading_style)
                else:
                    p = Paragraph(paragraph.text, normal_style)
                story.append(p)
                story.append(Spacer(1, 12))
        
        # Build the PDF
        pdf_doc.build(story)
        
        # Clean up the original docx file
        os.remove(docx_path)
        
        # Send PDF file for download and clean up after
        return send_file(pdf_path, as_attachment=True, download_name=pdf_filename)
        
    except Exception as e:
        flash(f'Error converting file: {str(e)}')
        # Clean up files if they exist
        try:
            if os.path.exists(docx_path):
                os.remove(docx_path)
            if os.path.exists(pdf_path):
                os.remove(pdf_path)
        except:
            pass
        return redirect(url_for('index'))

@app.after_request
def cleanup_files(response):
    # Clean up temporary PDF files after sending
    if request.endpoint == 'convert_file' and response.status_code == 200:
        try:
            # Get the file path from the response (if it's a file response)
            if hasattr(response, 'direct_passthrough') and response.direct_passthrough:
                # Schedule cleanup after response is sent
                @response.call_on_close
                def cleanup():
                    try:
                        # Clean up any remaining files older than 1 hour
                        import time
                        current_time = time.time()
                        for filename in os.listdir(UPLOAD_FOLDER):
                            filepath = os.path.join(UPLOAD_FOLDER, filename)
                            if os.path.isfile(filepath):
                                file_age = current_time - os.path.getmtime(filepath)
                                if file_age > 3600:  # 1 hour
                                    os.remove(filepath)
                    except:
                        pass
        except:
            pass
    return response

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
