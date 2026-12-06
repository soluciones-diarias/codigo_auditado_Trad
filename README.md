# Código auditado — motor de voz local para Traductor Flotante

Copia congelada y revisada de **WhisperLiveKit 0.2.28** (Apache-2.0, autor Quentin Fuxa) para usarla como
motor de voz local (subtítulos con puntuación real y separación de hablantes) de la extensión
[Traductor Flotante](https://github.com/soluciones-diarias/traductor-flotante). Corre en tu PC dentro de Docker.

| Componente | Origen | Commit |
|---|---|---|
| WhisperLiveKit | github.com/QuentinFuxa/WhisperLiveKit | `4ee98621ca62d0ad5ba35135ac8ab6a3d7afcc4d` |
| qwen3-asr-causal (submódulo) | github.com/QuentinFuxa/Qwen3-ASR-causal | `89752586ca978d72773732422b81bf03eea2e5e2` |

## Archivos
- `Instalar_Subtitulos_IA.py` — instalador único para Windows (WSL2 + Docker + GPU + arranque).
- `codigo_auditado.zip` — el código que usa el instalador. SHA-256 `6be842f92e62a22b92738be2c35178c2588a80635fc4b55aedf2a4288c93dcb6` (el instalador la verifica).
- `codigo/` — el mismo código descomprimido, para revisarlo en GitHub.
- `LEEME.txt` — uso diario.

## Resumen de la auditoría (2026-12-06)
- Sin telemetría ni analítica; sin código que se ejecute al instalar (solo `pyproject.toml`, sin `setup.py`).
- Sin `eval`/`exec`, ofuscación, descarga de código remoto (`torch.hub`, `trust_remote_code`) ni lectura de archivos personales.
- Modelos cargados con `weights_only=True`; los de OpenAI se verifican con SHA-256.
- Conexiones salientes solo para: descargar modelos (OpenAI, Hugging Face: Systran, mobiuslabsgmbh, nvidia, pyannote), un audio de prueba (`jfk.wav` de GitHub) y un traductor opcional en `localhost`.
- Solo ejecuta `ffmpeg` con parámetros fijos. Servidor en `localhost` por defecto; el instalador lo publica solo en `127.0.0.1:8000`.
- No se auditaron una por una las librerías de terceros (PyTorch, NeMo, etc.): por eso todo corre aislado en Docker.
- Se omitieron imágenes, documentación, pruebas, la extensión de ejemplo y la app de macOS.
