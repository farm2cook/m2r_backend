from fpdf import FPDF
import os
from datetime import datetime
from app.core.config import settings

class InvoicePDF(FPDF):
    def header(self):
        self.set_font('Arial', 'B', 15)
        self.cell(80)
        self.cell(30, 10, 'B2B MEAT PLATFORM', 0, 0, 'C')
        self.ln(20)

    def footer(self):
        self.set_y(-15)
        self.set_font('Arial', 'I', 8)
        self.cell(0, 10, f'Page {self.page_no()}', 0, 0, 'C')

class InvoiceService:
    def __init__(self):
        self.output_dir = "static/invoices"
        if not os.path.exists(self.output_dir):
            os.makedirs(self.output_dir, exist_ok=True)

    def generate_pdf(self, invoice, customer, items=None):
        """
        Generate a PDF for an invoice.
        invoice: models.Invoice
        customer: models.Customer
        items: List[models.OrderItem]
        """
        pdf = InvoicePDF()
        pdf.add_page()
        pdf.set_font('Arial', '', 12)

        # Invoice Info
        pdf.cell(100, 10, f"Invoice ID: {invoice.id}", ln=1)
        pdf.cell(100, 10, f"Date: {invoice.created_at.strftime('%Y-%m-%d')}", ln=1)
        pdf.cell(100, 10, f"Due Date: {invoice.due_date.strftime('%Y-%m-%d')}", ln=1)
        pdf.ln(10)

        # Customer Info
        pdf.set_font('Arial', 'B', 12)
        pdf.cell(100, 10, "Billed To:", ln=1)
        pdf.set_font('Arial', '', 12)
        pdf.cell(100, 10, customer.name, ln=1)
        pdf.cell(100, 10, customer.email, ln=1)
        pdf.cell(100, 10, customer.address or "", ln=1)
        pdf.ln(10)

        # Table Header
        pdf.set_fill_color(200, 220, 255)
        pdf.cell(100, 10, "Description", 1, 0, 'C', 1)
        pdf.cell(30, 10, "Qty", 1, 0, 'C', 1)
        pdf.cell(30, 10, "Price", 1, 0, 'C', 1)
        pdf.cell(30, 10, "Total", 1, 1, 'C', 1)

        # Table Body
        if items:
            for item in items:
                pdf.cell(100, 10, item.product.name, 1)
                pdf.cell(30, 10, str(item.quantity), 1, 0, 'C')
                pdf.cell(30, 10, f"${item.unit_price}", 1, 0, 'C')
                pdf.cell(30, 10, f"${item.total_price}", 1, 1, 'C')
        else:
            # For consolidated or simple invoices
            pdf.cell(100, 10, f"Order Charges (Order #{invoice.order_id or 'N/A'})", 1)
            pdf.cell(30, 10, "1", 1, 0, 'C')
            pdf.cell(30, 10, f"${invoice.amount_due}", 1, 0, 'C')
            pdf.cell(30, 10, f"${invoice.amount_due}", 1, 1, 'C')

        pdf.ln(5)
        pdf.set_font('Arial', 'B', 12)
        pdf.cell(160, 10, "Total Amount Due:", 0)
        pdf.cell(30, 10, f"${invoice.amount_due}", 0, 1, 'R')

        file_name = f"invoice_{invoice.id}.pdf"
        file_path = os.path.join(self.output_dir, file_name)
        pdf.output(file_path, 'F')
        
        # Return URL (Mocked local path for now)
        return f"/static/invoices/{file_name}"

invoice_service = InvoiceService()
