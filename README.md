# 🔮 LogWhisperer

> El susurrador de logs de AWS — un servidor **MCP (Model Context Protocol)** que revela los secretos ocultos en tus logs de la nube.

LogWhisperer expone tus **AWS CloudWatch Logs** a clientes MCP (como Claude Desktop) a través de un conjunto de herramientas. Permite listar, leer, buscar y analizar logs, detectar errores y ejecutar consultas de CloudWatch Logs Insights mediante lenguaje natural.

## ✨ Características

| Herramienta | Descripción |
|-------------|-------------|
| `list_log_groups` | Lista los log groups disponibles, con su tipo de servicio (Lambda, API Gateway, EC2, ECS, RDS...). |
| `get_logs` | Obtiene los eventos de un log group concreto en una ventana de tiempo, con filtro opcional. |
| `search_logs` | Busca un término en uno o varios log groups (por defecto, todos los de Lambda). |
| `get_error_logs` | Detecta y clasifica logs de error por severidad (`high` / `medium`). |
| `get_log_streams` | Lista los streams más recientes de un log group. |
| `whisper_insights` | Ejecuta una consulta de **CloudWatch Logs Insights** y espera el resultado. |

## 📋 Requisitos

- **Python 3.12+**
- [`uv`](https://docs.astral.sh/uv/) (el script de inicialización lo instala si falta)
- Credenciales de AWS configuradas en el entorno (`AWS_PROFILE`, `AWS_REGION`, `~/.aws/credentials`...) con permisos de lectura sobre CloudWatch Logs.

## 🚀 Instalación

```bash
git clone https://github.com/car7oskdr/logwhisperer.git
cd logwhisperer
./scripts/init.sh        # instala uv (si falta), crea el .venv y sincroniza dependencias
```

O manualmente:

```bash
uv venv --python 3.12
uv sync
```

## ▶️ Uso

Arranca el servidor MCP (usa transporte por stdio):

```bash
uv run logwhisperer
# o ejecutando el módulo directamente:
uv run python -m logwhisperer.logwhisperer
```

### Integración con Claude Desktop

Añade el servidor a la configuración MCP de tu cliente (`claude_desktop_config.json`):

```json
{
  "mcpServers": {
    "logwhisperer": {
      "command": "uv",
      "args": ["run", "logwhisperer"],
      "cwd": "/ruta/a/logwhisperer"
    }
  }
}
```

Asegúrate de que el entorno donde arranca el servidor tenga acceso a tus credenciales de AWS.

## 🛠️ Desarrollo

```bash
uv run pytest            # tests
uv run black .           # formateo (line-length 88)
uv run ruff check .      # linter
uv run mypy src          # comprobación de tipos (estricta)
```

> El proyecto usa tipado estricto (`disallow_untyped_defs`): toda función nueva debe ir completamente anotada.

## 📂 Estructura

```
src/logwhisperer/logwhisperer.py    # servidor MCP completo (todas las herramientas)
src/tests/                          # tests
scripts/init.sh                     # bootstrap del entorno
pyproject.toml                      # dependencias y configuración de tooling
```

## 📄 Licencia

GNU General Public License v3 (GPLv3). Ver [LICENSE](LICENSE).
