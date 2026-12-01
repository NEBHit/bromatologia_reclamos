import hashlib
import secrets
import string
import smtplib

from datetime import datetime
from typing import List, Optional, Union
from sqlmodel import Session

from models.usuario_model import UsuarioModel

from repositories import usuario_repo
from repositories import reclamo_repo

from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

from config.settings import settings


class UsuarioService:
    def __init__(self, session: Session):
        self.session = session

    # ==========================
    # MÉTODOS DE SEGURIDAD
    # ==========================
    @staticmethod
    def hash_password(password: str) -> str:
        """Genera hash SHA-256 de la contraseña."""
        return hashlib.sha256(password.encode("utf-8")).hexdigest()

    def authenticate(self, usuario: str, clave: str) -> Union[UsuarioModel, str, bool, None]:
        """
        Valida credenciales según los casos esperados:
        - None: Usuario no encontrado
        - "NO ACTIVO": Usuario inhabilitado
        - False: Clave errónea
        - UsuarioModel: Credenciales válidas
        """
        user = usuario_repo.get_by_usuarioName(self.session, usuario.strip().upper())
        if not user:
            return None

        if not user.activo:
            return "NO ACTIVO"

        clave_hasheada = self.hash_password(clave)
        if user.clave != clave and user.clave != clave_hasheada:
            return False

        return user

    def actualizar_fechaUltimoLogin(self, usuario: UsuarioModel) -> UsuarioModel:
        """Actualiza la marca temporal del último inicio de sesión exitoso."""
        usuario.fechaUltimoLogin = datetime.now()
        return usuario_repo.update(self.session, usuario)

    '''def actualizar_clave(self, usuario: UsuarioModel) -> Optional[UsuarioModel]:
        """Persiste el cambio de contraseña."""
        user_db = usuario_repo.get_by_idUsuario(self.session, usuario.idUsuario)
        if not user_db:
            return None
        user_db.clave = usuario.clave
        return usuario_repo.update(self.session, user_db)
    '''


    # ==========================
    # MÉTODOS DE SEGURIDAD
    # ==========================
    @staticmethod
    def hash_password(password: str) -> str:
        """Genera hash SHA-256 forzando la contraseña a MAYÚSCULAS y sin espacios."""
        return hashlib.sha256(password.strip().upper().encode("utf-8")).hexdigest()

    def authenticate(self, usuario: str, clave: str) -> Union[UsuarioModel, str, bool, None]:
        user = usuario_repo.get_by_usuarioName(self.session, usuario.strip().upper())
        if not user:
            return None

        if not user.activo:
            return "NO ACTIVO"

        clave_ingresada = clave.strip()
        clave_upper = clave_ingresada.upper()

        hash_ingresado = hashlib.sha256(clave_ingresada.encode("utf-8")).hexdigest()
        hash_upper = hashlib.sha256(clave_upper.encode("utf-8")).hexdigest()
        clave_en_bd = (user.clave or "").strip()

        # Valida contra texto plano, hash directo o hash en mayúsculas (ignorando diferencias de caja en el hash)
        if (
            clave_en_bd == clave_ingresada
            or clave_en_bd == clave_upper
            or clave_en_bd.lower() == hash_ingresado.lower()
            or clave_en_bd.lower() == hash_upper.lower()
        ):
            return user

        return False

    def actualizar_clave(self, usuario: UsuarioModel) -> Optional[UsuarioModel]:
        """Persiste el cambio de contraseña directamente."""
        user_db = usuario_repo.get_by_idUsuario(self.session, usuario.idUsuario)
        if not user_db:
            return None
        
        user_db.clave = usuario.clave
        return usuario_repo.update(self.session, user_db)

    # ==========================
    # RECUPERACIÓN DE CLAVE
    # ==========================
    def restablecer_clave_y_enviar_mail(self, nombre_usuario: str, email_destino: str) -> Optional[bool]:
        """
        Busca al usuario por nombre. Si existe, genera una clave provisoria,
        envía el mail primero y, solo si el envío fue exitoso, actualiza la base de datos.
        """
        user = usuario_repo.get_by_usuarioName(self.session, nombre_usuario.strip().upper())
        if not user or not user.activo:
            return None

        # 1. Generar clave temporal (8 caracteres)
        caracteres = string.ascii_letters + string.digits
        clave_temporal = ''.join(secrets.choice(caracteres) for _ in range(8))

        # 2. Despachar correo saliente
        envio_ok = self.enviar_email_clave_temporal(email_destino, user.usuario, clave_temporal)
        if not envio_ok:
            return False

        # 3. Solo si el correo se envió con éxito se persiste la clave en BD
        user.clave = self.hash_password(clave_temporal)
        self.actualizar_clave(user)
        return True

    @staticmethod
    def enviar_email_clave_temporal(destinatario: str, nombre_usuario: str, clave_temporal: str) -> bool:
        """
        Envío directo por Relay SMTP interno municipal (sin TLS ni autenticación).
        """
        # Remitente configurado o por defecto institucional
        remitente = getattr(settings, "MAIL_FROM", None) or "nidia@9dejulio.gov.ar"

        mensaje = MIMEMultipart("alternative")
        mensaje["Subject"] = "Recuperación de Acceso - Credenciales Provisorias"
        mensaje["From"] = remitente
        mensaje["To"] = destinatario

        html_body = f"""
        <html>
        <body style="font-family: Arial, sans-serif; color: #1e293b; background-color: #f8fafc; padding: 20px;">
            <div style="max-width: 500px; margin: auto; background: #ffffff; border: 1px solid #e2e8f0; border-radius: 12px; padding: 25px; box-shadow: 0 4px 6px rgba(0,0,0,0.05);">
                <h3 style="color: #00897b; margin-top: 0; font-size: 1.25rem;">Restablecimiento de Credenciales</h3>
                <p style="font-size: 0.95rem; line-height: 1.5;">Se ha generado una nueva contraseña provisoria para su acceso al sistema:</p>
                
                <div style="background-color: #f1f5f9; border-left: 4px solid #00897b; padding: 12px 16px; margin: 20px 0; border-radius: 4px;">
                    <p style="margin: 0 0 8px 0; font-size: 0.95rem;"><strong>Nombre de Usuario:</strong> <span style="color: #00897b; font-weight: bold;">{nombre_usuario}</span></p>
                    <p style="margin: 0; font-size: 0.95rem;"><strong>Contraseña provisoria:</strong> <code style="background: #e2e8f0; padding: 3px 8px; border-radius: 4px; font-size: 1.1rem; font-weight: bold; color: #0f172a;">{clave_temporal}</code></p>
                </div>

                <p style="font-size: 0.85rem; color: #64748b; line-height: 1.4;">
                    <strong>Recomendación:</strong> Inicie sesión con esta clave y utilice inmediatamente la opción <em>"Cambiar contraseña"</em> para definir su clave personal definitiva.
                </p>
                
                <hr style="border: none; border-top: 1px solid #e2e8f0; margin-top: 20px;">
                <p style="font-size: 0.8em; color: #94a3b8; text-align: center; margin-bottom: 0;">
                    Municipalidad de 9 de Julio - Dirección de Bromatología
                </p>
            </div>
        </body>
        </html>
        """
        cuerpo_plano = (
            f"Se ha generado una nueva contraseña provisoria.\n\n"
            f"Usuario: {nombre_usuario}\n"
            f"Contraseña provisoria: {clave_temporal}\n\n"
            f"Inicie sesión y cámbiela a la brevedad.\n"
            f"Municipalidad de 9 de Julio"
        )

        mensaje.attach(MIMEText(cuerpo_plano, "plain"))
        mensaje.attach(MIMEText(html_body, "html"))

        try:
            # Conexión directa al servidor local (puerto 25) sin STARTTLS ni login
            with smtplib.SMTP(settings.MAIL_SERVER, settings.MAIL_PORT, timeout=15) as server:
                server.send_message(mensaje)

            print(f" [SMTP Relay] Correo enviado exitosamente a {destinatario}")
            return True

        except Exception as e:
            print(f" [SMTP Relay Error] Falló el despacho de correo: {e}")
            return False

    # ==========================
    # OPERACIONES CRUD
    # ==========================
    def listar_usuarios(self) -> List[UsuarioModel]:
        return usuario_repo.get_all(self.session)

    def obtener_por_id(self, id_usuario: int) -> Optional[UsuarioModel]:
        return usuario_repo.get_by_idUsuario(self.session, id_usuario)

    def obtener_por_nombre_usuario(self, usuario: str) -> Optional[UsuarioModel]:
        return usuario_repo.get_by_usuarioName(self.session, usuario)

    def crear_usuario(self, nuevo_usuario: UsuarioModel) -> UsuarioModel:
        nuevo_usuario.usuario = nuevo_usuario.usuario.upper()
        if nuevo_usuario.clave:
            nuevo_usuario.clave = self.hash_password(nuevo_usuario.clave)
        return usuario_repo.create(self.session, nuevo_usuario)

    def actualizar_usuario(self, update_usuario: UsuarioModel) -> Optional[UsuarioModel]:
        usuario = usuario_repo.get_by_idUsuario(self.session, update_usuario.idUsuario)
        if not usuario:
            return None
        usuario.usuario = update_usuario.usuario.upper()
        usuario.idRol = update_usuario.idRol
        usuario.activo = update_usuario.activo
        if update_usuario.clave:
            usuario.clave = self.hash_password(update_usuario.clave)
        return usuario_repo.update(self.session, usuario)

    def eliminar_usuario(self, id_usuario: int) -> str:
        usuario = usuario_repo.get_by_idUsuario(self.session, id_usuario)
        if not usuario:
            return "no existe"

        reclamos_asociados = [
            r for r in reclamo_repo.get_all(self.session) 
            if r.idInspector == id_usuario or r.idUsuarioCrear == id_usuario
        ]
        if reclamos_asociados:
            return "relacionado"

        usuario_repo.delete(self.session, usuario)
        return "exito"