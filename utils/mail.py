import html
import os
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import Optional
from dotenv import load_dotenv

load_dotenv()

# Variables de entorno
SMTP_SERVER = os.getenv("MAIL_SERVER")
SMTP_PORT = int(os.getenv("MAIL_PORT", 25))
REMITENTE = os.getenv("MAIL_FROM") or os.getenv("MAIL_USERNAME") or "bromatologia@9dejulio.gov.ar"
COPIA_A = os.getenv("MAIL_CC")

encabezadoMail = """
<h3 style="color: #00897b; margin-top: 0; font-size: 1.15rem; text-transform: uppercase; letter-spacing: -0.01em;">
    MUNICIPALIDAD DE 9 DE JULIO - DIRECCION DE BROMATOLOGIA
</h3>
<h4 style="color: #1e293b; margin: 5px 0 15px 0; font-size: 1rem;">
    SISTEMA DE RECLAMOS BROMATOLÓGICOS
</h4>
<hr style="border: none; border-top: 1px solid #e2e8f0; margin-bottom: 20px;">
"""

footerMail = """
<hr style="border: none; border-top: 1px solid #e2e8f0; margin-top: 25px; margin-bottom: 15px;">
<p style="font-size: 0.85rem; color: #64748b; line-height: 1.4; margin: 0 0 10px 0;">
    Líneas Rotativas: 2317 - 610000<br>
    Interno: 243 - Dirección General de Bromatología
</p>
<p style="font-size: 0.8em; color: #94a3b8; margin: 0;">
    Municipalidad de 9 de Julio - Dirección de Sistemas de Información
</p>
"""


def _enviar_correo_base(destinatario: str, asunto: str, cuerpo_html: str, cuerpo_plano: str):
    """Función base reutilizable para el envío seguro vía relay interno."""
    if not destinatario or "@" not in destinatario:
        return

    msg = MIMEMultipart("alternative")
    msg["From"] = f"Bromatología 9 de Julio <{REMITENTE}>"
    msg["To"] = destinatario.strip()
    if COPIA_A and COPIA_A.strip():
        msg["Cc"] = COPIA_A.strip()
    msg["Subject"] = asunto

    msg.attach(MIMEText(cuerpo_plano, "plain"))
    msg.attach(MIMEText(cuerpo_html, "html"))

    try:
        with smtplib.SMTP(SMTP_SERVER, SMTP_PORT, timeout=15) as server:
            server.send_message(msg)
        print(f" Correo enviado exitosamente a {destinatario} - Asunto: '{asunto}'")
    except Exception as e:
        print(f" Error al enviar correo SMTP a {destinatario}: {e}")


# =========================================================================
# 1. INSTANCIA RECIBIDO
# =========================================================================
def enviar_notificacion_reclamo(
    destinatario: str,
    nombre_completo: str,
    nro_reclamo: str,
    comercio: str,
    descripcion: str,
):
    """Notificación inicial cuando el vecino radica la denuncia."""
    nombre_completo = html.escape(nombre_completo or "Vecino/a")
    comercio = html.escape(comercio or "")
    descripcion = html.escape(descripcion or "")

    asunto = f"Confirmación de Reclamo - N° {nro_reclamo}"

    body = f"""
    <html>
    <body style="font-family: Arial, sans-serif; color: #1e293b; background-color: #f8fafc; padding: 20px; margin: 0;">
        <div style="max-width: 540px; margin: auto; background: #ffffff; border: 1px solid #e2e8f0; border-radius: 12px; padding: 25px; box-shadow: 0 4px 6px rgba(0,0,0,0.05);">
            {encabezadoMail}

            <p style="font-size: 0.95rem; line-height: 1.5; margin-bottom: 10px;">
                Estimado/a <strong>{nombre_completo}</strong>,
            </p>
            <p style="font-size: 1rem; line-height: 1.5; margin-top: 0; color: #0f766e; font-weight: bold;">
                Su reclamo ha sido recibido e ingresado satisfactoriamente al sistema.
            </p>
            
            <div style="background-color: #f1f5f9; border-left: 4px solid #0d6efd; padding: 14px 16px; margin: 20px 0; border-radius: 4px;">
                <p style="margin: 0; font-size: 1.1em; color: #1e293b;">
                    <strong>Número de Reclamo:</strong> <span style="color: #0d6efd; font-weight: bold;">{nro_reclamo}</span>
                </p>
            </div>

            <p style="font-size: 0.95rem; margin: 8px 0;"><strong>Comercio / Lugar:</strong> {comercio}</p>
            <p style="font-size: 0.95rem; margin: 8px 0;"><strong>Detalle denunciado:</strong> {descripcion}</p>

            <p style="font-size: 0.85rem; color: #64748b; margin-top: 20px; line-height: 1.4;">
                Conserve este número de reclamo para consultar el estado del trámite en el portal vecinal.
            </p>

            <p style="font-size: 0.8em; color: #94a3b8; text-align: center; margin-top: 25px; margin-bottom: 0;">
                Este es un correo automático, por favor no responda a esta dirección.
            </p>

            {footerMail}
        </div>
    </body>
    </html>
    """

    cuerpo_plano = (
        f"Hola {nombre_completo},\n\n"
        f"Su reclamo ha sido recibido e ingresado satisfactoriamente al sistema con el N° {nro_reclamo}.\n"
        f"Comercio/Lugar: {comercio}\n"
        f"Detalle: {descripcion}\n\n"
        f"Dirección de Bromatología - Municipalidad de 9 de Julio"
    )

    _enviar_correo_base(destinatario, asunto, body, cuerpo_plano)


# =========================================================================
# 2. INSTANCIA EN EVALUACIÓN / EN INSPECCIÓN
# =========================================================================
def enviar_notificacion_atencion(
    destinatario: str,
    nombre_completo: str,
    nro_reclamo: str,
    comercio: str,
    inspector: Optional[str] = None,
):
    """Notificación cuando el reclamo pasa a evaluación técnica e inspección de campo."""
    nombre_completo = html.escape(nombre_completo or "Vecino/a")
    comercio = html.escape(comercio or "")
    inspector_txt = html.escape(inspector or "")

    asunto = f"Actualización de Reclamo N° {nro_reclamo} - En Evaluación / Inspección"

    inspector_html = ""
    if inspector_txt and inspector_txt.strip():
        inspector_html = f"""
        <p style="font-size: 0.95rem; margin: 8px 0;">
            <strong>Inspector asignado:</strong> {inspector_txt}
        </p>
        """

    body = f"""
    <html>
    <body style="font-family: Arial, sans-serif; color: #1e293b; background-color: #f8fafc; padding: 20px; margin: 0;">
        <div style="max-width: 540px; margin: auto; background: #ffffff; border: 1px solid #e2e8f0; border-radius: 12px; padding: 25px; box-shadow: 0 4px 6px rgba(0,0,0,0.05);">
            {encabezadoMail}

            <p style="font-size: 0.95rem; line-height: 1.5; margin-bottom: 10px;">
                Estimado/a <strong>{nombre_completo}</strong>,
            </p>
            
            <div style="background-color: #fef3c7; border-left: 4px solid #f59e0b; padding: 14px 16px; margin: 15px 0; border-radius: 4px;">
                <p style="margin: 0; font-size: 1.05rem; color: #92400e; font-weight: bold;">
                    SU RECLAMO ESTÁ SIENDO ATENDIDO
                </p>
                <p style="margin: 5px 0 0 0; font-size: 0.9rem; color: #78350f;">
                    El área de Bromatología se encuentra evaluando su presentación y coordinando las actuaciones de inspección pertinentes.
                </p>
            </div>
            
            <div style="background-color: #f1f5f9; padding: 10px 14px; margin: 15px 0; border-radius: 6px;">
                <p style="margin: 0; font-size: 0.95rem; color: #1e293b;">
                    <strong>Número de Reclamo:</strong> <span style="color: #0d6efd; font-weight: bold;">{nro_reclamo}</span>
                </p>
            </div>

            <p style="font-size: 0.95rem; margin: 8px 0;"><strong>Comercio / Lugar:</strong> {comercio}</p>
            {inspector_html}

            <p style="font-size: 0.85rem; color: #64748b; margin-top: 20px; line-height: 1.4;">
                Le notificaremos oportunamente cuando se dictamine la resolución del presente caso.
            </p>

            <p style="font-size: 0.8em; color: #94a3b8; text-align: center; margin-top: 25px; margin-bottom: 0;">
                Este es un correo automático, por favor no responda a esta dirección.
            </p>

            {footerMail}
        </div>
    </body>
    </html>
    """

    cuerpo_plano = (
        f"Hola {nombre_completo},\n\n"
        f"SU RECLAMO ESTÁ SIENDO ATENDIDO.\n"
        f"Reclamo N°: {nro_reclamo}\n"
        f"Comercio/Lugar: {comercio}\n"
        f"El área de Bromatología se encuentra evaluando las actuaciones e inspección correspondiente.\n\n"
        f"Dirección de Bromatología - Municipalidad de 9 de Julio"
    )

    _enviar_correo_base(destinatario, asunto, body, cuerpo_plano)


# =========================================================================
# 3. INSTANCIA RESUELTO / NOTIFICADO
# =========================================================================
def enviar_notificacion_resuelto(
    destinatario: str,
    nombre_completo: str,
    nro_reclamo: str,
    comercio: str,
    comentario_resolucion: str,
):
    """Notificación final de resolución y dictamen al vecino."""
    nombre_completo = html.escape(nombre_completo or "Vecino/a")
    comercio = html.escape(comercio or "")
    comentario_limpio = html.escape(comentario_resolucion or "El reclamo ha sido atendido y resuelto por el área de Bromatología.")

    asunto = f"Resolución de Reclamo N° {nro_reclamo} - Finalizado"

    body = f"""
    <html>
    <body style="font-family: Arial, sans-serif; color: #1e293b; background-color: #f8fafc; padding: 20px; margin: 0;">
        <div style="max-width: 540px; margin: auto; background: #ffffff; border: 1px solid #e2e8f0; border-radius: 12px; padding: 25px; box-shadow: 0 4px 6px rgba(0,0,0,0.05);">
            {encabezadoMail}

            <p style="font-size: 0.95rem; line-height: 1.5; margin-bottom: 10px;">
                Estimado/a <strong>{nombre_completo}</strong>,
            </p>
            
            <div style="background-color: #ecfdf5; border-left: 4px solid #10b981; padding: 14px 16px; margin: 15px 0; border-radius: 4px;">
                <p style="margin: 0; font-size: 1.1rem; color: #065f46; font-weight: bold;">
                    SU RECLAMO HA SIDO RESUELTO
                </p>
                <p style="margin: 5px 0 0 0; font-size: 0.9rem; color: #047857;">
                    Se han completado las intervenciones operativas y técnicas correspondientes.
                </p>
            </div>
            
            <div style="background-color: #f1f5f9; padding: 10px 14px; margin: 15px 0; border-radius: 6px;">
                <p style="margin: 0; font-size: 0.95rem; color: #1e293b;">
                    <strong>Número de Reclamo:</strong> <span style="color: #0d6efd; font-weight: bold;">{nro_reclamo}</span>
                </p>
            </div>

            <p style="font-size: 0.95rem; margin: 8px 0;"><strong>Comercio / Lugar:</strong> {comercio}</p>

            <div style="background-color: #ffffff; border: 1px solid #cbd5e1; border-radius: 6px; padding: 12px 14px; margin: 15px 0;">
                <strong style="font-size: 0.9rem; color: #334155; display: block; margin-bottom: 6px;">
                    Dictamen / Resolución Municipal:
                </strong>
                <p style="margin: 0; font-size: 0.92rem; color: #1e293b; line-height: 1.5; white-space: pre-wrap;">
                    {comentario_limpio}
                </p>
            </div>

            <p style="font-size: 0.85rem; color: #64748b; margin-top: 20px; line-height: 1.4;">
                Este trámite se encuentra finalizado y cerrado administrativamente en el sistema. Agradecemos su colaboración y compromiso con la salud comunitaria de nuestra ciudad.
            </p>

            <p style="font-size: 0.8em; color: #94a3b8; text-align: center; margin-top: 25px; margin-bottom: 0;">
                Este es un correo automático, por favor no responda a esta dirección.
            </p>

            {footerMail}
        </div>
    </body>
    </html>
    """

    cuerpo_plano = (
        f"Hola {nombre_completo},\n\n"
        f"SU RECLAMO HA SIDO RESUELTO.\n"
        f"Reclamo N°: {nro_reclamo}\n"
        f"Comercio/Lugar: {comercio}\n\n"
        f"Dictamen / Resolución:\n"
        f"{comentario_limpio}\n\n"
        f"El trámite ha sido concluido en el sistema.\n"
        f"Dirección de Bromatología - Municipalidad de 9 de Julio"
    )

    _enviar_correo_base(destinatario, asunto, body, cuerpo_plano)


# Alias retrocompatibles
def enviar_notificacion_expediente(
    destinatario: str,
    nombre_completo: str,
    nro_expediente: str,
    comercio: str,
    descripcion: str,
):
    return enviar_notificacion_reclamo(
        destinatario=destinatario,
        nombre_completo=nombre_completo,
        nro_reclamo=nro_expediente,
        comercio=comercio,
        descripcion=descripcion
    )
