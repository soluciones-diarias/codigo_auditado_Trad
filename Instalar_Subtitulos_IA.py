# -*- coding: utf-8 -*-
"""
Instalar_Subtitulos_IA.py  -  Instala y arranca el "motor de voz" local (WhisperLiveKit)
para la extensión Traductor Flotante. Todo queda en ESTA carpeta y en Docker.

Qué hace (puedes volver a ejecutarlo: continúa donde se quedó):
  1. Revisa tu tarjeta NVIDIA
  2. Revisa / instala WSL2 (pide permiso de administrador y luego reiniciar)
  3. Revisa / instala Docker Desktop (con winget)
  4. Comprueba que Docker puede usar tu tarjeta gráfica
  5. Descomprime el código auditado (codigo_auditado.zip, verificado con SHA-256)
  6. Construye el programa con separación de hablantes (la 1ra vez tarda 15-40 min)
  7. Lo arranca SOLO para tu PC (127.0.0.1:8000) y con inicio automático
  8. Crea los accesos: Iniciar / Detener / Estado / Desinstalar

Uso:  python Instalar_Subtitulos_IA.py          (o doble clic)
      python Instalar_Subtitulos_IA.py --reconstruir   (vuelve a construir la imagen)
"""

import os
import sys
import time
import ctypes
import shutil
import hashlib
import zipfile
import subprocess
import urllib.request

CARPETA = os.path.dirname(os.path.abspath(__file__))
ZIP = os.path.join(CARPETA, "codigo_auditado.zip")
ZIP_SHA256 = "6be842f92e62a22b92738be2c35178c2588a80635fc4b55aedf2a4288c93dcb6"
CODIGO = os.path.join(CARPETA, "codigo")
IMAGEN = "subtitulos-ia:0.2.28"
CONTENEDOR = "subtitulos-ia"
VOLUMEN = "subtitulos-ia-modelos"
PUERTO = 8000
# Parámetros del servidor (puedes cambiar el modelo: tiny, base, small, medium, large-v3-turbo)
ARGS_SERVIDOR = ["--model", "large-v3-turbo", "--diarization", "--punctuation-split", "--language", "auto"]
DOCKER_EXE = r"C:\Program Files\Docker\Docker\resources\bin\docker.exe"
DOCKER_DESKTOP = r"C:\Program Files\Docker\Docker\Docker Desktop.exe"


# ------------------------------------------------------------------ utilidades
def titulo(n, texto):
    print(f"\n{'=' * 64}\n  PASO {n}: {texto}\n{'=' * 64}")


def ok(t): print(f"  [OK] {t}")
def aviso(t): print(f"  [!]  {t}")
def info(t): print(f"   ->  {t}")


def pausa_y_salir(codigo=0):
    input("\nPulsa Enter para cerrar...")
    sys.exit(codigo)


def correr(cmd, mostrar=False, timeout=None):
    """Ejecuta un comando. Devuelve (código, salida)."""
    try:
        if mostrar:
            p = subprocess.run(cmd, timeout=timeout)
            return p.returncode, ""
        p = subprocess.run(cmd, capture_output=True, timeout=timeout)
        salida = (p.stdout or b"") + (p.stderr or b"")
        for enc in ("utf-8", "utf-16-le", "cp1252"):
            try:
                return p.returncode, salida.decode(enc).replace("\x00", "")
            except UnicodeDecodeError:
                continue
        return p.returncode, salida.decode("utf-8", "replace")
    except FileNotFoundError:
        return 127, "no encontrado"
    except subprocess.TimeoutExpired:
        return 124, "tiempo agotado"


def docker():
    return shutil.which("docker") or (DOCKER_EXE if os.path.exists(DOCKER_EXE) else None)


def como_admin(exe, parametros):
    """Ejecuta un programa pidiendo permiso de administrador (ventana de Windows)."""
    r = ctypes.windll.shell32.ShellExecuteW(None, "runas", exe, parametros, None, 1)
    return r > 32


def crear_bat(nombre, contenido):
    ruta = os.path.join(CARPETA, nombre)
    with open(ruta, "w", encoding="utf-8", newline="\r\n") as f:
        f.write("@echo off\nchcp 65001 >nul\n" + contenido.strip() + "\n")
    return ruta


# ------------------------------------------------------------------ pasos
def paso_gpu():
    titulo(1, "Tarjeta gráfica NVIDIA")
    c, s = correr(["nvidia-smi", "--query-gpu=name,driver_version,memory.total", "--format=csv,noheader"])
    if c != 0:
        aviso("No se encontró el driver de NVIDIA (nvidia-smi).")
        info("Actualiza el driver desde GeForce Experience o https://www.nvidia.com/drivers y vuelve a ejecutar.")
        pausa_y_salir(1)
    ok(s.strip().splitlines()[0])


def paso_wsl():
    titulo(2, "WSL2 (base Linux que usa Docker)")
    c, s = correr(["wsl", "--status"], timeout=60)
    if c == 0:
        ok("WSL está instalado.")
        return
    aviso("WSL no está instalado.")
    if input("  ¿Instalarlo ahora? Se abrirá una ventana de administrador (s/n): ").strip().lower() != "s":
        pausa_y_salir(1)
    if como_admin("wsl.exe", "--install --no-distribution"):
        info("Se abrió la instalación de WSL en otra ventana. Cuando termine, REINICIA la PC")
        info("y vuelve a ejecutar este instalador: seguirá desde aquí.")
    else:
        aviso("No se pudo pedir permiso de administrador. Abre PowerShell como administrador y ejecuta:")
        info("wsl --install --no-distribution")
    pausa_y_salir(0)


def paso_docker_instalado():
    titulo(3, "Docker Desktop")
    if docker():
        ok("Docker Desktop está instalado.")
        return
    aviso("Docker Desktop no está instalado.")
    if not shutil.which("winget"):
        info("Descárgalo de https://www.docker.com/products/docker-desktop/ , instálalo y vuelve a ejecutar.")
        pausa_y_salir(1)
    if input("  ¿Instalarlo ahora con winget? (Windows pedirá permiso) (s/n): ").strip().lower() != "s":
        pausa_y_salir(1)
    c, _ = correr(["winget", "install", "-e", "--id", "Docker.DockerDesktop",
                   "--accept-package-agreements", "--accept-source-agreements"], mostrar=True)
    if c != 0 and not docker():
        aviso("La instalación no terminó bien. Instálalo manualmente desde docker.com y vuelve a ejecutar.")
        pausa_y_salir(1)
    ok("Docker Desktop instalado.")
    info("Ábrelo una vez (menú Inicio > Docker Desktop), acepta los términos, y si te pide")
    info("reiniciar sesión o la PC hazlo. Luego vuelve a ejecutar este instalador.")
    pausa_y_salir(0)


def paso_docker_corriendo():
    titulo("3b", "Iniciando Docker")
    d = docker()
    c, _ = correr([d, "info"], timeout=30)
    if c == 0:
        ok("Docker está en marcha.")
        return d
    if os.path.exists(DOCKER_DESKTOP):
        info("Abriendo Docker Desktop…")
        subprocess.Popen([DOCKER_DESKTOP])
    for i in range(60):
        time.sleep(5)
        c, _ = correr([d, "info"], timeout=30)
        if c == 0:
            ok("Docker está en marcha.")
            return d
        print(f"   …esperando a Docker ({(i + 1) * 5}s)", end="\r")
    aviso("Docker no arrancó. Abre Docker Desktop manualmente, espera a que diga 'Engine running' y vuelve a ejecutar.")
    pausa_y_salir(1)


def paso_gpu_docker(d):
    titulo(4, "Docker puede usar la tarjeta gráfica")
    c, s = correr([d, "run", "--rm", "--gpus", "all", "nvidia/cuda:12.9.2-base-ubuntu24.04", "nvidia-smi", "-L"], timeout=900)
    if c != 0 or "GPU" not in s:
        aviso("Docker no ve la tarjeta gráfica.")
        info("1) Actualiza el driver de NVIDIA.  2) En Docker Desktop > Settings > General: 'Use the WSL 2 based engine' activado.")
        info("3) Ejecuta 'wsl --update' en PowerShell y reinicia Docker.")
        print(s[-800:])
        pausa_y_salir(1)
    ok(s.strip().splitlines()[-1])


def paso_codigo():
    titulo(5, "Código auditado")
    if not os.path.exists(ZIP):
        aviso(f"No se encuentra {ZIP}")
        pausa_y_salir(1)
    h = hashlib.sha256(open(ZIP, "rb").read()).hexdigest()
    if h != ZIP_SHA256:
        aviso("El archivo codigo_auditado.zip fue modificado (la huella SHA-256 no coincide). No se continúa.")
        info(f"esperado {ZIP_SHA256}\n   ->  actual   {h}")
        pausa_y_salir(1)
    ok("Huella SHA-256 verificada: es el código revisado.")
    if not os.path.exists(os.path.join(CODIGO, "Dockerfile")):
        with zipfile.ZipFile(ZIP) as z:
            z.extractall(CARPETA)
        ok("Código descomprimido en la carpeta 'codigo'.")
    else:
        ok("El código ya estaba descomprimido.")


def paso_construir(d, reconstruir):
    titulo(6, "Construir el programa (con separación de hablantes)")
    c, _ = correr([d, "image", "inspect", IMAGEN])
    if c == 0 and not reconstruir:
        ok(f"La imagen {IMAGEN} ya existe.")
        return
    info("Esto descarga PyTorch, CUDA y NVIDIA NeMo (varios GB). La primera vez tarda 15-40 minutos.")
    info("Puedes dejarlo trabajando. Si se corta, vuelve a ejecutar el instalador: retoma lo descargado.")
    c, _ = correr([d, "build", "--build-arg", "EXTRAS=cu129,diarization-sortformer", "-t", IMAGEN, CODIGO], mostrar=True)
    if c != 0:
        aviso("La construcción falló. Revisa el mensaje de arriba (o copia las últimas líneas y pásaselas a Claude).")
        pausa_y_salir(1)
    ok("Programa construido.")


def paso_arrancar(d):
    titulo(7, "Arrancar el motor de voz (solo accesible desde tu PC)")
    correr([d, "rm", "-f", CONTENEDOR])
    cmd = [d, "run", "-d", "--name", CONTENEDOR, "--gpus", "all", "--restart", "unless-stopped",
           "-p", f"127.0.0.1:{PUERTO}:8000", "-v", f"{VOLUMEN}:/root/.cache", IMAGEN] + ARGS_SERVIDOR
    c, s = correr(cmd)
    if c != 0:
        aviso("No se pudo arrancar:\n" + s[-800:])
        pausa_y_salir(1)
    info("La primera vez descarga los modelos (~2-3 GB). Esperando a que esté listo…")
    url = f"http://127.0.0.1:{PUERTO}/"
    for i in range(240):
        time.sleep(5)
        try:
            with urllib.request.urlopen(url, timeout=4) as r:
                if r.status == 200:
                    print()
                    ok(f"¡Listo! Motor de voz funcionando en {url}")
                    return
        except Exception:
            pass
        _, est = correr([d, "inspect", "-f", "{{.State.Status}}", CONTENEDOR])
        if est.strip() not in ("running", "restarting"):
            print()
            aviso("El contenedor se detuvo. Últimas líneas del registro:")
            _, log = correr([d, "logs", "--tail", "40", CONTENEDOR])
            print(log)
            pausa_y_salir(1)
        print(f"   …cargando ({(i + 1) * 5}s)", end="\r")
    aviso("Tarda más de lo normal. Revisa con Estado_Subtitulos.bat")


def paso_accesos():
    titulo(8, "Accesos directos")
    d = docker() or "docker"
    dq = f'"{d}"'
    crear_bat("Iniciar_Subtitulos.bat", f"""
echo Iniciando el motor de voz...
{dq} info >nul 2>&1 || (start "" "{DOCKER_DESKTOP}" & echo Esperando a Docker... & timeout /t 40 >nul)
{dq} start {CONTENEDOR}
echo Listo: http://127.0.0.1:{PUERTO}/  (la 1ra vez tras reiniciar puede tardar 1 minuto)
timeout /t 5 >nul
""")
    crear_bat("Detener_Subtitulos.bat", f"""
{dq} stop {CONTENEDOR}
echo Motor de voz detenido (libera la tarjeta grafica).
timeout /t 4 >nul
""")
    crear_bat("Estado_Subtitulos.bat", f"""
{dq} ps -a --filter name={CONTENEDOR} --format "Estado: {{{{.Status}}}}"
echo.
echo Ultimas lineas del registro:
{dq} logs --tail 25 {CONTENEDOR}
pause
""")
    crear_bat("Desinstalar_Subtitulos.bat", f"""
echo Esto borra el motor de voz, la imagen y los modelos descargados (no toca la extension).
set /p R=Escribe SI para confirmar:
if /I not "%R%"=="SI" exit /b
{dq} rm -f {CONTENEDOR}
{dq} rmi {IMAGEN}
{dq} volume rm {VOLUMEN}
echo Listo. Puedes borrar esta carpeta si quieres.
pause
""")
    ok("Creados: Iniciar_Subtitulos.bat, Detener_Subtitulos.bat, Estado_Subtitulos.bat, Desinstalar_Subtitulos.bat")


def main():
    if os.name != "nt":
        print("Este instalador es para Windows.")
        sys.exit(1)
    os.system("")  # habilita colores/ANSI en la consola
    print("Instalador del motor de voz local para Traductor Flotante (WhisperLiveKit 0.2.28 auditado)")
    print(f"Carpeta: {CARPETA}")
    reconstruir = "--reconstruir" in sys.argv
    paso_gpu()
    paso_wsl()
    paso_docker_instalado()
    d = paso_docker_corriendo()
    paso_gpu_docker(d)
    paso_codigo()
    paso_construir(d, reconstruir)
    paso_arrancar(d)
    paso_accesos()
    print("\n" + "=" * 64)
    print("  TODO LISTO")
    print("=" * 64)
    print(f"  * Prueba: abre http://127.0.0.1:{PUERTO}/ y pulsa el micrófono para hablar.")
    print("  * En la extensión: ⚙️ > Motor de voz > 'Servidor local (WhisperLiveKit)'.")
    print("  * Arranca solo cuando abres Docker Desktop. Para liberar la tarjeta gráfica: Detener_Subtitulos.bat")
    pausa_y_salir(0)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nCancelado.")
    except Exception as e:
        print(f"\nError inesperado: {e}")
        pausa_y_salir(1)
