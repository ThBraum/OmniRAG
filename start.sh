#!/bin/bash
# Script de inicialização rápida do OmniRAG

set -e

echo "OmniRAG - MVP RAG Setup"
echo "=================================="

# Verify tools
echo "✓ Verificando ferramentas..."
command -v docker &> /dev/null || { echo "Docker não encontrado."; exit 1; }
command -v docker-compose &> /dev/null || { echo "Docker Compose não encontrado."; exit 1; }

# Copy env examples if needed
if [ ! -f "backend/.env" ]; then
    echo "  Criando backend/.env..."
    cp backend/.env.example backend/.env
fi

if [ ! -f "frontend/.env" ]; then
    echo "  Criando frontend/.env..."
    cp frontend/.env.example frontend/.env
fi

echo ""
echo "Iniciando Docker Compose..."
docker compose up --build -d

echo ""
echo "Aguardando inicialização dos serviços..."
sleep 5

echo ""
echo "Pronto!"
echo ""
echo "URLs:"
echo "  • Frontend:     http://localhost:5173"
echo "  • Backend:      http://localhost:8000"
echo "  • API Docs:     http://localhost:8000/docs"
echo "  • MongoDB:      localhost:27017"
echo ""
echo "Comandos úteis:"
echo "  • Visualizar logs:  docker compose logs -f"
echo "  • Parar serviços:   docker compose down"
echo "  • Executar testes:  docker compose exec backend poetry run pytest"
echo ""
