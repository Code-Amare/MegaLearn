import qrcode
from io import BytesIO
from django.http import HttpResponse
import base64


def generate_qr(user_id):
    # URL you want the QR to encode
    code = user_id

    # Generate QR code
    qr = qrcode.QRCode(
        version=1,
        error_correction=qrcode.constants.ERROR_CORRECT_L,
        box_size=10,
        border=4,
    )
    qr.add_data(code)
    qr.make(fit=True)

    # img = qr.make_image(fill_color="black", back_color="white")
    img = qr.make_image(fill_color="#CAA36B", back_color="#0E3646")

    # Convert image to HTTP response
    buffer = BytesIO()
    img.save(buffer, "PNG")
    buffer.seek(0)
    return HttpResponse(buffer, content_type="image/png")


def generate_qr_data_uri(code):
    qr = qrcode.QRCode(
        version=1,
        error_correction=qrcode.constants.ERROR_CORRECT_L,
        box_size=6,
        border=2,
    )
    qr.add_data(code)
    qr.make(fit=True)
    img = qr.make_image(fill_color="#CAA36B", back_color="#0d3b56")
    buf = BytesIO()
    img.save(buf, "PNG")
    b64 = base64.b64encode(buf.getvalue()).decode()
    return f"data:image/png;base64,{b64}"
