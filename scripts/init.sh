#!/bin/bash

# Script de inicialización para LogWhisperer
echo "🔮 Inicializando LogWhisperer - El susurrador de logs de AWS..."

# Verificar si uv está instalado
if ! command -v uv &> /dev/null; then
    echo "❌ uv no está instalado. Instalando..."
    curl -LsSf https://astral.sh/uv/install.sh | sh
    export PATH="$HOME/.cargo/bin:$PATH"
    echo "✅ uv instalado."
fi

echo " Creando entorno virtual con uv..."
if [ ! -d .venv ]; then
    uv venv --python 3.12
    echo "✅ Entorno virtual .venv creado."
else
    echo "✅ El entorno virtual .venv ya existe."
fi

# Sincronizar dependencias
echo "📦 Instalando dependencias con Python 3.12..."
uv sync

echo "🐍 Versión de Python configurada:"
uv python list | grep "3.12" | head -1
echo ""
echo "🎉 ¡Instalacion de dependencias completo.!"
