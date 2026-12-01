from fastapi import APIRouter, Depends, Body, Form, Request, Response
from sqlmodel import Session
from fastapi.responses import RedirectResponse, JSONResponse
from fastapi.templating import Jinja2Templates
from fastapi import status
from datetime import datetime
from PIL import Image, ImageDraw, ImageFont, ImageFilter

import random
import string
import io

from services.usuario_service import UsuarioService
from services.reclamo_service import ReclamoService
from config.conexion import get_session

router = APIRouter()
templates = Jinja2Templates(directory="templates")


def generar_captcha(largo: int = 5):
    return ''.join(random.choices(string.ascii_uppercase + string.digits, k=largo))


@router.get("/logout")
def logout(request: Request):
    request.session.clear()
    return RedirectResponse("/login", status_code=302)


@router.get("/login")
async def login_get(request: Request):
    return templates.TemplateResponse("login.html", {
        "request": request,
        "app_title": "Oficina de Bromatología",
        "app_subtitle": "Acceso al Sistema Interno de Reclamos",
        "app_logo": "/static/imagenes/logo.jpg"
    })

@router.get("/indexPpal")
async def indexPpal(
    request: Request,
    session: Session = Depends(get_session)
):
    service = ReclamoService(session)
    reclamos = service.listar_todos_conEstado()

    # Calcular métricas para el año en curso
    anio_actual = datetime.now().year
    reclamos_anio = [
        r for r in reclamos
        if (r.get("fechaIngresoSistema") or r.get("fechaHoraHecho") or datetime.now()).year == anio_actual
    ]
    metricas = service.calcular_metricas(reclamos_anio)

    return templates.TemplateResponse(
        "indexPpal.html",
        {
            "request": request,
            "hide_layout": False,
            "metricas": metricas  # <-- Esto alimenta las 4 tarjetas de layout.html
        }
    )

@router.post("/login")
async def login(
    request: Request,
    usuario: str = Form(...),
    clave: str = Form(...),
    captcha: str = Form(...),
    website: str = Form(None),
    session: Session = Depends(get_session)
):
    # 1. Honeypot check
    if website:
        return templates.TemplateResponse("login.html", {
            "request": request,
            "error_login": "Acceso inválido"
        })

    # 2. Captcha check
    captcha_session = request.session.get("captcha")
    if not captcha_session:
        return templates.TemplateResponse("login.html", {
            "request": request,
            "error_login": "Captcha expirado o no generado",
            "usuario": usuario
        })

    if captcha.lower().strip() != captcha_session.lower().strip():
        return templates.TemplateResponse("login.html", {
            "request": request,
            "error_login": "Captcha incorrecto",
            "usuario": usuario
        })

    # 3. Limpiar captcha usado
    request.session.pop("captcha", None)

    # 4. Autenticación
    service = UsuarioService(session)
    auth_result = service.authenticate(usuario, clave)

    if auth_result is None:
        new_captcha = generar_captcha()
        request.session["captcha"] = new_captcha
        return templates.TemplateResponse("login.html", {
            "request": request,
            "error_login": "El usuario no existe",
            "usuario": usuario,
            "captcha": new_captcha,
            "hide_layout": True
        })

    if auth_result == "NO ACTIVO":
        new_captcha = generar_captcha()
        request.session["captcha"] = new_captcha
        return templates.TemplateResponse("login.html", {
            "request": request,
            "error_login": "Usuario no habilitado para usar la aplicación",
            "usuario": usuario,
            "captcha": new_captcha,
            "hide_layout": True
        })

    if auth_result is False:
        new_captcha = generar_captcha()
        request.session["captcha"] = new_captcha
        return templates.TemplateResponse("login.html", {
            "request": request,
            "error_login": "Contraseña incorrecta",
            "usuario": usuario,
            "captcha": new_captcha,
            "hide_layout": True
        })

    # 5. Login exitoso
    request.session.clear()
    request.session["user"] = auth_result.usuario
    request.session["user_id"] = auth_result.idUsuario

    auth_result.fechaUltimoLogin = datetime.now()
    service.actualizar_fechaUltimoLogin(auth_result)

    return RedirectResponse("/indexPpal", status_code=302)


@router.post("/recuperar-clave")
async def recuperar_clave(
    request: Request,
    datos: dict = Body(...),
    session: Session = Depends(get_session)
):
    usuario_ingresado = datos.get("usuario", "").strip().upper()
    email_ingresado = datos.get("email", "").strip().lower()
    captcha_ingresado = datos.get("captcha", "").strip()

    # 1. Validar Captcha
    captcha_session = request.session.get("captcha")
    if not captcha_session or captcha_ingresado.upper() != captcha_session.upper():
        request.session["captcha"] = generar_captcha()
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={"error": "Código de seguridad incorrecto"}
        )

    # 2. Validar correo oficial
    if not email_ingresado.endswith("@9dejulio.gov.ar"):
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={"error": "Debe ingresar su correo oficial del Municipio (@9dejulio.gov.ar)"}
        )

    # 3. Restablecer y enviar mail
    service = UsuarioService(session)
    exito = service.restablecer_clave_y_enviar_mail(usuario_ingresado, email_ingresado)

    if exito is None:
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content={"error": "El usuario no existe o se encuentra inhabilitado"}
        )

    if exito is False:
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"error": "No se pudo despachar el correo. Revise la configuración de salida SMTP."}
        )

    return JSONResponse(
        status_code=status.HTTP_200_OK,
        content={"mensaje": f"Se envió una contraseña provisoria a {email_ingresado}. Revise su casilla e inicie sesión."}
    )


@router.get("/captcha")
async def captcha(request: Request):
    codigo = generar_captcha()
    request.session["captcha"] = codigo

    WIDTH = 320
    HEIGHT = 110
    img = Image.new("RGB", (WIDTH, HEIGHT), (255, 255, 255))
    draw = ImageDraw.Draw(img)

    try:
        font = ImageFont.truetype("arialbd.ttf", 58)
    except Exception:
        try:
            font = ImageFont.truetype("DejaVuSans-Bold.ttf", 58)
        except Exception:
            font = ImageFont.load_default()

    # Ruido de fondo
    for _ in range(1000):
        draw.point(
            (random.randint(0, WIDTH), random.randint(0, HEIGHT)),
            fill=(random.randint(180, 255), random.randint(180, 255), random.randint(180, 255))
        )

    # Líneas de interferencia
    for _ in range(8):
        draw.line(
            (random.randint(0, WIDTH), random.randint(0, HEIGHT), random.randint(0, WIDTH), random.randint(0, HEIGHT)),
            fill=(random.randint(120, 180), random.randint(120, 180), random.randint(120, 180)),
            width=random.randint(1, 3)
        )

    # Texto distorsionado
    espacio = 15
    ancho_total = sum((font.getbbox(letra)[2] - font.getbbox(letra)[0]) + espacio for letra in codigo) - espacio
    x = (WIDTH - ancho_total) // 2

    for letra in codigo:
        bbox = font.getbbox(letra)
        ancho_letra = bbox[2] - bbox[0]
        angulo = random.randint(-5, 5)

        char_img = Image.new("RGBA", (70, 70), (255, 255, 255, 0))
        char_draw = ImageDraw.Draw(char_img)
        char_draw.text((10, 5), letra, font=font, fill=(0, 0, 0))

        char_img = char_img.rotate(angulo, expand=True, resample=Image.BICUBIC)
        y = random.randint(8, 22)
        img.paste(char_img, (x, y), char_img)
        x += ancho_letra + espacio

    warped = img.filter(ImageFilter.GaussianBlur(radius=0.5))
    buffer = io.BytesIO()
    warped.save(buffer, format="PNG", optimize=True)
    buffer.seek(0)

    headers = {
        "Cache-Control": "no-store, no-cache, must-revalidate, max-age=0",
        "Pragma": "no-cache",
        "Expires": "0"
    }

    return Response(content=buffer.read(), media_type="image/png", headers=headers)


@router.put("/cambiar-clave")
async def update_clave(
    request: Request,
    usuario_data: dict = Body(...),
    session: Session = Depends(get_session)
):
    # 1. Validar Captcha
    captcha_session = request.session.get("captcha")
    captcha_cambio = usuario_data.get("captcha_cambio", "").strip()

    if not captcha_session or captcha_cambio.upper() != captcha_session.upper():
        request.session["captcha"] = generar_captcha()
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={"error": "Código de seguridad incorrecto"}
        )

    # Invalidar captcha usado
    request.session.pop("captcha", None)

    # 2. Normalizar campos a MAYÚSCULAS
    nombre_usuario = usuario_data.get("usuarioMod", "").strip().upper()
    clave_actual = usuario_data.get("clave_actual", "").strip().upper()
    clave_nueva = usuario_data.get("clave_nueva", "").strip().upper()
    clave_repetir = usuario_data.get("clave_repetir", "").strip().upper()

    if not clave_nueva or clave_nueva != clave_repetir:
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={"error": "Las nuevas contraseñas no coinciden o están vacías"}
        )

    # 3. Autenticar credenciales actuales
    service = UsuarioService(session)
    user_db = service.authenticate(nombre_usuario, clave_actual)

    if user_db is None:
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content={"error": "Usuario no registrado"}
        )

    if user_db == "NO ACTIVO":
        return JSONResponse(
            status_code=status.HTTP_403_FORBIDDEN,
            content={"error": "Usuario inhabilitado"}
        )

    if user_db is False:
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={"error": "La contraseña actual es incorrecta"}
        )

    # 4. Hashear en mayúsculas y actualizar en base de datos
    user_db.clave = service.hash_password(clave_nueva)
    usuario_guardado = service.actualizar_clave(user_db)

    if not usuario_guardado:
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"error": "No se pudo actualizar la contraseña en la base de datos"}
        )

    return JSONResponse(
        status_code=status.HTTP_200_OK,
        content={"mensaje": "Contraseña actualizada exitosamente"}
    )