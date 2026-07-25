from reportlab.lib.pagesizes import letter, landscape
from reportlab.pdfgen import canvas
from reportlab.lib.units import inch
from reportlab.lib import colors
import io
from datetime import datetime

def generate_certificate_pdf(student_name: str, certificate_name: str, issue_date: datetime):
    """
    Generate a simple Bonafide Certificate PDF.
    Returns the PDF content as bytes.
    """
    buffer = io.BytesIO()
    
    # Create the PDF object, using the buffer as its "file."
    c = canvas.Canvas(buffer, pagesize=landscape(letter))
    width, height = landscape(letter)
    
    # Border
    c.setStrokeColor(colors.gold)
    c.setLineWidth(5)
    c.rect(0.5*inch, 0.5*inch, width-1*inch, height-1*inch)
    
    c.setStrokeColor(colors.black)
    c.setLineWidth(1)
    c.rect(0.6*inch, 0.6*inch, width-1.2*inch, height-1.2*inch)
    
    # Header
    c.setFont("Helvetica-Bold", 36)
    c.drawCentredString(width/2, height - 2*inch, "Certificate of Completion")
    
    # Sub-header
    c.setFont("Helvetica", 18)
    c.drawCentredString(width/2, height - 2.5*inch, "This is to certify that")
    
    # Student Name
    c.setFont("Helvetica-BoldOblique", 30)
    c.drawCentredString(width/2, height - 3.5*inch, student_name)
    
    # Body
    c.setFont("Helvetica", 16)
    c.drawCentredString(width/2, height - 4.5*inch, f"has successfully been issued the")
    c.setFont("Helvetica-Bold", 20)
    c.drawCentredString(width/2, height - 5*inch, certificate_name)
    
    # Date
    date_str = issue_date.strftime("%B %d, %Y")
    c.setFont("Helvetica", 14)
    c.drawCentredString(width/2, height - 6*inch, f"Issued on: {date_str}")
    
    # Signatures
    c.line(1.5*inch, 1.5*inch, 4*inch, 1.5*inch)
    c.drawString(1.8*inch, 1.2*inch, "Faculty Signature")
    
    c.line(width-4*inch, 1.5*inch, width-1.5*inch, 1.5*inch)
    c.drawString(width-3.5*inch, 1.2*inch, "Principal Signature")
    
    # Footer
    c.setFont("Helvetica-Oblique", 10)
    c.drawCentredString(width/2, 0.8*inch, "This is a computer-generated document.")
    
    c.showPage()
    c.save()
    
    buffer.seek(0)
    return buffer.getvalue()
